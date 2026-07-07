"""CLI-level tests for wtf-privacy: real subprocess invocations of the aggregator.

These exercise the full dazzlecmd-lib dispatch chain (kit discovery ->
manifest parse -> RunnerRegistry -> python/powershell runtime), which is
exactly what unit-level mocks cannot cover. They invoke `python -m wtf_privacy`
rather than the `wtfp` console script so the suite runs without relying on the
entry point being on PATH.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys

import pytest

WINDOWS_ONLY = pytest.mark.skipif(
    sys.platform != "win32", reason="wtf-privacy tools target Windows"
)


def _run(*args, timeout=60):
    """Invoke `python -m wtf_privacy <args>` and return CompletedProcess."""
    return subprocess.run(
        [sys.executable, "-m", "wtf_privacy", *args],
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def test_version_runs():
    proc = _run("--version")
    assert proc.returncode == 0
    # Version-agnostic: don't hardcode the number (breaks on every bump).
    assert "wtf-privacy" in proc.stdout
    assert re.search(r"\d+\.\d+\.\d+", proc.stdout)


def test_list_shows_both_tools():
    proc = _run("list")
    assert proc.returncode == 0
    assert "status" in proc.stdout
    assert "query" in proc.stdout


def test_info_status_reports_python_runtime():
    proc = _run("info", "status")
    assert proc.returncode == 0
    assert "python" in proc.stdout.lower()


def test_info_query_reports_powershell_runtime():
    proc = _run("info", "query")
    assert proc.returncode == 0
    assert "powershell" in proc.stdout.lower()


def test_unknown_tool_errors():
    proc = _run("definitely-not-a-tool")
    assert proc.returncode != 0
    assert "invalid choice" in proc.stderr.lower() or "error" in proc.stderr.lower()


def test_help_lists_tools_and_examples():
    """Regression: `wtfp -h` must surface the tool names + examples so users
    don't have to trigger an error to discover them (tester finding, v0.1.0).

    The engine suppresses subcommands from the default help; the epilog
    builder in cli.py restores discoverability. This test guards that fix.
    """
    proc = _run("-h")
    assert proc.returncode == 0
    out = proc.stdout
    assert "available tools:" in out
    assert "status" in out and "query" in out
    assert "examples:" in out


@WINDOWS_ONLY
def test_status_python_dispatch_json():
    """Python-runtime tool returns well-formed JSON with the expected keys."""
    proc = _run("status", "--json")
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert set(data) >= {
        "diagtrack_start_raw",
        "diagtrack_start",
        "allow_telemetry_policy",
        "platform_supported",
    }
    assert data["platform_supported"] is True
    # start mode should map to a known label, never a raw int leaking through
    assert isinstance(data["diagtrack_start"], str)


@WINDOWS_ONLY
def test_query_powershell_dispatch_json():
    """PowerShell-runtime tool returns well-formed JSON; the single-object
    -vs- array gotcha means arrays must survive ConvertTo-Json as lists."""
    proc = _run("query", "-Json")
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert "diagtrack_service" in data
    assert "telemetry_firewall_rules" in data
    assert "dns_cache_telemetry_hits" in data
    # enum fields must be readable strings, not raw enum ints
    svc = data["diagtrack_service"]
    if svc:
        assert isinstance(svc.get("Status"), str)


@WINDOWS_ONLY
def test_query_reports_readonly_and_makes_no_changes():
    """Sanity: two consecutive query runs are idempotent (read-only tool)."""
    first = _run("query", "-Json")
    second = _run("query", "-Json")
    assert first.returncode == 0 and second.returncode == 0
    d1 = json.loads(first.stdout)
    d2 = json.loads(second.stdout)
    # DiagTrack service state should not change just from querying it
    assert d1["diagtrack_service"] == d2["diagtrack_service"]


@WINDOWS_ONLY
def test_query_firewall_rule_enum_fields_are_strings():
    """Regression test for the enum-int-vs-string gotcha applied to
    telemetry_firewall_rules entries.

    query.ps1's Select-Object casts diagtrack_service's Status/StartType with
    .ToString() (the documented, fixed gotcha -- see HV.4 in the checklist),
    but the *same* Select-Object pipeline for telemetry-matching firewall
    rules does not apply the same cast to Enabled/Direction/Action, which are
    also enums (Microsoft.PowerShell.Cmdletization.GeneratedTypes.NetSecurity.*).
    Confirmed via direct inspection: Get-NetFirewallRule's Enabled/Direction/
    Action render as "True"/"Outbound"/"Allow" via .ToString(), but
    ConvertTo-Json on the un-cast properties emits raw ints (1/2/2) instead.

    This test currently FAILS on a box with at least one telemetry-matching
    firewall rule -- it documents a real coverage gap found during the
    v0.1.0-alpha checklist run, not yet fixed in tools/core/query/query.ps1.
    """
    proc = _run("query", "-Json")
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    rules = data["telemetry_firewall_rules"]
    for rule in rules:
        assert isinstance(rule.get("Enabled"), str), (
            f"Enabled leaked as raw value {rule.get('Enabled')!r} "
            f"({type(rule.get('Enabled')).__name__}), expected a string like 'True'"
        )
        assert isinstance(rule.get("Direction"), str), (
            f"Direction leaked as raw value {rule.get('Direction')!r}, "
            "expected a string like 'Outbound'"
        )
        assert isinstance(rule.get("Action"), str), (
            f"Action leaked as raw value {rule.get('Action')!r}, "
            "expected a string like 'Allow'"
        )
