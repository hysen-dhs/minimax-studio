"""Build the application-only ZIP for an existing AIGC installation."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
from check_version import verify

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "VERSION", "CHANGELOG.md", "backend/version.py",
    "backend/app.py", "backend/workspace.py", "backend/projects.py", "frontend/projects.js", "backend/launch.py", "backend/references.py",
    "backend/engine.cmd", "frontend/app.js", "frontend/gallery.js", "frontend/gallery.css", "frontend/references.js",
    "frontend/index.html", "frontend/style.css", "frontend/lake.png",
    "frontend/lucide.min.js", "frontend/lucide-LICENSE.txt",
    "workflows/base.json", "requirements.txt",
)


def main():
    target = ROOT / f"dist/Studio-{verify()}-runtime.zip"
    target.parent.mkdir(exist_ok=True)
    tmp = target.with_suffix(".tmp")
    with ZipFile(tmp, "w", ZIP_DEFLATED) as archive:
        for file in FILES:
            archive.write(ROOT / file, "Studio/" + file)
        for action in ("Start", "Stop"):
            name = action + "-Studio.cmd"
            archive.write(ROOT / "backend" / name, name)
        for folder in ("database", "temp", "logs"):
            archive.writestr(f"Studio/{folder}/", b"")
    with ZipFile(tmp) as archive:
        if archive.testzip() or any("test" in n.lower() for n in archive.namelist()):
            raise ValueError("Invalid runtime package")
    tmp.replace(target)
    print(target)


if __name__ == "__main__":
    main()
