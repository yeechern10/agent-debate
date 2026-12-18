"""Copy the skill's topic-worktree instruction files into a linked worktree.

Usage: python workspace.py <worktree root>
Replaces {{SKILL}} with this skill's absolute path so @imports resolve wherever it is installed.
"""

from pathlib import Path
import sys

SKILL = Path(__file__).resolve().parents[1]
SOURCE = SKILL / "workspace"


def install(root):
    root = Path(root)
    if not (root / ".git").is_file():
        raise ValueError("target must be a linked topic worktree root")
    written = []
    for src in sorted(SOURCE.glob("*.md")):
        text = src.read_text(encoding="utf-8").replace("{{SKILL}}", SKILL.as_posix())
        (root / src.name).write_text(text, encoding="utf-8", newline="\n")
        written.append(src.name)
    return written


if __name__ == "__main__":
    try:
        (target,) = sys.argv[1:]
        print("\n".join(install(target)))
    except (ValueError, OSError) as e:
        sys.exit(str(e))
