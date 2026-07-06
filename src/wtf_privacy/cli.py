"""wtf-privacy CLI entry point.

Built on dazzlecmd-lib's AggregatorEngine, same pattern as AMDead and
wtf-windows. Tools are dispatched from `kits/core.kit.json` ->
`tools/core/<tool>/.wtfp.json` -> the runtime declared in each manifest
(python or powershell). AggregatorEngine + RunnerRegistry do the discovery
and dispatch; this file is just CLI wiring around them.
"""
from __future__ import annotations

import sys
from pathlib import Path

from dazzlecmd_lib import AggregatorEngine

from ._version import DISPLAY_VERSION, __app_name__, __version__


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
    return engine.run(argv)


if __name__ == "__main__":
    sys.exit(main())
