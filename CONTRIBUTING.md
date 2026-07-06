# Contributing to wtf-privacy

Thank you for considering contributing to wtf-privacy!

## Code of Conduct

Please note that this project is released with a Contributor Code of Conduct.
By participating in this project you agree to abide by its terms.

## Development Setup

### Prerequisites

- **Windows 10 or 11** -- the tools read Windows state (registry, services, firewall, DNS)
- **PowerShell 5.1+** (built into Windows 10/11)
- **Python 3.10+**
- **Git**

### Clone and Install

```bash
git clone https://github.com/djdarcy/wtf-privacy.git
cd wtf-privacy
python -m venv .venv
.venv\Scripts\activate     # Windows cmd
# or: source .venv/Scripts/activate   # Git Bash
pip install -e ".[dev]"
```

### Verify Installation

```bash
wtfp --version             # Should show PREALPHA 0.1.0-alpha
wtfp list                  # Should show 'status' and 'query'
wtfp status --json         # Python-runtime tool
wtfp query -Json           # PowerShell-runtime tool
```

## Project Structure

```
wtf-privacy/
  src/wtf_privacy/
    cli.py                 # Entry point: wtfp <tool> [args] (dazzlecmd-lib AggregatorEngine)
    _version.py            # Version constants (updated by git hooks)
  tools/
    core/
      status/              # Python-runtime tool (.wtfp.json + status.py)
      query/               # PowerShell-runtime tool (.wtfp.json + query.ps1)
  kits/
    core.kit.json          # Default kit
  tests/
    checklists/            # Human test checklists
  scripts/
    repokit-common/        # git subtree (DazzleTools/git-repokit-common)
```

## How It Works

1. `cli.py` constructs a `dazzlecmd-lib` `AggregatorEngine` (`command="wtfp"`, `manifest=".wtfp.json"`).
2. The engine discovers kits and tools, parses each `.wtfp.json` manifest.
3. `RunnerRegistry` dispatches by `runtime.type`: `python` imports the entry point; `shell`/`powershell` runs the script via subprocess.

## Adding a Tool

Create `tools/<namespace>/<name>/.wtfp.json` declaring the runtime (`python` or `shell`+`powershell`) and script, add the tool to `kits/core.kit.json`, and write the script. Keep read-only tools truly read-only.

## Running Tests

```bash
pytest                     # Run all tests
pytest -v                  # Verbose
```

When you finish a batch of automated tests for user-visible behavior, also add a human test checklist under `tests/checklists/`.

## Versioning

Version info lives in `src/wtf_privacy/_version.py`. Don't edit `__version__` directly -- git hooks update it. To bump: edit `MAJOR`, `MINOR`, `PATCH`, `PHASE`.

## How Can I Contribute?

### Reporting Bugs

- Use [GitHub Issues](https://github.com/djdarcy/wtf-privacy/issues)
- Include `wtfp --version` and your Windows version (`winver`)

### Pull Requests

1. Fork, branch from `main`, make focused changes
2. Run `pytest` and confirm tests pass
3. Submit a PR -- one tool or feature per PR

## Related Projects

- [wtf-windows](https://github.com/djdarcy/wtf-windows) -- architectural sibling
- [dazzlecmd-lib](https://github.com/DazzleLib/dazzlecmd-lib) -- the engine this is built on
