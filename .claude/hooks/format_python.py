"""PostToolUse hook: format and lint a Python file right after Claude edits it.

Claude Code passes a JSON description of the tool call on stdin, including
``tool_input.file_path``. For ``.py`` files we run ``ruff format`` and
``ruff check --fix``. If problems remain that ruff cannot fix automatically,
we exit with code 2: Claude Code then shows our stderr to Claude, which can
fix the issue in its next step. Any other file type is ignored (exit 0).
"""

import json
import subprocess
import sys
from pathlib import Path


def main() -> int:
    event = json.load(sys.stdin)
    file_path = event.get("tool_input", {}).get("file_path", "")
    path = Path(file_path)
    if path.suffix != ".py" or not path.is_file():
        return 0

    # Fix first, then format: fixes (e.g. removing an unused import) can leave
    # layout behind that the formatter then cleans up.
    result = subprocess.run(
        ["ruff", "check", "--fix", "--quiet", str(path)],
        capture_output=True,
        text=True,
        check=False,
    )
    subprocess.run(["ruff", "format", "--quiet", str(path)], check=False)
    if result.returncode != 0:
        print(f"ruff found problems it cannot fix in {path}:", file=sys.stderr)
        print(result.stdout, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
