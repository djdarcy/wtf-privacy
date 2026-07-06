# Roadmap

The living roadmap is tracked in **[Issue #1](https://github.com/djdarcy/wtf-privacy/issues/1)**. This file is a summary snapshot.

## Vision

Give Windows users visibility and control over what their machine emits (telemetry from Windows and third-party software) and *when* the OS acts on them (e.g. updates) -- honest harm-reduction and control, not false anonymity claims.

## Phases

| Phase | Theme | Status |
|-------|-------|--------|
| 0 | Prototype: polyglot dispatch on `dazzlecmd-lib` (read-only `status`/`query`) | Done (v0.1.0-alpha) |
| 1 | Rule/profile schema + backup/undo spine (the durable contract every layer compiles from) | Next |
| 2 | P0 OS hardening (DiagTrack/tasks/policy, reversible) | Planned |
| 3 | P1/P2 DNS/hosts + firewall blocking (curated feeds) | Planned |
| 4 | Update-timing control (fold in Stop-Windows-Restarting) | Planned |
| 5 | P4 WinDivert Wireshark-style live rules (pre-signed driver) | Planned |
| 6 | `verify` -- read the Diagnostic Data Viewer store to show emitted identifiers | Planned |

## Design lineage

The architecture (why not a custom NDIS/kernel driver; why layered user-mode; why "verifiable-first") is analyzed in the project's private DWP feasibility doc. See Issue #1 for the public summary.
