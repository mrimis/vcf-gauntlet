"""Reference-dependent VCF checks using indexed, bounded FASTA reads."""

import io
import json
import os
from collections import Counter
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from types import TracebackType
from typing import BinaryIO

from .checker_types import Finding, plain, twin

_MISMATCHES = ("VG005", "VG006", "VG014")
_NEED_REFERENCE = ("VG001", "VG003", *_MISMATCHES, "VG010", "VG015")
_WINDOW = 64 * 1024
_COMPLEMENT = {"A": "T", "T": "A", "C": "G", "G": "C"}


@dataclass(frozen=True)
class _IndexEntry:
    order: int
    length: int
    offset: int
    line_bases: int
    line_bytes: int

    def address(self, base: int) -> int:
        line, column = divmod(base, self.line_bases)
        return self.offset + line * self.line_bytes + column


def index_rows(index: Path) -> Iterator[tuple[str, _IndexEntry]]:
    """Read the FAI in file order, including LF, CRLF and CR-only indexes."""
    with (
        index.open("rb") as index_bytes,
        io.TextIOWrapper(index_bytes, encoding="utf-8") as handle,
    ):
        for rank, line in enumerate(handle):
            name, n, offset, bases, width, *_ = line.rstrip("\r\n").split("\t")
            yield name, _IndexEntry(rank, int(n), int(offset), int(bases), int(width))


class IndexedFasta:
    def __init__(self, stream: BinaryIO, path: Path) -> None:
        self.name = path.name
        index = Path(str(path) + ".fai")
        self.stream = stream
        self.entries: dict[str, _IndexEntry] = {}
        try:
            size = os.fstat(stream.fileno()).st_size
            for name, entry in index_rows(index):
                if (
                    not name
                    or name in self.entries
                    or entry.length < 0
                    or not 0 <= entry.offset <= size
                    or entry.line_bases < 0
                    or entry.line_bytes < entry.line_bases
                    or (
                        entry.length
                        and (
                            not entry.line_bases
                            or entry.address(entry.length - 1) >= size
                        )
                    )
                ):
                    raise ValueError
                self.entries[name] = entry
            if not self.entries:
                raise ValueError
        except (ValueError, OSError) as exc:
            raise ValueError(
                "The reference needs a readable index, which samtools faidx writes."
            ) from exc
        self.cached: _IndexEntry | None = None
        self.start = 0
        self.sequence = ""

    def _read(self, entry: _IndexEntry, start: int, end: int) -> str:
        first = entry.address(start)
        try:
            self.stream.seek(first)
            raw = self.stream.read(entry.address(end - 1) + 1 - first)
            sequence = raw.translate(None, b"\r\n").decode("ascii").upper()
        except (OSError, UnicodeError) as exc:
            raise ValueError(
                "The reference FASTA could not be read using its index."
            ) from exc
        if len(sequence) != end - start:
            raise ValueError("The reference FASTA could not be read using its index.")
        return sequence

    def region(self, entry: _IndexEntry, start: int, end: int) -> str:
        """Read a zero-based, half-open interval within one indexed contig."""
        if (
            self.cached is entry
            and self.start <= start
            and end <= self.start + len(self.sequence)
        ):
            return self.sequence[start - self.start : end - self.start]
        if end - start > _WINDOW:
            return self._read(entry, start, end)
        self.start = start
        self.sequence = self._read(entry, start, min(start + _WINDOW, entry.length))
        self.cached = entry
        return self.sequence[: end - start]


@contextmanager
def open_reference(path: Path | IndexedFasta | None) -> Iterator[IndexedFasta | None]:
    """Reuse an open FASTA, or own the stream for this context."""
    if not isinstance(path, Path):
        yield path
        return
    with ExitStack() as stack:
        try:
            stream = stack.enter_context(path.open("rb"))
            if stream.read(2) == b"\x1f\x8b":
                raise ValueError("The reference must be a plain FASTA file.")
        except OSError as exc:
            raise ValueError("The reference FASTA could not be read.") from exc
        yield IndexedFasta(stream, path)


@dataclass
class _Order:
    previous: str | None = None
    comparable: bool = False
    inversion: str | None = None

    def visit(self, name: str, index: dict[str, _IndexEntry], source: str) -> None:
        if name not in index:
            return
        if self.previous is not None:
            self.comparable = True
            if (
                self.inversion is None
                and index[name].order < index[self.previous].order
            ):
                self.inversion = f"{source}: {self.previous} stands before {name}. The reference lists {name} first."
        self.previous = name


@dataclass
class _Comparison:
    compared: int = 0
    matched: int = 0
    matched_next: int = 0
    mismatches: Counter[str] = field(default_factory=Counter)

    def shifted(self) -> bool:
        return (
            self.compared - self.matched >= 3
            and 10 * self.matched_next >= 9 * self.compared
        )


class ReferenceChecks:
    def __init__(
        self,
        fasta: IndexedFasta | None,
        findings: dict[str, Finding],
        *,
        scratch: Path | None = None,
    ) -> None:
        self.scratch = scratch
        self.findings = findings
        self.resources = ExitStack()
        self.fasta = fasta
        self.candidates: BinaryIO | None = None
        self.comparisons: dict[str, _Comparison] = {}
        self.header_order = _Order()
        self.record_order = _Order()
        self.has_header = False
        self.has_length = False
        self.header_twins: set[str] = set()
        self.record_names = Finding()

    def __enter__(self) -> "ReferenceChecks":
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.resources.close()

    def contig(self, name: str, length: int | None) -> None:
        self.has_header = True
        if self.fasta is None or not name:
            return
        index = self.fasta.entries
        self.header_order.visit(name, index, "##contig lines")
        entry = index.get(name)
        if entry is None:
            other = twin(name)
            if other in index and name not in self.header_twins:
                self.header_twins.add(name)
                self.findings["VG001"].add(
                    f"The file names {name}. The reference names {other}."
                )
        elif length is not None:
            self.has_length = True
            if length != entry.length:
                self.findings["VG010"].add(
                    f"{name}: the header says {length}, the reference has {entry.length}."
                )

    def first_contig(self, name: str) -> None:
        if self.fasta is None:
            return
        index = self.fasta.entries
        self.record_order.visit(name, index, "First records")
        if not self.has_header and name not in index:
            other = twin(name)
            if other in index:
                self.record_names.add(
                    f"The file names {name}. The reference names {other}."
                )

    def record(self, chrom: str, pos: int, ref: str, alt: str, line: int) -> None:
        if self.fasta is None:
            return
        entry = self.fasta.entries.get(chrom)
        start = pos - 1
        end = start + len(ref)
        if entry is None or start < 0 or end > entry.length or not plain(ref):
            return
        bases = self.fasta.region(entry, start, min(end + 1, entry.length))
        ref_upper = ref.upper()
        actual = bases[: len(ref)]
        stats = self.comparisons.get(chrom)
        if stats is None:
            stats = self.comparisons[chrom] = _Comparison()
        stats.compared += 1
        stats.matched_next += bases[1:] == ref_upper
        if actual == ref_upper:
            stats.matched += 1
            return

        defect = "VG006"
        if len(ref) == len(alt) == 1 and plain(alt):
            if alt.upper() == actual:
                defect = "VG005"
            elif _COMPLEMENT.get(ref_upper) == actual:
                defect = "VG014"
        stats.mismatches[defect] += 1
        if stats.mismatches[defect] <= 5:
            # A later block can turn this contig into VG015. Spool candidate fields
            # in file order until all contigs are classified, keeping RAM bounded.
            if self.candidates is None:
                directory = Path(
                    self.resources.enter_context(TemporaryDirectory(dir=self.scratch))
                )
                self.candidates = self.resources.enter_context(
                    (directory / "candidates.jsonl").open("w+b")
                )
            self.candidates.write(
                json.dumps((defect, line, chrom, pos, ref, alt, actual)).encode("ascii")
                + b"\n"
            )

    def finish(self) -> None:
        if self.fasta is None:
            for defect in _NEED_REFERENCE:
                self.findings[defect].reason = "needs a reference"
            return
        if not self.has_header:
            self.findings["VG001"] = self.record_names
        finding = self.findings["VG003"]
        for order in (self.header_order, self.record_order):
            if order.inversion is not None:
                finding.add(order.inversion)
        if not self.header_order.comparable and not self.record_order.comparable:
            finding.reason = (
                "the file and the reference share fewer than two contig names"
            )
        if not self.has_length:
            self.findings[
                "VG010"
            ].reason = "no ##contig line with a length names a contig of the reference"
        if not self.comparisons:
            for defect in (*_MISMATCHES, "VG015"):
                finding = self.findings[defect]
                finding.reason = "no record could be compared with the reference"
            return
        for name, stats in self.comparisons.items():
            n = stats.compared
            if stats.shifted():
                self.findings["VG015"].add(
                    f"{name}: {n - stats.matched} of {n} records differ from the reference at POS, "
                    f"and {stats.matched_next} of {n} match at POS plus one."
                )
            else:
                for defect, count in stats.mismatches.items():
                    self.findings[defect].count += count
        if self.candidates is not None:
            self.candidates.seek(0)
            for row in self.candidates:
                defect, line, chrom, pos, ref, alt, actual = json.loads(row)
                evidence = self.findings[defect].evidence
                if len(evidence) < 5 and not self.comparisons[chrom].shifted():
                    evidence.append(
                        f"Line {line}: {chrom}:{pos} REF {ref}, ALT {alt}, reference {actual}."
                    )
