#!/usr/bin/env python3
"""Build self-contained skill ZIPs and a source archive without local state."""

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("usage-handoff", "continuous-usage")


def archive(path, files):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as output:
        for source, target in files:
            output.write(source, target)
    with zipfile.ZipFile(path) as output:
        if output.testzip() is not None:
            raise RuntimeError(f"Invalid archive: {path.name}")
    print(path)


def skill_archives(dist):
    helpers = [
        (ROOT / "skills" / name / "scripts/usage_guard.py").read_bytes()
        for name in NAMES
    ]
    if helpers[0] != helpers[1]:
        raise SystemExit("The two self-contained usage helpers must be identical.")
    for name in NAMES:
        source = ROOT / "skills" / name
        files = [
            (path, path.relative_to(source))
            for path in sorted(source.rglob("*"))
            if path.is_file() and "__pycache__" not in path.parts
        ]
        files.append((ROOT / "LICENSE", Path("LICENSE")))
        archive(dist / f"{name}.zip", files)


def source_files():
    files = []
    for item in (
        "README.md",
        "LICENSE",
        ".gitignore",
        "plugin.json",
        ".codex-plugin",
        ".github",
        "docs",
        "scripts",
        "skills",
        "tests",
    ):
        source = ROOT / item
        paths = [source] if source.is_file() else sorted(source.rglob("*"))
        for path in paths:
            if distributable(path):
                files.append((path, Path(ROOT.name) / path.relative_to(ROOT)))
    return files


def distributable(path):
    return (
        path.is_file()
        and "__pycache__" not in path.parts
        and path.suffix not in (".pyc", ".pyo")
    )


def plugin_archive(dist):
    files = [
        (ROOT / name, Path(name))
        for name in ("plugin.json", ".codex-plugin/plugin.json", "LICENSE")
    ]
    for name in NAMES:
        source = ROOT / "skills" / name
        for path in sorted(source.rglob("*")):
            if distributable(path):
                files.append((path, path.relative_to(ROOT)))
    archive(dist / "skills-plugin.zip", files)


def main():
    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    skill_archives(dist)
    plugin_archive(dist)
    archive(dist / "skills-source.zip", source_files())


if __name__ == "__main__":
    main()
