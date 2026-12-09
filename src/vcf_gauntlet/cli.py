"""Build the canonical plain-text corpus or compare a directory with a fresh build."""

import argparse
import shutil
import sys
from collections.abc import Sequence
from pathlib import Path
from tempfile import TemporaryDirectory

from . import __version__
from .base import build_base
from .manifest import CORPUS_PATHS, file_sha256, read_seed, write_manifest
from .reference import build_reference, write_reference

DEFAULT_SEED = "vcf-gauntlet"


def _generate(directory: Path, seed: str) -> None:
    reference = build_reference(seed)
    base = build_base(seed, reference)
    write_reference(directory, reference)
    (directory / "base.vcf").write_text(base, encoding="ascii", newline="\n")
    write_manifest(directory, seed)


def _check_entries(directory: Path, staging: Path | None = None) -> None:
    for path in sorted(directory.iterdir()):
        if path == staging:
            continue
        if path.name not in CORPUS_PATHS:
            raise ValueError(f"unexpected entry: {path}")
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"{path}: expected a regular file")


def build_corpus(directory: Path, seed: str = DEFAULT_SEED) -> None:
    if directory.is_symlink():
        raise ValueError(f"{directory}: expected a corpus directory")
    directory.mkdir(parents=True, exist_ok=True)
    staging = directory / ".vcf-gauntlet-build"
    try:
        staging.mkdir()
    except FileExistsError as error:
        raise ValueError(
            f"build staging directory already exists: {staging}"
        ) from error
    try:
        _check_entries(directory, staging)
        _generate(staging, seed)
        # Stage backups before replacing anything. Publish the manifest last.
        backups = staging / "previous"
        backups.mkdir()
        for name in CORPUS_PATHS:
            target = directory / name
            if target.exists():
                shutil.copy2(target, backups / name)
        installed: list[str] = []
        try:
            for name in CORPUS_PATHS:
                (staging / name).replace(directory / name)
                installed.append(name)
        except OSError:
            for name in reversed(installed):
                previous = backups / name
                if previous.exists():
                    previous.replace(directory / name)
                else:
                    (directory / name).unlink()
            raise
    finally:
        shutil.rmtree(staging)


def verify_corpus(directory: Path) -> None:
    _check_entries(directory)
    seed = read_seed(directory)
    with TemporaryDirectory(prefix="vcf-gauntlet-") as scratch:
        rebuilt = Path(scratch)
        _generate(rebuilt, seed)
        for name in CORPUS_PATHS:
            target = directory / name
            if not target.is_file():
                raise ValueError(f"missing file: {target}")
            expected = file_sha256(rebuilt / name)
            actual = file_sha256(target)
            if actual != expected:
                raise ValueError(
                    f"{target}: expected sha256 {expected}, found {actual}"
                )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="vcf-gauntlet", description=__doc__)
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build", help="generate a corpus directory")
    build.add_argument("--out", required=True, type=Path, metavar="DIR")
    build.add_argument("--seed", default=DEFAULT_SEED)
    verify = commands.add_parser("verify", help="compare every file with a fresh build")
    verify.add_argument("directory", type=Path, metavar="DIR")
    args = parser.parse_args(argv)
    try:
        if args.command == "build":
            build_corpus(args.out, args.seed)
            print(f"Built {len(CORPUS_PATHS)} files in {args.out}")
        else:
            verify_corpus(args.directory)
            print(f"Verified {len(CORPUS_PATHS)} files in {args.directory}")
    except (ValueError, OSError) as error:
        print(f"vcf-gauntlet: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
