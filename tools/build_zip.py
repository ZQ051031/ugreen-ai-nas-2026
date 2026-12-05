"""Build the official upload directory as a reproducible ZIP."""

import argparse
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skill" / "media-handoff-preflight"


def build(output: Path) -> None:
    files = []
    for source in sorted(SKILL.rglob("*")):
        relative = source.relative_to(SKILL)
        if not source.is_symlink() and source.is_dir() and relative.parts[0] == "references":
            continue
        if (source.is_symlink() or not source.is_file() or source.suffix != ".md"
                or (relative != Path("SKILL.md") and relative.parts[0] != "references")):
            raise ValueError(f"Unexpected package path: {relative}")
        files.append(source)
    if SKILL / "SKILL.md" not in files:
        raise ValueError("Missing SKILL.md")
    with ZipFile(output, "w") as archive:
        for source in files:
            relative = source.relative_to(SKILL)
            info = ZipInfo(f"{SKILL.name}/{relative.as_posix()}")
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, source.read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", type=Path, default=ROOT / f"{SKILL.name}.zip")
    build(parser.parse_args().output)
