"""wtf-privacy CLI entry point.

Built on dazzlecmd-lib's AggregatorEngine, same pattern as
wtf-windows. Tools are dispatched from `kits/core.kit.json` ->
`tools/core/<tool>/.wtfp.json` -> the runtime declared in each manifest
(python or powershell). AggregatorEngine + RunnerRegistry do the discovery
and dispatch; this file is just CLI wiring around them.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

from dazzlecmd_lib import AggregatorEngine
from dazzlecmd_lib.default_meta_commands import build_list_entries

from ._version import DISPLAY_VERSION, __app_name__, __version__

# Concrete examples shown under `wtfp -h`. Order = a sensible first-use path.
_EXAMPLES = [
    ("wtfp status", "DiagTrack service + AllowTelemetry policy (read-only)"),
    ("wtfp status --json", "same, machine-readable"),
    ("wtfp query", "telemetry-adjacent service / firewall / DNS state"),
    ("wtfp info status", "show a tool's metadata"),
]


def _truncate(text: str, width: int) -> str:
    """Trim to `width` columns with an ASCII ellipsis (codepage-safe)."""
    if width < 4 or len(text) <= width:
        return text
    return text[: width - 3].rstrip() + "..."


def _build_epilog(projects, engine) -> str:
    """Render the tool list + examples shown under `wtfp -h`.

    argparse suppresses the subcommands from the default help, so without
    this a user can't discover the tools without triggering an error. This
    reuses the lib's ``build_list_entries`` so the names/descriptions stay
    in sync with `wtfp list`.
    """
    cols = shutil.get_terminal_size((80, 24)).columns
    out: list[str] = []

    try:
        entries = build_list_entries(projects, engine, "default", None)
        rows = sorted((e["name"], e.get("description", "")) for e in entries)
    except Exception:
        rows = sorted((p.name, getattr(p, "description", "") or "") for p in projects)

    if rows:
        label = max(len(name) for name, _ in rows)
        out.append("available tools:")
        for name, desc in rows:
            out.append(f"  {name.ljust(label)}  {_truncate(desc, cols - label - 4)}")
        out.append("")

    out.append("other commands:")
    out.append("  list           list all tools (full table)")
    out.append("  info <tool>    show a tool's metadata")
    out.append("")

    out.append("examples:")
    ex_w = max(len(cmd) for cmd, _ in _EXAMPLES)
    for cmd, note in _EXAMPLES:
        out.append(f"  {cmd.ljust(ex_w)}  {note}")

    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]

    # Source layout: src/wtf_privacy/cli.py -> repo root holds kits/, tools/.
    project_root_hint = Path(__file__).resolve().parents[2]

    engine = AggregatorEngine(
        name=__app_name__,
        command="wtfp",
        tools_dir="tools",
        kits_dir="kits",
        manifest=".wtfp.json",
        version_info=(DISPLAY_VERSION, __version__),
        description="Give Windows users control over what their box tells the world.",
        project_root=str(project_root_hint),
    )
    engine.epilog_builder = lambda projects: _build_epilog(projects, engine)
    return engine.run(argv)


if __name__ == "__main__":
    sys.exit(main())
