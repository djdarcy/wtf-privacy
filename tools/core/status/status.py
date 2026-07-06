"""Report DiagTrack service state and the AllowTelemetry policy.

Read-only: opens registry keys with KEY_READ only, makes no changes.
Standalone runnable: python tools/core/status/status.py [--json]
"""
from __future__ import annotations

import json
import sys

try:
    import winreg
except ImportError:  # pragma: no cover - non-Windows dev machines
    winreg = None

_DIAGTRACK_KEY = r"SYSTEM\CurrentControlSet\Services\DiagTrack"
_TELEMETRY_POLICY_KEY = r"SOFTWARE\Policies\Microsoft\Windows\DataCollection"

_START_VALUES = {
    0: "Boot",
    1: "System",
    2: "Automatic",
    3: "Manual",
    4: "Disabled",
}


def _read_dword(hive, path, name):
    if winreg is None:
        return None
    try:
        with winreg.OpenKey(hive, path, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, name)
            return value
    except FileNotFoundError:
        return None
    except OSError:
        return None


def collect_status() -> dict:
    start = _read_dword(winreg.HKEY_LOCAL_MACHINE, _DIAGTRACK_KEY, "Start") if winreg else None
    allow_telemetry = _read_dword(
        winreg.HKEY_LOCAL_MACHINE, _TELEMETRY_POLICY_KEY, "AllowTelemetry"
    ) if winreg else None

    return {
        "diagtrack_start_raw": start,
        "diagtrack_start": _START_VALUES.get(start, "Unknown" if start is not None else "NotFound"),
        "allow_telemetry_policy": allow_telemetry,
        "platform_supported": winreg is not None,
    }


def main(argv: list[str] | None = None) -> int:
    argv = argv or []
    as_json = "--json" in argv

    if winreg is None:
        print("status: this tool requires Windows (winreg unavailable).", file=sys.stderr)
        return 1

    data = collect_status()

    if as_json:
        print(json.dumps(data, indent=2))
        return 0

    print("wtf-privacy: telemetry status (read-only)")
    print(f"  DiagTrack service start mode : {data['diagtrack_start']} (raw={data['diagtrack_start_raw']})")
    policy = data["allow_telemetry_policy"]
    print(f"  AllowTelemetry policy value  : {policy if policy is not None else 'not set (using default)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
