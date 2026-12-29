"""Construit l'archive ZIP HACS avec le contenu de l'intégration à la racine."""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def build(output_dir: Path, tag: str | None = None, root: Path = ROOT) -> Path:
    """Vérifie la version et crée une archive reproductible."""
    source = root / "custom_components" / "groupexa"
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    hacs = json.loads((root / "hacs.json").read_text(encoding="utf-8"))
    version = manifest["version"]
    if tag is not None:
        tag_version = tag.removeprefix("v")
        if tag_version != version:
            raise SystemExit(
                f"Le tag {tag!r} ne correspond pas à la version du manifest {version!r}."
            )
    filename = hacs.get("filename")
    if hacs.get("zip_release") is not True or filename != "groupexa.zip":
        raise SystemExit(
            "hacs.json doit activer zip_release avec filename=groupexa.zip."
        )

    files: list[tuple[str, Path]] = []
    for path in sorted(source.rglob("*")):
        rel = path.relative_to(source)
        if "__pycache__" in rel.parts or path.suffix in (".pyc", ".pyo"):
            continue
        if path.name == ".DS_Store":
            continue
        if path.is_symlink():
            raise SystemExit(f"Lien symbolique non pris en charge : {rel}")
        if path.is_file():
            files.append((rel.as_posix(), path))

    names = {name for name, _ in files}
    missing = {"__init__.py", "manifest.json"} - names
    if missing:
        raise SystemExit(f"Fichiers manquants : {', '.join(sorted(missing))}")

    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / filename
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, path in files:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes())
    with zipfile.ZipFile(output) as archive:
        bad = archive.testzip()
        if bad is not None:
            raise SystemExit(f"Archive corrompue : {bad}")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", help="Tag de la release (avec ou sans préfixe v)")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    output = build(args.output_dir, args.tag)
    with zipfile.ZipFile(output) as archive:
        sys.stdout.write(f"{output} : {len(archive.namelist())} fichiers\n")


if __name__ == "__main__":
    main()
