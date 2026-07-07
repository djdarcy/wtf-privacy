"""wtfp verify -- show the device identity surface this machine carries and emits.

Read-only. Two data sources:
  1. Registry identity surface -- the software-derived identifiers that
     rewrite-at-source (M1) would rotate (MachineGuid, SQMClient MachineId,
     ProductId). Reads at user level; changes nothing.
  2. Emitted telemetry identifiers -- from Windows' own Diagnostic Data Viewer
     store, EventTranscript.db (a SQLite DB whose event payloads Microsoft has
     already decoded to JSON). Needs admin + "View diagnostic data" enabled;
     degrades gracefully when unavailable.

This is the honest before/after oracle for rewrite-at-source: change an input,
re-run verify, see whether the emitted identifier changed. Enabling
EventTranscript is a *mutation* deferred to the backup/undo spine.

Standalone: python tools/core/verify/verify.py [--json] [--db PATH]
The --db override points the emitted-identifier reader at an arbitrary
EventTranscript.db copy -- used by tests (fixtures) and for reading a
hand-copied DB.
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
import tempfile

try:
    import winreg
except ImportError:  # pragma: no cover - non-Windows dev machines
    winreg = None

# Registry identity surface: (label, HKLM subkey, value name). These are the
# rewrite-at-source (M1) targets -- the software-derived identifiers a user
# can rotate (unlike hardware-rooted SMBIOS UUID / TPM EK / disk serial).
_REGISTRY_IDS = [
    ("MachineGuid", r"SOFTWARE\Microsoft\Cryptography", "MachineGuid"),
    ("SQMClient MachineId", r"SOFTWARE\Microsoft\SQMClient", "MachineId"),
    ("ProductId", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "ProductId"),
]

_DEFAULT_DB = os.path.join(
    os.environ.get("ProgramData", r"C:\ProgramData"),
    "Microsoft", "Diagnosis", "EventTranscript", "EventTranscript.db",
)
_ENABLE_KEY = (
    r"SOFTWARE\Microsoft\Windows\CurrentVersion"
    r"\Diagnostics\DiagTrack\EventTranscriptKey"
)


def _read_reg_sz(subkey, name):
    if winreg is None:
        return None
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, subkey, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, name)
            return value
    except FileNotFoundError:
        return None
    except OSError:
        return None


def read_registry_surface() -> dict:
    return {label: _read_reg_sz(subkey, name) for label, subkey, name in _REGISTRY_IDS}


def eventtranscript_enabled():
    """Return the EnableEventTranscript value (1 enabled, 0/None otherwise)."""
    if winreg is None:
        return None
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _ENABLE_KEY, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, "EnableEventTranscript")
            return value
    except OSError:
        return None


def _extract_device_context(payload_json):
    """Pull the emitted device-identity block (`ext.device`) from a Common
    Schema telemetry event payload. Returns a dict or None.

    The device context rides every telemetry event; its identifiers (localId
    etc.) are the emitted device identity. Exact field names vary by Windows
    build -- this surfaces the whole block honestly rather than guessing one
    path, and the human checklist cross-checks it against the DDV app.
    """
    try:
        obj = json.loads(payload_json)
    except (ValueError, TypeError):
        return None
    if not isinstance(obj, dict):
        return None
    ext = obj.get("ext")
    if not isinstance(ext, dict):
        return None
    device = ext.get("device")
    return device if isinstance(device, dict) else None


def read_emitted_identifiers(db_path, limit=500):
    """Read distinct emitted device-context blocks from EventTranscript.db.

    Copies the (locked/SYSTEM-protected) DB to a temp file, opens it read-only,
    and scans the most recent `limit` events for their `ext.device` block.
    Returns (result_dict, error_str_or_None). error values:
      'not-found'         -- DB does not exist (DDV not enabled)
      'permission-denied' -- can't copy the protected DB (need admin)
      'sqlite-error: ...' -- DB present but unreadable/unexpected schema
    """
    if not os.path.isfile(db_path):
        return None, "not-found"
    tmp = None
    try:
        fd, tmp = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        shutil.copyfile(db_path, tmp)  # PermissionError here => needs admin
        con = sqlite3.connect(f"file:{tmp}?mode=ro", uri=True)
        try:
            cur = con.execute(
                "SELECT payload FROM events_persisted ORDER BY timestamp DESC LIMIT ?",
                (limit,),
            )
            distinct = {}
            for (payload,) in cur:
                device = _extract_device_context(payload)
                if device:
                    distinct[json.dumps(device, sort_keys=True)] = device
            return {
                "distinct_device_contexts": list(distinct.values()),
                "events_scanned": limit,
            }, None
        finally:
            con.close()
    except PermissionError:
        return None, "permission-denied"
    except sqlite3.Error as exc:
        return None, f"sqlite-error: {exc}"
    finally:
        if tmp and os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def collect(db_path=None) -> dict:
    db = db_path or _DEFAULT_DB
    emitted, err = read_emitted_identifiers(db)
    return {
        "registry_surface": read_registry_surface(),
        "eventtranscript_enabled": eventtranscript_enabled(),
        "eventtranscript_db": db,
        "emitted_identifiers": emitted,
        "emitted_status": err or "ok",
    }


def main(argv=None) -> int:
    argv = list(argv if argv is not None else [])
    as_json = "--json" in argv
    db_path = None
    if "--db" in argv:
        i = argv.index("--db")
        nxt = argv[i + 1] if i + 1 < len(argv) else None
        if nxt is None:
            # Bare `--db` with no path: a clear typo. Error rather than
            # silently falling back to the real default EventTranscript.db.
            print("verify: --db requires a path argument.", file=sys.stderr)
            return 2
        if not nxt.startswith("-"):
            db_path = nxt
        # else: a flag (e.g. --json) follows --db with no path given; don't
        # consume it as the path -- fall back to the default DB and let the
        # flag be handled by its own detection.

    if winreg is None and db_path is None:
        print("verify: requires Windows (winreg unavailable).", file=sys.stderr)
        return 1

    data = collect(db_path)

    if as_json:
        print(json.dumps(data, indent=2, default=str))
        return 0

    print("wtf-privacy: device identity surface (read-only)")
    print("  Registry identifiers (rewrite-at-source targets):")
    for label, value in data["registry_surface"].items():
        shown = value if value is not None else "(not set)"
        print(f"    {label:<20} {shown}")
    print()

    status = data["emitted_status"]
    emitted = data["emitted_identifiers"]
    if status == "ok" and emitted:
        contexts = emitted["distinct_device_contexts"]
        print(f"  Emitted device context (EventTranscript.db): {len(contexts)} distinct")
        for device in contexts[:5]:
            print(f"    {json.dumps(device)}")
    elif status == "not-found":
        print("  Emitted telemetry identifiers: UNAVAILABLE")
        print("    'View diagnostic data' is off, so EventTranscript.db doesn't exist.")
        print("    (A later 'enable' step will turn it on reversibly, once the")
        print("    backup/undo spine ships.)")
    elif status == "permission-denied":
        print("  Emitted telemetry identifiers: NEEDS ADMIN")
        print("    EventTranscript.db is SYSTEM-protected; re-run elevated.")
    else:
        print(f"  Emitted telemetry identifiers: {status}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
