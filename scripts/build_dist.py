#!/usr/bin/env python3
"""Build self-contained skill ZIPs and a source archive without local state."""

from pathlib import Path
import zipfile


ROOT = Path(__file__).resolve().parents[1]
NAMES = ("usage-handoff", "continuous-usage")


def archive(path, files):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as output:
        for source, target in files:
            output.write(source, target)
    with zipfile.ZipFile(path) as output:
        if output.testzip() is not None:
            raise RuntimeError(f"Invalid archive: {path.name}")
    print(path.relative_to(ROOT))


def main():
    helpers = [
        (ROOT / "skills" / name / "scripts/usage_guard.py").read_bytes()
        for name in NAMES
    ]
    if helpers[0] != helpers[1]:
        raise SystemExit("The two self-contained usage helpers must be identical.")
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    for name in NAMES:
        source = ROOT / "skills" / name
        files = [
            (path, path.relative_to(source))
            for path in sorted(source.rglob("*"))
            if path.is_file() and "__pycache__" not in path.parts
        ]
        files.append((ROOT / "LICENSE", Path("LICENSE")))
        archive(dist / f"{name}.zip", files)
    files = []
    for item in (
        "README.md",
        "LICENSE",
        ".gitignore",
        ".github",
        "docs",
        "scripts",
        "skills",
        "tests",
    ):
        source = ROOT / item
        paths = [source] if source.is_file() else sorted(source.rglob("*"))
        for path in paths:
            if (
                path.is_file()
                and "__pycache__" not in path.parts
                and path.suffix not in (".pyc", ".pyo")
            ):
                files.append((path, Path(ROOT.name) / path.relative_to(ROOT)))
    archive(dist / "skills-source.zip", files)


if __name__ == "__main__":
    main()
