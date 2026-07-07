# wtf-privacy (`wtfp`)

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL%20v3-green.svg)](https://www.gnu.org/licenses/agpl-3.0.html)
[![Platform](https://img.shields.io/badge/platform-Windows-lightgrey.svg)](#)

> **Your Windows box should be your own -- know and control what it tells the world.**

A CLI (maybe growing toward a GUI) that gives Windows users visibility and control over the telemetry their machine emits -- from Windows itself and from third-party software -- plus control over *when* the OS does things like apply updates. The pivot from the `wtf-*` family's **diagnosis** tools ("why did my PC do that?") to **agency** ("stop my PC doing that").

> **Status: pre-alpha prototype.** Today this ships two **read-only** reporting tools that prove the architecture. The blocking/hardening layers are on the roadmap below. See [What this does and does NOT protect against](#what-this-does-and-does-not-protect-against) before you rely on it for anything.

Built on the [dazzlecmd-lib](https://github.com/DazzleLib/dazzlecmd-lib) `AggregatorEngine` -- the same manifest/kit/dispatch pattern as [wtf-windows](https://github.com/djdarcy/wtf-windows) -- which lets each tool be written in whatever language fits (Python for logic, PowerShell for Windows queries, and native code later) while presenting one CLI.

## Why wtf-privacy?

A privacy-conscious user should be able to (a) *see* what their machine is sending, (b) *reduce* it at the source, and (c) decide *when* the OS acts on them -- the same way a Linux box doesn't quietly ship a pile of identifiers upstream. This is about **control and informed harm-reduction**, framed honestly: it does not promise anonymity it cannot deliver.

## Installation

```bash
git clone https://github.com/djdarcy/wtf-privacy.git
cd wtf-privacy
pip install -e .
```

## Usage

```bash
# List available tools
wtfp list

# Report DiagTrack telemetry service + AllowTelemetry policy (read-only)
wtfp status
wtfp status --json

# Report telemetry-adjacent service / firewall / DNS-cache state (read-only)
wtfp query
wtfp query -Json

# Show the device identity surface -- registry identifiers + emitted telemetry (read-only)
wtfp verify
wtfp verify --json

# Tool metadata / version
wtfp info status
wtfp --version
```

Every tool is also runnable standalone (no `wtfp` wrapper needed):

```bash
python tools/core/status/status.py --json
powershell -File tools/core/query/query.ps1 -Json
```

## Included tools (pre-alpha)

| Tool | Command | Runtime | Description | Privileges |
|------|---------|---------|-------------|------------|
| status | `wtfp status` | Python (`winreg`) | DiagTrack service start mode + AllowTelemetry policy | User |
| query | `wtfp query` | PowerShell | Telemetry-adjacent service / firewall / DNS-cache state | User |
| verify | `wtfp verify` | Python (`sqlite3`) | Device identity surface: registry identifiers + emitted telemetry (from `EventTranscript.db`) | User (emitted telemetry needs Admin) |

All three are **read-only** -- they report state and change nothing.

## Roadmap (layered, verifiable-first)

The design deliberately avoids a custom kernel driver (un-shippable to normal users, and blind to TLS-encrypted identifiers anyway). Instead it layers user-mode primitives, cheapest and most verifiable first:

1. **P0 -- OS hardening**: disable telemetry at the source (DiagTrack, scheduled tasks, policy), fully reversible.
2. **P1/P2 -- DNS/hosts + firewall**: block telemetry domains/IPs/processes (consuming curated feeds like WindowsSpyBlocker).
3. **Update control**: defer/block Windows Update until *you* choose (folding in the [Stop-Windows-Restarting](https://github.com/djdarcy/Stop-Windows-Restarting) idea).
4. **P4 -- Wireshark-style live rules** via the pre-signed WinDivert driver (no driver-signing burden on users).
5. **Verify** -- read Microsoft's own Diagnostic Data Viewer store to *show* users which device identifiers are actually being emitted, before/after a change.

See Issue #1 (Roadmap) for the live plan.

## What this does and does NOT protect against

**Does** (routine harm-reduction, verifiable on-box): reduce and block routine telemetry from Windows and third-party apps; give you control over update timing; show you what's being emitted.

**Does NOT**: make you anonymous. It cannot defeat server-side correlation, identity linkage that happens the moment you sign into a Microsoft account, or identifiers carried inside TLS that never appear in cleartext on the wire. Some channels (activation, certain authenticated services) can't be fully blocked without breaking the OS. Treat this as *control over routine data flow*, not as an anonymity tool.

## Related projects

- [wtf-windows](https://github.com/djdarcy/wtf-windows) -- Windows diagnostics (architectural sibling)
- [Stop-Windows-Restarting](https://github.com/djdarcy/Stop-Windows-Restarting) -- update-restart control (to be folded in)
- [dazzlecmd-lib](https://github.com/DazzleLib/dazzlecmd-lib) -- the `AggregatorEngine` this is built on

## License

Copyright (C) 2026 Dustin Darcy

Licensed under the GNU Affero General Public License v3.0 -- see [LICENSE](LICENSE).
