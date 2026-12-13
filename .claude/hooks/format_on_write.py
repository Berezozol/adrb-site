"""PostToolUse hook (Edit|Write): run ``ruff format`` on a just-written Python file.

Runs inside the ``web`` container (host Python is blocked on this machine), where the
project is mounted at ``/app``; the host project root is passed as the first argument.
Templates and static files are left alone: the project has no formatter for them. Never
blocks and prints nothing, so the hook costs no tokens.
"""

from __future__ import annotations

import contextlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

APP = Path("/app")


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        path = str((payload.get("tool_input") or {}).get("file_path") or "")
        root = sys.argv[1] if len(sys.argv) > 1 else payload.get("cwd") or ""
    except (ValueError, AttributeError):
        return 0
    normal = path.replace("\\", "/")
    base = root.replace("\\", "/").rstrip("/") + "/"
    if not normal.endswith(".py") or not root or not normal.lower().startswith(base.lower()):
        return 0
    target = (APP / normal[len(base) :]).resolve()
    ruff = shutil.which("ruff")
    if not ruff or not target.is_relative_to(APP) or not target.is_file():
        return 0
    with contextlib.suppress(OSError, subprocess.SubprocessError):
        subprocess.run(  # noqa: S603 - fixed binary, a file inside /app as the only argument
            [ruff, "format", "--force-exclude", "--quiet", str(target)],
            cwd=APP,
            capture_output=True,
            timeout=30,
            check=False,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
