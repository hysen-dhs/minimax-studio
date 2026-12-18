"""Read Studio release metadata without loading the application."""
from datetime import date
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
SEMVER = r"(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){2}"


def read_release(root=ROOT):
    version = (root / "VERSION").read_text(encoding="utf-8-sig").strip()
    if not re.fullmatch(SEMVER, version):
        raise ValueError("VERSION 必须是 主版本.次版本.修订号")
    history = []
    for line in (root / "CHANGELOG.md").read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("## "):
            match = re.fullmatch(rf"## \[({SEMVER})\] - (\d{{4}}-\d{{2}}-\d{{2}})", line)
            if not match:
                raise ValueError(f"更新日志标题错误：{line}")
            number, day = match.groups()
            date.fromisoformat(day)
            if history:
                last = history[-1]
                if (tuple(map(int, number.split("."))) >= tuple(map(int, last["version"].split(".")))
                        or day > last["date"]):
                    raise ValueError("更新日志须按版本与日期倒序排列")
            history.append(dict(version=number, date=day, changes=[]))
        elif history and line.startswith("- ") and line[2:].strip():
            history[-1]["changes"].append(line[2:].strip())
    if not history or history[0]["version"] != version or not all(h["changes"] for h in history):
        raise ValueError("CHANGELOG.md 缺少变更条目或首项与 VERSION 不一致")
    return dict(version=version, history=history)
