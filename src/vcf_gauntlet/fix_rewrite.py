"""Plan and verify a single rewrite of an already checked, plain VCF."""

import hashlib
import re
import sqlite3
from collections import Counter
from collections.abc import Callable, Generator, Iterator
from contextlib import ExitStack, closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import BinaryIO

from .catalogue import FIXABLE_IDS
from .check_report import Report
from .checker import _number
from .checker_reference import index_rows
from .checker_types import twin
from .compare import _ATTRIBUTE, declaration_id_length
from .fix_report import (
    BREAKEND_REASON,
    MISMATCH_REASON,
    NO_COMPARISON_REASON,
    NO_REFERENCE_REASON,
    TWIN_REASON,
)

_COMMON_REF_CHECKS = {"VG005", "VG006", "VG014", "VG015"}
_PLAIN = re.compile(rb"[ACGTNacgtn]+")
_VERIFY_ERROR = "The fixer could not verify its output. It wrote nothing."


def _columns(line: bytes) -> bool:
    return line == b"#CHROM" or line.startswith(b"#CHROM\t")


def _content(line: bytes) -> bytes:
    return line.removesuffix(b"\n").removesuffix(b"\r")


def _is_record(line: bytes) -> bool:
    if line.startswith(b"#") or line.count(b"\t") < 7:
        return False
    pos = _number(line.split(b"\t", 2)[1])
    return pos is not None and pos >= 0


def _twin(name: bytes) -> bytes:
    return twin(name.decode(errors="surrogateescape")).encode(errors="surrogateescape")


def _position(value: bytes) -> bytes:
    # Numeric order for nonnegative POS, including values wider than SQLite INTEGER.
    return value.lstrip(b"+-").lstrip(b"0") or b"0"


def _set_attributes(line: bytes, replacements: dict[bytes, bytes]) -> bytes:
    """Edit only the effective value, preserving surrounding quotes and other bytes."""
    if not replacements:
        return line
    start = line.index(b"<") + 1
    body = line[start : line.rfind(b">")]
    spans = {m.group(1): m.span(2) for m in _ATTRIBUTE.finditer(body)}
    edits = []
    for key, new in replacements.items():
        a, b = spans[key]
        if body[a:b].startswith(b'"'):
            a += 1
            b -= 1
            if key == b"ID":
                # Add or remove the prefix on the quoted spelling itself, so
                # escape sequences elsewhere in the name remain byte-identical.
                new = _twin(body[a:b])
        edits.append((start + a, start + b, new))
    for a, b, new in sorted(edits, reverse=True):
        line = line[:a] + new + line[b:]
    return line


@dataclass
class _Digest:
    count: int = 0
    total: int = 0

    def add(self, line: bytes) -> None:
        self.count += 1
        self.total = (
            self.total + int.from_bytes(hashlib.sha256(line).digest(), "big")
        ) % (1 << 256)


def _verify(
    path: Path, expected: _Digest, dropped: _Digest, starting_count: int
) -> None:
    observed = _Digest(dropped.count, dropped.total)
    with path.open("rb") as stream:
        for line in stream:
            if _columns(_content(line)):
                break
        for line in stream:
            if _is_record(line):
                observed.add(line)
    if expected != observed or expected.count != starting_count:
        raise ValueError(_VERIFY_ERROR)


class _Copies:
    """Keep one ordinary record in RAM; spill repeated-site comparisons to disk."""

    def __init__(self, db: sqlite3.Connection) -> None:
        self.db = db
        self.site: tuple[bytes, bytes] | None = None
        self.first: bytes | None = None
        self.on_disk = False
        self.db.execute("CREATE TABLE seen_lines(line BLOB PRIMARY KEY) WITHOUT ROWID")

    def duplicate(self, line: bytes) -> bool:
        chrom, pos, _, _, alt, _ = line.split(b"\t", 5)
        site = chrom, _position(pos)
        if site != self.site:
            if self.on_disk:
                self.db.execute("DELETE FROM seen_lines")
            self.site, self.first, self.on_disk = site, None, False
        if not all(_PLAIN.fullmatch(a) for a in alt.split(b",")):
            return False
        if not self.on_disk:
            if self.first is None:
                self.first = line
                return False
            self.db.execute("INSERT INTO seen_lines VALUES (?)", (self.first,))
            self.first = None
            self.on_disk = True
        return (
            self.db.execute(
                "INSERT OR IGNORE INTO seen_lines VALUES (?)", (line,)
            ).rowcount
            == 0
        )


class _Sort:
    """Store the stable sort in an on-disk B-tree, already indexed in output order."""

    def __init__(self, db: sqlite3.Connection, ref_ranks: dict[bytes, int]) -> None:
        self.db = db
        self.ref_ranks = ref_ranks
        self.next_rank = len(ref_ranks)
        self.last_chrom: bytes | None = None
        self.last_rank = 0
        self.sequence = 0
        self.db.execute(
            "CREATE TABLE ranks(chrom BLOB PRIMARY KEY, rank INTEGER) WITHOUT ROWID"
        )
        self.db.execute(
            "CREATE TABLE records(rank INTEGER, digits INTEGER, pos BLOB, seq INTEGER, line BLOB, "
            "PRIMARY KEY(rank, digits, pos, seq)) WITHOUT ROWID"
        )
        self.db.execute("CREATE TABLE blanks(seq INTEGER PRIMARY KEY, line BLOB)")

    def add(self, line: bytes) -> None:
        chrom, token, _ = line.split(b"\t", 2)
        if chrom != self.last_chrom:
            rank = self.ref_ranks.get(chrom)
            if rank is None:
                item = self.db.execute(
                    "SELECT rank FROM ranks WHERE chrom = ?", (chrom,)
                ).fetchone()
                if item is None:
                    rank = self.next_rank
                    self.db.execute("INSERT INTO ranks VALUES (?, ?)", (chrom, rank))
                    self.next_rank += 1
                else:
                    rank = int(item[0])
            self.last_chrom, self.last_rank = chrom, rank
        pos = _position(token)
        self.sequence += 1
        self.db.execute(
            "INSERT INTO records VALUES (?, ?, ?, ?, ?)",
            (self.last_rank, len(pos), pos, self.sequence, line),
        )

    def blank(self, line: bytes) -> None:
        self.db.execute("INSERT INTO blanks(line) VALUES (?)", (line,))

    def records(self) -> Iterator[bytes]:
        for row in self.db.execute(
            "SELECT line FROM records ORDER BY rank, digits, pos, seq"
        ):
            yield row[0]

    def blanks(self) -> Iterator[bytes]:
        for row in self.db.execute("SELECT line FROM blanks ORDER BY seq"):
            yield row[0]


def _line_error(count: int, before: bool) -> ValueError:
    noun = "1 line" if count == 1 else f"{count} lines"
    if before:
        verb = "does" if count == 1 else "do"
        place = f"before the #CHROM line that {verb} not start with #"
    else:
        place = "after the #CHROM line that " + (
            "is not a record" if count == 1 else "are not records"
        )
    return ValueError(
        f"The file has {noun} {place}. The fixer does not rewrite such a file."
    )


class RewritePlan:
    def __init__(
        self,
        source: Path,
        report: Report,
        reference: Path | None,
        db: sqlite3.Connection,
        release_tables: Callable[[], None],
    ) -> None:
        self.release_tables = release_tables
        self.source = source
        self.db = db
        self.starting_count = report["records"]
        self.counts = {
            d["id"]: d["count"] for d in report["defects"] if d["status"] == "found"
        }
        self.allowed: set[str] = set(self.counts).intersection(FIXABLE_IDS)
        self.held: dict[str, str] = {}
        self.lengths: dict[bytes, int] = {}
        self.ranks: dict[bytes, int] = {}
        self.renamed: dict[bytes, bytes] = {}
        self.header_names: set[bytes] = set()
        self.ref_sort = False
        if not self.allowed:
            return

        if reference is None:
            self._hold("VG002", NO_REFERENCE_REASON)
        statuses = {
            d["status"] for d in report["defects"] if d["id"] in _COMMON_REF_CHECKS
        }
        if "found" in statuses or "not_checked" in statuses:
            why = MISMATCH_REASON if "found" in statuses else NO_COMPARISON_REASON
            self._hold("VG002", why)
            self._hold("VG010", why)
        if not self.allowed:
            return
        if reference is not None and self.allowed.intersection(
            {"VG001", "VG002", "VG003", "VG010"}
        ):
            # The checker has validated the index. Only the names, order and lengths are needed.
            for name, entry in index_rows(Path(str(reference) + ".fai")):
                key = name.encode("utf-8")
                self.lengths[key], self.ranks[key] = entry.length, entry.order
        before = self._inspect()
        if self.allowed and (before or report["unreadable_lines"]):
            # A split representation that merely shares REF/ALT can be a VG013
            # finding even when no complete lines are duplicates and no rewrite is due.
            if self.allowed == {"VG013"} and not self._has_copy():
                self.allowed.clear()
            elif report["unreadable_lines"]:
                raise _line_error(report["unreadable_lines"], False)
            else:
                raise _line_error(before, True)

    def _hold(self, defect: str, reason: str) -> None:
        if defect in self.allowed:
            self.allowed.remove(defect)
            self.held[defect] = reason

    def _inspect(self) -> int:
        before = 0
        breakend = False
        past_header = False
        seen_ref: set[bytes] = set()
        previous = -1
        names_needed = "VG001" in self.allowed
        need_headers = names_needed or "VG009" in self.allowed
        if "VG003" in self.allowed:
            self.db.execute("CREATE TABLE headers(seq INTEGER PRIMARY KEY, line BLOB)")
        examine_rows = bool(self.allowed.intersection({"VG001", "VG009", "VG003"}))
        with self.source.open("rb") as stream:
            for raw in stream:
                data = _content(raw)
                if not past_header:
                    if _columns(data):
                        past_header = True
                        if not examine_rows:
                            break
                    elif data.startswith(b"##contig=<"):
                        if "VG003" in self.allowed:
                            self.db.execute(
                                "INSERT INTO headers(line) VALUES (?)", (raw,)
                            )
                        if need_headers:
                            name, _ = declaration_id_length(data)
                            if name is not None:
                                # VG001 collisions need only names present in the reference.
                                if "VG009" in self.allowed or name in self.ranks:
                                    self.header_names.add(name)
                                if names_needed:
                                    self._consider_name(name)
                    elif data and not data.startswith(b"#"):
                        before += 1
                    else:
                        continue
                if examine_rows and _is_record(data):
                    chrom, _, _, _, alt, _ = data.split(b"\t", 5)
                    breakend |= b"[" in alt or b"]" in alt
                    if names_needed:
                        self._consider_name(chrom)
                    if chrom in self.ranks and chrom not in seen_ref:
                        seen_ref.add(chrom)
                        rank = self.ranks[chrom]
                        self.ref_sort |= previous > rank
                        previous = rank
        if breakend:
            self._hold("VG001", BREAKEND_REASON)
            self._hold("VG009", BREAKEND_REASON)
        if any(t in self.header_names or t in seen_ref for t in self.renamed.values()):
            self._hold("VG001", TWIN_REASON)
        if "VG001" not in self.allowed:
            self.renamed.clear()
        self.ref_sort = self.ref_sort and "VG003" in self.allowed
        if "VG009" in self.allowed:
            self.header_names = {self.renamed.get(n, n) for n in self.header_names}
            if "VG002" in self.allowed:
                self.header_names.update(self.lengths)
        return before

    def _consider_name(self, name: bytes) -> None:
        if name not in self.ranks:
            other = _twin(name)
            if other in self.ranks:
                self.renamed[name] = other

    def _has_copy(self) -> bool:
        copies = _Copies(self.db)
        try:
            with self.source.open("rb") as stream:
                return any(
                    copies.duplicate(line) for line in stream if _is_record(line)
                )
        finally:
            self.db.execute("DROP TABLE seen_lines")

    def _header(self, line: bytes, counts: Counter[str]) -> tuple[bytes | None, bytes]:
        name, length = declaration_id_length(line)
        changes: dict[bytes, bytes] = {}
        if name in self.renamed:
            name = self.renamed[name]
            changes[b"ID"] = name
        old_length = _number(length)
        if (
            "VG010" in self.allowed
            and name is not None
            and name in self.lengths
            and old_length is not None
            and old_length != self.lengths[name]
        ):
            changes[b"length"] = str(self.lengths[name]).encode()
            counts["VG010"] += 1
        return name, _set_attributes(line, changes)

    def _sorted_headers(self, counts: Counter[str]) -> Generator[bytes, None, None]:
        self.db.execute(
            "CREATE TABLE ordered_headers(rank INTEGER, seq INTEGER, line BLOB, "
            "PRIMARY KEY(rank, seq)) WITHOUT ROWID"
        )
        for seq, line in self.db.execute("SELECT seq, line FROM headers"):
            name, line = self._header(line, counts)
            rank = (
                self.ranks.get(name, len(self.ranks))
                if name is not None
                else len(self.ranks)
            )
            self.db.execute(
                "INSERT INTO ordered_headers VALUES (?, ?, ?)", (rank, seq, line)
            )
        for (line,) in self.db.execute(
            "SELECT line FROM ordered_headers ORDER BY rank, seq"
        ):
            yield line

    def _record(self, line: bytes, counts: Counter[str]) -> bytes:
        if (
            not self.renamed
            and "VG009" not in self.allowed
            and "VG019" not in self.allowed
        ):
            return line
        fields = line.split(b"\t", 5)
        chrom = self.renamed.get(fields[0], fields[0])
        if "VG009" in self.allowed and chrom not in self.header_names:
            other = _twin(chrom)
            if other in self.header_names:
                chrom = other
                counts["VG009"] += 1
        fields[0] = chrom
        if "VG019" in self.allowed:
            ref, alt = fields[3], fields[4]
            if _PLAIN.fullmatch(ref):
                fields[3] = ref.upper()
            fields[4] = b",".join(
                a.upper() if _PLAIN.fullmatch(a) else a for a in alt.split(b",")
            )
            if fields[3] != ref or fields[4] != alt:
                counts["VG019"] += 1
        return b"\t".join(fields)

    def rewrite(self, target: Path, *, discard_source: bool = False) -> dict[str, int]:
        """Write a checked candidate. The caller compares the actual source and target."""
        counts: Counter[str] = Counter()
        expected, dropped = _Digest(), _Digest()
        for defect in ("VG003", "VG004", "VG012", "VG020"):
            if defect in self.allowed:
                counts[defect] = 1
        if self.renamed:
            counts["VG001"] = len(self.renamed)
        if "VG008" in self.allowed:
            counts["VG008"] = self.counts["VG008"]
        headers = self._sorted_headers(counts) if "VG003" in self.allowed else None
        sort = (
            _Sort(self.db, self.ranks if self.ref_sort else {})
            if self.ref_sort or self.allowed.intersection({"VG004", "VG012"})
            else None
        )
        copies = _Copies(self.db) if "VG013" in self.allowed else None
        add_headers = "VG002" in self.allowed
        past_header = False

        def emit_record(output: BinaryIO, line: bytes) -> None:
            if copies is not None and copies.duplicate(line):
                dropped.add(line)
                counts["VG013"] += 1
            else:
                output.write(line)

        with target.open("xb") as out, ExitStack() as cursors:
            if headers is not None:
                cursors.callback(headers.close)
            with self.source.open("rb") as stream:
                for raw in stream:
                    line = raw
                    if not past_header:
                        data = _content(raw)
                        if add_headers and (
                            _columns(data)
                            or data.startswith(
                                (b"##INFO", b"##FILTER", b"##FORMAT", b"##ALT")
                            )
                        ):
                            for name, length in self.lengths.items():
                                out.write(
                                    b"##contig=<ID="
                                    + name
                                    + b",length="
                                    + str(length).encode()
                                    + b">\n"
                                )
                            counts["VG002"] = len(self.lengths)
                            add_headers = False
                        if data.startswith(b"##contig=<"):
                            if headers is not None:
                                line = next(headers)
                            elif self.renamed or "VG010" in self.allowed:
                                _, line = self._header(line, counts)
                        is_header = True
                        past_header = _columns(data)
                    else:
                        is_header = False
                    if "VG008" in self.allowed:
                        # An active LF conversion also uses the final line's content
                        # when VG020 supplies its missing LF. Without VG008 a bare
                        # final CR is preserved and becomes detectable in the next round.
                        if line.endswith(b"\r\n"):
                            line = line[:-2] + b"\n"
                        elif "VG020" in self.allowed and line.endswith(b"\r"):
                            line = line[:-1]
                            counts["VG008"] += 1
                    if not line.endswith(b"\n"):
                        line += b"\n"  # Necessarily a VG020 round.
                    if is_header:
                        out.write(line)
                    elif line in (b"\n", b"\r\n"):
                        if sort is None:
                            out.write(line)
                        else:
                            sort.blank(line)
                    else:
                        line = self._record(line, counts)
                        expected.add(line)
                        if sort is None:
                            emit_record(out, line)
                        else:
                            sort.add(line)
            if discard_source:
                self.source.unlink()
            if sort is not None:
                for line in sort.records():
                    emit_record(out, line)
                out.writelines(sort.blanks())
        self.release_tables()
        _verify(target, expected, dropped, self.starting_count)
        return dict(counts)


@contextmanager
def prepare_round(
    source: Path, report: Report, reference: Path | None, scratch: Path
) -> Iterator[RewritePlan]:
    try:
        with ExitStack() as tables:
            directory = tables.enter_context(
                TemporaryDirectory(prefix="round-", dir=scratch)
            )
            db = tables.enter_context(
                closing(sqlite3.connect(Path(directory) / "order.sqlite"))
            )
            # This database is used only by this round and is discarded even after an error.
            db.execute("PRAGMA journal_mode=OFF")
            db.execute("PRAGMA synchronous=OFF")
            yield RewritePlan(source, report, reference, db, tables.close)
    except sqlite3.Error as error:
        raise ValueError(
            "The working database for this fix could not be used."
        ) from error
