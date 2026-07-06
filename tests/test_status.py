"""Unit tests for the status.py tool's pure logic.

The tool lives at tools/core/status/status.py (outside the package), so we
load it by path with importlib -- the same file the aggregator dispatches.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

_STATUS_PATH = (
    Path(__file__).resolve().parents[1] / "tools" / "core" / "status" / "status.py"
)


def _load_status_module():
    spec = importlib.util.spec_from_file_location("_wtfp_status_under_test", _STATUS_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_status_file_exists():
    assert _STATUS_PATH.is_file()


def test_start_value_mapping_is_complete():
    mod = _load_status_module()
    # The five documented service Start values must all map to labels.
    assert mod._START_VALUES[2] == "Automatic"
    assert mod._START_VALUES[4] == "Disabled"
    assert set(mod._START_VALUES) == {0, 1, 2, 3, 4}


@pytest.mark.skipif(sys.platform != "win32", reason="winreg only on Windows")
def test_collect_status_shape():
    mod = _load_status_module()
    data = mod.collect_status()
    assert set(data) >= {
        "diagtrack_start_raw",
        "diagtrack_start",
        "allow_telemetry_policy",
        "platform_supported",
    }
    # label must be one of the known strings (never Unknown for a real box,
    # but NotFound is acceptable if the key is absent)
    assert data["diagtrack_start"] in set(mod._START_VALUES.values()) | {"NotFound", "Unknown"}


@pytest.mark.skipif(sys.platform != "win32", reason="winreg only on Windows")
def test_main_json_output_parses(capsys):
    import json

    mod = _load_status_module()
    rc = mod.main(["--json"])
    assert rc == 0
    out = capsys.readouterr().out
    data = json.loads(out)
    assert data["platform_supported"] is True
