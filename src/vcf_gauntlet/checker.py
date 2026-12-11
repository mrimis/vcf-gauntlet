"""Look for catalogued defects in a single pass over a VCF or gzip stream."""

import gzip
import re
import sqlite3
import zlib
from collections.abc import Generator, Iterator
from contextlib import ExitStack, closing, contextmanager
from io import BufferedReader
from pathlib import Path
from tempfile import TemporaryDirectory

from .checker_reference import IndexedFasta, ReferenceChecks, open_reference
from .checker_sites import SiteRecord, Sites
from .checker_types import Finding, Scan, plain, twin
from .checker_values import (
    check_genotypes,
    info_number,
    value_count_evidence,
    wrong_value_count,
)
from .compare import declaration_attributes

_INTEGER = re.compile(rb"[+-]?[0-9]+")
_UPPER_BASES = frozenset("ACGTN")


def _number(value: bytes | None) -> int | None:
    if value is None or not _INTEGER.fullmatch(value):
        return None
    try:
        return int(value)
    except ValueError:
        # Python can impose a digit limit on integer input.
        return None


def _keep_occurrence(counts: dict[str, int], key: str) -> None:
    # Counts of the first five names supply all the evidence lines.
    if key in counts or len(counts) < 5:
        counts[key] = counts.get(key, 0) + 1


def _allele_ends(
    ref: str, alts: list[str], evidence: str, findings: dict[str, Finding]
) -> None:
    alleles = [ref.upper(), *(alt.upper() for alt in alts)]
    if all(allele == alleles[0] for allele in alleles[1:]):
        return
    shortest = min(map(len, alleles))
    removed = 0
    while all(
        allele[-1 - removed] == alleles[0][-1 - removed] for allele in alleles[1:]
    ):
        if removed + 1 == shortest:
            findings["VG007"].add(evidence)
            break
        removed += 1
    if removed:
        findings["VG018"].add(evidence)


def _check_alleles(
    chrom: str, pos: int, ref: str, alt: str, number: int, findings: dict[str, Finding]
) -> bool:
    """Check case and end bases, and return whether every ALT is plain."""
    if ref in _UPPER_BASES and alt in _UPPER_BASES:
        # Two upper-case single bases cannot have any of the three allele defects.
        return True
    alts = alt.split(",")
    plain_alts = [value for value in alts if plain(value)]
    plain_ref = plain(ref)
    evidence = f"Line {number}: {chrom}:{pos} {ref}>{alt}."
    if plain_ref and pos > 1 and plain_alts:
        _allele_ends(ref, plain_alts, evidence, findings)
    if (plain_ref and not ref.isupper()) or any(
        not value.isupper() for value in plain_alts
    ):
        findings["VG019"].add(evidence)
    return len(plain_alts) == len(alts)


class _Checker:
    def __init__(
        self, scan: Scan, reference: ReferenceChecks, db: sqlite3.Connection
    ) -> None:
        self.scan = scan
        self.reference = reference
        self.db = db
        self.db.execute("CREATE TABLE seen (chrom TEXT PRIMARY KEY) WITHOUT ROWID")
        self.sites = Sites(db, scan.findings)
        self.header = False
        self.early_rows = False
        self.has_contigs = False
        self.contigs: set[str] = set()
        self.info: dict[str, bytes | None] = {}
        self.sample_names: list[str] = []
        self.has_genotypes = False
        self.compared_info = False
        self.twin_counts: dict[str, int] = {}
        self.unknown_keys: dict[str, int] = {}
        self.last_chrom: str | None = None
        self.last_pos = 0
        self.lines = 0
        self.crlf = 0
        self.last_lf = False

    def line(self, raw: bytes) -> None:
        self.lines += 1
        self.last_lf = raw.endswith(b"\n")
        self.crlf += raw.endswith(b"\r\n")
        data = raw.removesuffix(b"\n").removesuffix(b"\r")
        if not self.header:
            if data == b"#CHROM" or data.startswith(b"#CHROM\t"):
                self.sample_names = [
                    field.decode(errors="replace") for field in data.split(b"\t")[9:]
                ]
                self.scan.samples = len(self.sample_names)
                self.header = True
                if self.early_rows:
                    for number, early in self.db.execute(
                        "SELECT line, data FROM early ORDER BY line"
                    ):
                        self._record_line(early, number, after_header=False)
                    self.db.execute("DROP TABLE early")
            elif data.startswith((b"##contig=<", b"##INFO=<")):
                attrs = declaration_attributes(data)
                key = attrs.get(b"ID", b"").decode(errors="replace")
                if data.startswith(b"##contig=<"):
                    self.has_contigs = True
                    self.reference.contig(key, _number(attrs.get(b"length")))
                    if key:
                        self.contigs.add(key)
                elif key:
                    self.info.setdefault(key, info_number(attrs))
            elif data and not data.startswith(b"#") and data.count(b"\t") >= 7:
                # Keep early candidate records until their declarations are known.
                if not self.early_rows:
                    self.db.execute(
                        "CREATE TABLE early (line INTEGER PRIMARY KEY, data BLOB)"
                    )
                    self.early_rows = True
                self.db.execute("INSERT INTO early VALUES (?, ?)", (self.lines, data))
            return
        if data:
            self._record_line(data, self.lines, after_header=True)

    def _record_line(self, data: bytes, number: int, *, after_header: bool) -> None:
        fields = data.split(b"\t", 9)
        pos = (
            _number(fields[1])
            if len(fields) >= 8 and not data.startswith(b"#")
            else None
        )
        if pos is None or pos < 0:
            self.scan.unreadable_lines += int(after_header)
            return
        self.record(fields, pos, number)

    def record(self, fields: list[bytes], pos: int, number: int) -> None:
        self.scan.records += 1
        findings = self.scan.findings
        chrom, ref, alt = (fields[i].decode(errors="replace") for i in (0, 3, 4))
        if chrom != self.last_chrom:
            cursor = self.db.execute("INSERT OR IGNORE INTO seen VALUES (?)", (chrom,))
            if cursor.rowcount:
                self.reference.first_contig(chrom)
            else:
                findings["VG012"].add(
                    f"Line {number}: {chrom} appears again after records of {self.last_chrom}."
                )
        elif pos < self.last_pos:
            findings["VG004"].add(
                f"Line {number}: {chrom}:{pos} follows {chrom}:{self.last_pos}."
            )
        self.last_chrom, self.last_pos = chrom, pos
        if self.contigs and chrom not in self.contigs and twin(chrom) in self.contigs:
            findings["VG009"].count += 1
            _keep_occurrence(self.twin_counts, chrom)

        alt_count = 0 if alt == "." else 1 + alt.count(",")
        if fields[7] != b".":
            self._check_info(fields[7], alt_count, chrom, pos, number)
        fmt = fields[8] if len(fields) > 8 else b""
        samples = fields[9] if len(fields) > 9 else b""
        if len(fields) > 9 and (fmt == b"GT" or fmt.startswith(b"GT:")):
            self.has_genotypes = True
            check_genotypes(
                samples, fmt, self.sample_names, alt_count, chrom, pos, number, findings
            )

        self.reference.record(chrom, pos, ref, alt, number)
        candidate = None
        if _check_alleles(chrom, pos, ref, alt, number, findings):
            candidate = SiteRecord(ref, alt, number, fmt, samples)
        self.sites.visit(chrom, pos, candidate)

    def _check_info(
        self, info: bytes, alt_count: int, chrom: str, pos: int, line: int
    ) -> None:
        unknown: set[bytes] = set()
        mismatch = False
        for field in info.split(b";"):
            key, sep, value = field.partition(b"=")
            name = key.decode(errors="replace")
            if name and name not in self.info:
                # Count an undeclared key only once per record.
                if key not in unknown:
                    unknown.add(key)
                    _keep_occurrence(self.unknown_keys, name)
                continue
            number = self.info.get(name)
            if (
                mismatch
                or number is None
                or not sep
                or value == b"."
                or (not alt_count and number in (b"A", b"R"))
            ):
                continue
            self.compared_info = True
            n = 1 + value.count(b",")
            if wrong_value_count(n, number, alt_count):
                mismatch = True
                self.scan.findings["VG023"].add(
                    value_count_evidence(chrom, pos, line, name, n, number, alt_count)
                )
        self.scan.findings["VG011"].count += bool(unknown)

    def finish(self) -> None:
        if not self.header:
            raise ValueError("The VCF has no #CHROM line.")
        self.sites.finish()
        self.reference.finish()
        findings = self.scan.findings
        if not self.has_genotypes:
            findings["VG021"].reason = findings["VG022"].reason = (
                "no record has a GT field"
            )
        if not self.compared_info:
            findings[
                "VG023"
            ].reason = (
                "no INFO field with a declared number of values could be compared"
            )
        if self.scan.records and not self.has_contigs:
            findings["VG002"].add("The header has no ##contig line.")
        if self.crlf:
            findings["VG008"].add(
                f"{self.crlf} of {self.lines} lines end with CR LF.", self.crlf
            )
        for name, count in self.twin_counts.items():
            subject = "1 record names" if count == 1 else f"{count} records name"
            findings["VG009"].evidence.append(
                f"{subject} {name}. The header lists {twin(name)}."
            )
        for key, count in self.unknown_keys.items():
            unit = "record" if count == 1 else "records"
            findings["VG011"].evidence.append(
                f"INFO key {key} is used in {count} {unit} and is not declared."
            )
        if not self.last_lf:
            findings["VG020"].add("The last line does not end with a line feed.")


@contextmanager
def vcf_stream(
    path: Path, *, decompressed: bool = False
) -> Iterator[BufferedReader | gzip.GzipFile]:
    """Open the input by its magic bytes, independent of its filename."""
    with path.open("rb") as raw:
        if not decompressed and raw.peek(2)[:2] == b"\x1f\x8b":
            with gzip.GzipFile(fileobj=raw, mode="rb") as unpacked:
                yield unpacked
        else:
            yield raw


def vcf_lines(
    path: Path, *, decompressed: bool = False
) -> Generator[bytes, None, None]:
    try:
        with vcf_stream(path, decompressed=decompressed) as stream:
            # readline with a limit can span gzip members, while peek may stop at one.
            prefix = stream.readline(4)
            if prefix in (b"BCF\x01", b"BCF\x02", b"BCF\x04"):
                raise ValueError("This input is BCF and the checker reads VCF files.")
            if prefix:
                yield prefix if prefix.endswith(b"\n") else prefix + stream.readline()
            yield from stream
    except (gzip.BadGzipFile, EOFError, zlib.error) as error:
        raise ValueError("The gzip input could not be read.") from error
    except OSError as error:
        raise ValueError("The VCF file could not be read.") from error


def scan(
    path: Path,
    reference: Path | IndexedFasta | None = None,
    *,
    scratch: Path | None = None,
    decompressed: bool = False,
) -> Scan:
    """Scan one file and return findings after the full input is readable."""
    result = Scan()
    try:
        with ExitStack() as stack:
            lines = stack.enter_context(
                closing(vcf_lines(path, decompressed=decompressed))
            )
            fasta = stack.enter_context(open_reference(reference))
            checks = stack.enter_context(
                ReferenceChecks(fasta, result.findings, scratch=scratch)
            )
            database: str | Path = ""
            if scratch is not None:
                directory = stack.enter_context(TemporaryDirectory(dir=scratch))
                database = Path(directory) / "check.sqlite"
            db = stack.enter_context(closing(sqlite3.connect(database)))
            # Temporary SQLite tables can spill to disk for contig runs and large sites.
            db.execute("PRAGMA temp_store = FILE")
            checker = _Checker(result, checks, db)
            for line in lines:
                checker.line(line)
            checker.finish()
    except sqlite3.Error as error:
        raise ValueError(
            "The temporary storage for this check could not be used."
        ) from error
    return result
