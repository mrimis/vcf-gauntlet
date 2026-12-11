"""Check a cohort in input order and publish its complete set of reports together."""

import os
import shutil
import sys
from collections import Counter
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TextIO
from uuid import uuid4

from .check_report import check_file, load_report_data, render_report, write_json
from .checker_reference import IndexedFasta, open_reference
from .many_report import (
    ManyReport,
    checked_row,
    multiqc_table,
    render_many,
    render_tsv,
    summarize,
    unread_row,
)

_EXISTS = "The output folder exists already. Choose a new folder."


def input_files(files: list[str], list_file: str | None) -> list[str]:
    given = list(files)
    if list_file is not None:
        try:
            raw = (
                sys.stdin.buffer.read()
                if list_file == "-"
                else Path(list_file).read_bytes()
            )
        except (OSError, ValueError) as error:
            raise ValueError("The list could not be read.") from error
        for line in raw.decode("utf-8-sig", errors="replace").splitlines():
            if path := line.strip():
                given.append(path)
    if not given:
        raise ValueError(
            "Give at least one VCF file, as FILE or in a list with --list."
        )

    unique: dict[str, str] = {}
    for path in given:
        unique.setdefault(os.path.abspath(path), path)
    return list(unique.values())


def row_names(files: list[str]) -> list[str]:
    """Disambiguate colliding basenames only as far up each path as needed."""
    if not files:
        return []
    parts = [Path(os.path.abspath(path)).parts[1:] for path in files]
    while all(len(p) > 1 and p[0] == parts[0][0] for p in parts):
        parts = [p[1:] for p in parts]
    depths = [1] * len(files)
    while True:
        names = ["_".join(p[-depth:]) for p, depth in zip(parts, depths, strict=True)]
        counts = Counter(name.casefold() for name in names)
        changed = False
        for i, name in enumerate(names):
            if counts[name.casefold()] > 1 and depths[i] < len(parts[i]):
                depths[i] += 1
                changed = True
        if not changed:
            break

    used: set[str] = set()
    for i, base in enumerate(names):
        name = base
        number = 2
        while name.casefold() in used:
            name = f"{number}_{base}"
            number += 1
        used.add(name.casefold())
        names[i] = name
    return names


@contextmanager
def _new_folder(out: Path) -> Iterator[Path]:
    # mkdir applies the user's umask and any default ACL of the final parent.
    stage = out.parent / (".vcf-gauntlet-" + uuid4().hex)
    try:
        stage.mkdir()
    except OSError as error:
        raise ValueError("The output folder cannot be made.") from error
    owned = stage.stat()
    try:
        yield stage
    except BaseException:
        # A failed stdout write or stop may come just after publication. Only
        # remove the folder we staged, even if someone has replaced its name.
        try:
            published = out.lstat()
        except FileNotFoundError:
            pass
        else:
            if os.path.samestat(owned, published):
                shutil.rmtree(out)
        raise
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def _publish(stage: Path, out: Path) -> None:
    if os.path.lexists(out):
        raise ValueError(_EXISTS)
    try:
        stage.rename(out)
    except OSError as error:
        if os.path.lexists(out):
            raise ValueError(_EXISTS) from error
        raise


def _check_files(
    files: list[str],
    reference: Path | None,
    fasta: IndexedFasta | None,
    reports: Path | None,
    progress: TextIO | None,
) -> ManyReport:
    data = load_report_data()
    rows = []
    for i, (name, file) in enumerate(zip(row_names(files), files, strict=True), 1):
        if progress is not None:
            print(f"File {i} of {len(files)}: {name}", file=progress)
        try:
            checked = check_file(Path(file), fasta, data=data)
        except (OSError, ValueError, EOFError) as error:
            reason = " ".join(str(error).splitlines()).rstrip(".") + "."
            rows.append(unread_row(name, file, reason))
            continue
        if reports is not None:
            (reports / f"{name}.txt").write_text(
                render_report(checked), encoding="utf-8", newline="\n"
            )
        rows.append(checked_row(name, file, checked))
    return summarize(rows, reference)


def check_many(
    files: list[str],
    list_file: str | None,
    reference: Path | None,
    out: Path,
    *,
    write_report: Callable[[str], None] | None = None,
) -> ManyReport:
    files = input_files(files, list_file)
    if os.path.lexists(out):
        raise ValueError(_EXISTS)
    if not out.parent.is_dir():
        raise ValueError("The folder that would hold the output folder does not exist.")
    with open_reference(reference) as fasta, _new_folder(out) as stage:
        reports = stage / "reports"
        reports.mkdir()
        table = _check_files(files, reference, fasta, reports, sys.stderr)
        (stage / "summary.tsv").write_text(
            render_tsv(table), encoding="utf-8", newline="\n"
        )
        write_json(table, stage / "summary.json", [])
        write_json(multiqc_table(table["results"]), stage / "vcf-gauntlet_mqc.json", [])
        _publish(stage, out)
        if write_report is not None:
            write_report(render_many(table, out))
    return table


def example_many_report() -> str:
    """Render the guide's example with the same checks, without writing reports."""
    from .cli import build_corpus

    def example(corpus: Path) -> str:
        files = [
            str(corpus / filename)
            for filename in (
                "base.vcf",
                "defects/VG001-contig-names-unprefixed.vcf",
                "defects/VG004-positions-unsorted.vcf",
                "defects/VG015-positions-zero-based.vcf",
            )
        ]
        reference = corpus / "reference.fa"
        with open_reference(reference) as fasta:
            table = _check_files(files, reference, fasta, None, None)
        return render_many(table, Path("gauntlet"))

    module = Path(__file__).resolve()
    if not module.with_name("_results").is_dir():
        return example(module.parents[2] / "corpus")
    with TemporaryDirectory() as temp:
        corpus = Path(temp)
        build_corpus(corpus)
        return example(corpus)
