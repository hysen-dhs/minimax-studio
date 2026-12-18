"""Validate release metadata and optional release tag."""
import argparse
import os
import re
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.version import read_release


def verify(tag=None, root=ROOT):
    version = read_release(root)["version"]
    expected = "v" + version
    readme = (root / "README.md").read_text(encoding="utf-8-sig")
    if f"**当前版本：{expected}**" not in readme.splitlines():
        raise ValueError("README.md 当前版本与 VERSION 不一致")
    if tag is not None and tag != expected:
        raise ValueError(f"标签 {tag} 与 {expected} 不一致")
    return expected


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--release", action="store_true", help="Require the version tag at HEAD")
    parser.add_argument("--sync-readme", action="store_true", help="Refresh README from VERSION")
    args = parser.parse_args()
    if args.sync_readme:
        path = ROOT / "README.md"
        text = path.read_text(encoding="utf-8-sig")
        version = read_release()["version"]
        updated, count = re.subn(r"(?m)^\*\*当前版本：v[\d.]+\*\*$",
                                 f"**当前版本：v{version}**", text)
        if count != 1:
            raise ValueError("README 需要唯一版本行")
        if text != updated:
            path.write_text(updated, encoding="utf8")
    ref = os.environ.get("GITHUB_REF", "")
    expected = verify(ref[10:] if ref.startswith("refs/tags/") else None)
    tags = subprocess.check_output(
        ["git", "tag", "--points-at", "HEAD", "--list", "v[0-9]*"], cwd=ROOT, text=True
    ).splitlines() if args.release else []
    if args.release and tags != [expected]:
        raise ValueError(f"HEAD 需要唯一版本标签 {expected}，实际为 {tags}")
    print(expected, "release tag verified" if args.release else "metadata verified")


if __name__ == "__main__":
    try:
        main()
    except ValueError as error:
        sys.exit(str(error))
