"""Checksums and provenance for the files generated in a corpus build."""

import hashlib
import json
from pathlib import Path

from . import __version__

BASE_PATHS = ("base.vcf", "reference.fa", "reference.fa.fai")
MANIFEST_PATH = "manifest.json"
CORPUS_PATHS = (*BASE_PATHS, MANIFEST_PATH)


def file_sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_manifest(directory: Path, seed: str) -> None:
    files = [
        {
            "path": name,
            "sha256": file_sha256(directory / name),
            "size": (directory / name).stat().st_size,
            "defect_id": None,
        }
        for name in BASE_PATHS
    ]
    manifest = {"generator_version": __version__, "seed": seed, "files": files}
    (directory / MANIFEST_PATH).write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )


def read_seed(directory: Path) -> str:
    path = directory / MANIFEST_PATH
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"{path}: expected a regular manifest file")
    try:
        data = json.loads(path.read_bytes())
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ValueError(f"{path}: {error}") from error
    if not isinstance(data, dict) or not isinstance(data.get("seed"), str):
        raise ValueError(f"{path}: expected a string seed")
    seed: str = data["seed"]
    return seed
