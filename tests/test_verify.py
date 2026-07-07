"""Tests for wtfp verify.

The verification strategy answers "is verify reporting the truth?" three ways:
  1. Registry reads are cross-checked against reg.exe -- a *different* mechanism
     reading the *same* value, so agreement proves the read is correct.
  2. EventTranscript.db extraction is checked against a synthetic fixture DB
     with a known device-context payload -- deterministic, no real DDV needed.
  3. The unavailable/missing paths report honestly.
(The gold-standard human cross-check -- comparing against Microsoft's own
Diagnostic Data Viewer app on a DDV-enabled box -- lives in the checklist.)
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

_VERIFY_PATH = (
    Path(__file__).resolve().parents[1] / "tools" / "core" / "verify" / "verify.py"
)

WINDOWS_ONLY = pytest.mark.skipif(sys.platform != "win32", reason="Windows-only")


def _load_verify():
    spec = importlib.util.spec_from_file_location("_wtfp_verify_under_test", _VERIFY_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run_cli(*args, timeout=60):
    return subprocess.run(
        [sys.executable, "-m", "wtf_privacy", "verify", *args],
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _make_fixture_db(path, device_ctx, rows=1):
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE events_persisted (timestamp INTEGER, payload TEXT)")
    payload = json.dumps({"ext": {"device": device_ctx}, "data": {"x": 1}})
    for i in range(rows):
        con.execute("INSERT INTO events_persisted VALUES (?, ?)", (100 - i, payload))
    con.commit()
    con.close()


# --- Layer 1: registry reads are TRUE (cross-check vs reg.exe) ---------------

@WINDOWS_ONLY
def test_registry_surface_matches_reg_exe():
    """verify's winreg read must equal an independent reg.exe read of the same
    value. Different mechanism, same value -> agreement proves correctness.

    Covers all three registry identity-surface entries (MachineGuid,
    SQMClient MachineId, ProductId), not just the first -- a tester-unbounded
    sweep (v0.1.1-alpha) found the original single-key check left the other
    two _REGISTRY_IDS entries unverified against reg.exe."""
    mod = _load_verify()
    surface = mod.read_registry_surface()

    checks = [
        ("MachineGuid", r"HKLM\SOFTWARE\Microsoft\Cryptography", "MachineGuid"),
        ("SQMClient MachineId", r"HKLM\SOFTWARE\Microsoft\SQMClient", "MachineId"),
        (
            "ProductId",
            r"HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion",
            "ProductId",
        ),
    ]
    for label, hive_path, value_name in checks:
        out = subprocess.run(
            ["reg", "query", hive_path, "/v", value_name],
            capture_output=True,
            text=True,
        ).stdout
        pattern = re.escape(value_name) + r"\s+REG_SZ\s+(\S+)"
        m = re.search(pattern, out)
        assert m, f"unexpected reg.exe output for {label!r}: {out!r}"
        assert surface[label] == m.group(1), (
            f"{label} mismatch: verify={surface[label]!r} reg.exe={m.group(1)!r}"
        )


# --- Layer 2: EventTranscript extraction is CORRECT (fixture DB) --------------

def test_fixture_db_extraction_and_dedup():
    """A synthetic EventTranscript.db yields the emitted device context, and
    duplicate contexts across events dedupe to one."""
    mod = _load_verify()
    fd, dbpath = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        _make_fixture_db(
            dbpath, {"localId": "s:{FAKE-DEVICE-GUID}", "deviceClass": "Windows.Desktop"}, rows=3
        )
        result, err = mod.read_emitted_identifiers(dbpath)
        assert err is None
        contexts = result["distinct_device_contexts"]
        assert len(contexts) == 1  # 3 identical events -> 1 distinct context
        assert contexts[0]["localId"] == "s:{FAKE-DEVICE-GUID}"
    finally:
        os.remove(dbpath)


def test_fixture_db_malformed_payload_is_skipped():
    """A row with non-JSON payload must not crash extraction."""
    mod = _load_verify()
    fd, dbpath = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        con = sqlite3.connect(dbpath)
        con.execute("CREATE TABLE events_persisted (timestamp INTEGER, payload TEXT)")
        con.execute("INSERT INTO events_persisted VALUES (1, 'not json')")
        con.execute(
            "INSERT INTO events_persisted VALUES (2, ?)",
            (json.dumps({"ext": {"device": {"localId": "s:{OK}"}}}),),
        )
        con.commit()
        con.close()
        result, err = mod.read_emitted_identifiers(dbpath)
        assert err is None
        assert result["distinct_device_contexts"][0]["localId"] == "s:{OK}"
    finally:
        os.remove(dbpath)


def test_fixture_db_missing_events_persisted_table_reports_sqlite_error():
    """A DB that exists but lacks the events_persisted table entirely must
    degrade to a sqlite-error, not crash. (tester-unbounded edge-case sweep,
    v0.1.1-alpha.)"""
    mod = _load_verify()
    fd, dbpath = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        con = sqlite3.connect(dbpath)
        con.execute("CREATE TABLE some_other_table (a INTEGER)")
        con.commit()
        con.close()
        result, err = mod.read_emitted_identifiers(dbpath)
        assert result is None
        assert err is not None and err.startswith("sqlite-error")
    finally:
        os.remove(dbpath)


def test_fixture_db_ext_without_device_is_skipped():
    """Events whose payload has `ext` but no (dict-shaped) `ext.device`, or
    no `ext` at all, must be silently skipped -- not counted as a distinct
    device context and not a crash. (tester-unbounded edge-case sweep,
    v0.1.1-alpha.)"""
    mod = _load_verify()
    fd, dbpath = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        con = sqlite3.connect(dbpath)
        con.execute("CREATE TABLE events_persisted (timestamp INTEGER, payload TEXT)")
        rows = [
            json.dumps({"ext": {"other": {"x": 1}}, "data": {}}),  # ext w/o device
            json.dumps({"ext": "not-a-dict"}),  # ext present but wrong shape
            json.dumps({"data": {"x": 1}}),  # no ext at all
        ]
        for i, payload in enumerate(rows, start=1):
            con.execute("INSERT INTO events_persisted VALUES (?, ?)", (i, payload))
        con.commit()
        con.close()
        result, err = mod.read_emitted_identifiers(dbpath)
        assert err is None
        assert result["distinct_device_contexts"] == []
    finally:
        os.remove(dbpath)


def test_fixture_db_temp_copy_cleaned_up_on_error_path():
    """The temp copy made of the DB before reading must be removed even when
    the subsequent sqlite read fails (e.g. --db points at a non-SQLite file).
    Verified by diffing tempdir contents before/after. (tester-unbounded
    edge-case sweep, v0.1.1-alpha.)"""
    mod = _load_verify()
    tmpdir = tempfile.gettempdir()
    fd, dbpath = tempfile.mkstemp(suffix=".db", dir=tmpdir)
    os.close(fd)
    try:
        with open(dbpath, "w", encoding="utf-8") as fh:
            fh.write("not a sqlite database\n")
        before = set(os.listdir(tmpdir))
        result, err = mod.read_emitted_identifiers(dbpath)
        after = set(os.listdir(tmpdir))
        assert result is None
        assert err is not None and err.startswith("sqlite-error")
        assert after - before == set(), f"leftover temp files: {after - before!r}"
    finally:
        os.remove(dbpath)


# --- Layer 3: unavailable paths report HONESTLY ------------------------------

def test_missing_db_reports_not_found():
    mod = _load_verify()
    ghost = os.path.join(tempfile.gettempdir(), "wtfp-no-such-eventtranscript.db")
    result, err = mod.read_emitted_identifiers(ghost)
    assert result is None
    assert err == "not-found"


# --- CLI dispatch (end-to-end through the aggregator) ------------------------

@WINDOWS_ONLY
def test_cli_verify_json_valid():
    proc = _run_cli("--json")
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert "registry_surface" in data
    assert "emitted_status" in data
    assert "MachineGuid" in data["registry_surface"]


@WINDOWS_ONLY
def test_cli_verify_db_override_flows_through_dispatch():
    """The --db override reaches verify.py through the RunnerRegistry dispatch."""
    fd, dbpath = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        _make_fixture_db(dbpath, {"localId": "s:{E2E}"})
        proc = _run_cli("--db", dbpath, "--json")
        assert proc.returncode == 0, proc.stderr
        data = json.loads(proc.stdout)
        assert data["emitted_status"] == "ok"
        assert data["emitted_identifiers"]["distinct_device_contexts"][0]["localId"] == "s:{E2E}"
    finally:
        os.remove(dbpath)


# --- Layer 4: --db argv-parsing honesty (documents known gaps) --------------
#
# main()'s --db handling is a bare `argv.index("--db")` + `i + 1` lookup with
# no validation that a following value exists or that it isn't itself another
# recognized flag. Both tests below currently FAIL: they document real gaps
# found during the tester-unbounded edge-case sweep (v0.1.1-alpha), in the
# same spirit as test_query_firewall_rule_enum_fields_are_strings in
# test_cli.py (a checked-in red test marking a known, not-yet-fixed gap).

def test_db_flag_with_missing_value_should_not_silently_default():
    """`verify --db` with nothing following it should surface an error, not
    silently discard the flag and fall back to reading the *real* default
    EventTranscript.db as if --db had never been passed. Currently FAILS:
    main(["--db"]) returns 0 and reports on _DEFAULT_DB with no warning,
    which could make a test/user believe a fixture --db was honored when it
    silently wasn't."""
    mod = _load_verify()
    rc = mod.main(["--db"])
    assert rc != 0, (
        "main(['--db']) returned 0 -- the missing --db value was silently "
        "ignored and _DEFAULT_DB was used instead of reporting an error"
    )


def test_db_flag_should_not_swallow_next_flag_as_path():
    """`verify --db --json` should not treat the literal string '--json' as
    the intended database path. Currently FAILS: main() takes argv[i + 1]
    unconditionally, so eventtranscript_db becomes the literal '--json' (a
    nonexistent file, silently reported as 'not-found' with the misleading
    DDV-is-off message) while --json *also* still activates JSON mode
    (checked independently via `"--json" in argv`)."""
    mod = _load_verify()
    import contextlib
    import io

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = mod.main(["--db", "--json"])
    data = json.loads(buf.getvalue())
    assert data["eventtranscript_db"] != "--json", (
        "--db swallowed the following --json flag as its path value "
        f"(eventtranscript_db={data['eventtranscript_db']!r})"
    )
