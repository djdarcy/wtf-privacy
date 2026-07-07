# Changelog

All notable changes to wtf-privacy are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [PEP 440](https://peps.python.org/pep-0440/) versioning.

## [Unreleased]

## [0.1.2-alpha] - 2026-07-07

### Added

- `wtfp verify` -- a read-only tool that shows the device identity surface: the registry identifiers rewrite-at-source would rotate (`MachineGuid`, `SQMClient MachineId`, `ProductId`), plus the emitted telemetry identifiers from Windows' own Diagnostic Data Viewer store (`EventTranscript.db`) when available. Degrades honestly (UNAVAILABLE when "View diagnostic data" is off, NEEDS ADMIN for the SYSTEM-protected store). Reads only Python stdlib `sqlite3` + `json`. A `--db PATH` override enables fixture-based testing. This is the honest before/after oracle for rewrite-at-source.
- Test suite for `verify` (`tests/test_verify.py`): registry reads cross-checked against `reg.exe`, EventTranscript extraction verified against synthetic fixture DBs, honest degradation on missing/malformed/non-SQLite inputs, and `--db` argv-parsing regression tests. Human checklist `tests/checklists/v0.1.1-alpha__Tool__verify-identity-surface.md` covers the real-DDV gold-standard cross-check against the Diagnostic Data Viewer app.

### Fixed

- `wtfp verify --db` with no following path now errors instead of silently reading the real default `EventTranscript.db`; `--db --json` no longer swallows `--json` as the database path. (Both found by a tester-unbounded edge-case sweep and regression-tested.)

## [0.1.1-alpha] - 2026-07-06

### Added

- `wtfp -h` now lists the available tools and example commands. Previously the help showed only `-h`/`--version`, so a user had to trigger an error to discover tool names. Implemented via an `epilog_builder` that reuses the lib's `build_list_entries`, so names/descriptions stay in sync with `wtfp list`.

## [0.1.0-alpha] - 2026-07-06

### Added

- Initial pre-alpha prototype: `wtfp` CLI built on `dazzlecmd-lib`'s `AggregatorEngine`.
- `wtfp status` -- Python-runtime tool reporting DiagTrack service start mode and the `AllowTelemetry` policy value (read-only, via `winreg`).
- `wtfp query` -- PowerShell-runtime tool reporting telemetry-adjacent service, firewall-rule, and DNS-cache state (read-only).
- Core kit (`kits/core.kit.json`) and `.wtfp.json` tool manifests.
- Automated test suite (13 tests) covering polyglot dispatch, JSON output, error paths, and read-only idempotency.
- Human test checklist (`tests/checklists/v0.1.0-alpha__Feature__polyglot-dispatch-prototype.md`).

### Notes

- This release is a **feasibility prototype** proving the polyglot (Python + PowerShell) dispatch architecture. Both tools are read-only; blocking/hardening layers are on the roadmap (Issue #1).

[Unreleased]: https://github.com/djdarcy/wtf-privacy/compare/v0.1.2a1...HEAD
[0.1.0-alpha]: https://github.com/djdarcy/wtf-privacy/releases/tag/v0.1.0a1
