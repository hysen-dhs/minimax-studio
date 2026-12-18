"""Offline repository checks. Never import Studio or open the user database."""

import json
from pathlib import Path
import re
import subprocess
import sys

from check_version import verify

ROOT = Path(__file__).resolve().parents[1]


def check(path: Path) -> None:
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix == ".py":
        compile(text, str(path), "exec")
    elif path.suffix in {".js", ".cjs"}:
        subprocess.run(["node", "--check", str(path)], check=True)
    elif path.suffix == ".json":
        json.loads(text)
    elif path.suffix == ".md":
        for href in re.findall(r"\]\(([^)]+)\)", text):
            if href.startswith(("https://", "http://", "#")):
                continue
            target = (path.parent / href.split("#")[0]).resolve()
            if not target.is_relative_to(ROOT) or not target.exists():
                raise ValueError(f"无效的仓库链接 {href}")
        if path.name == "SKILL.md":
            header = re.match(r"\A---\n(.*?)\n---\n", text, re.S)
            if not header:
                raise ValueError("缺少 Skill 文档头")
            name = path.parent.name
            if not re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", name):
                raise ValueError("Skill 目录名无效")
            if f"name: {name}" not in header[1].splitlines():
                raise ValueError("Skill 名称和目录不一致")
            if not re.search(r"^description: +\S", header[1], re.M):
                raise ValueError("缺少 Skill 描述")


def main() -> int:
    required = {"README.md", "CONTRIBUTING.md", "AGENTS.md", ".agents/README.md",
                "backend/app.py", "frontend/app.js", "workflows/base.json"}
    paths = {ROOT / name for name in required}
    for folder in ("backend", "frontend", "workflows", "docs", "scripts", "tests", ".agents/skills"):
        paths.update(p for p in (ROOT / folder).rglob("*")
                     if p.suffix in {".py", ".js", ".cjs", ".json", ".md"} and p.is_file())
    for pattern in ("*.json", "*.py", "*.cjs", "*.md"):
        paths.update(ROOT.glob(pattern))
    paths.update(d / "SKILL.md" for d in (ROOT / ".agents/skills").iterdir() if d.is_dir())
    errors = 0
    try:
        verify()
    except (OSError, ValueError) as exc:
        print(exc, file=sys.stderr)
        errors += 1
    for path in sorted(paths):
        try:
            check(path)
        except (OSError, ValueError, SyntaxError, subprocess.CalledProcessError) as exc:
            print(f"{path.relative_to(ROOT)}: {exc}", file=sys.stderr)
            errors += 1
    print(f"{len(paths)} files checked, {errors} errors")
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
