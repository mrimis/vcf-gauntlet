"""Group just the current run of records with equal CHROM and POS."""

import re
import sqlite3
from dataclasses import dataclass

from .checker_types import Finding

_PARTIAL_GT = re.compile(rb"(?:^|[/|])(?:[0-9]+[/|]\.|\.[/|][0-9]+)(?:$|[/|])")


def _partly_missing(fmt: bytes, samples: bytes) -> bool:
    keys = fmt.split(b":")
    if b"GT" not in keys:
        return False
    index = keys.index(b"GT")
    for sample in samples.split(b"\t"):
        values = sample.split(b":", index + 1)
        if index < len(values) and _PARTIAL_GT.search(values[index]):
            return True
    return False


@dataclass
class SiteRecord:
    ref: str
    alt: str
    line: int
    fmt: bytes
    samples: bytes


class Sites:
    def __init__(self, db: sqlite3.Connection, findings: dict[str, Finding]) -> None:
        self.db = db
        self.findings = findings
        self.location: tuple[str, int] | None = None
        self.first: SiteRecord | None = None
        self.stored = False
        # A site may contain arbitrarily many distinct REF/ALT combinations.
        self.db.execute(
            "CREATE TABLE alleles (ref TEXT, alt TEXT, first_ref TEXT, first_alt TEXT, "
            "line INTEGER, copies INTEGER, partial INTEGER, PRIMARY KEY (ref, alt)) WITHOUT ROWID"
        )

        # These indexes also keep SQLite from creating an external sort file.
        self.db.execute("CREATE INDEX allele_line ON alleles(line)")
        self.db.execute("CREATE INDEX allele_ref_line ON alleles(ref, line)")

    def visit(self, chrom: str, pos: int, eligible: SiteRecord | None) -> None:
        if self.location != (chrom, pos):
            self.finish()
            self.location = chrom, pos
            # Leave the sample columns opaque unless another record follows at this site.
            self.first = eligible
            return
        if self.first is not None:
            self._store(self.first)
            self.first = None
        if eligible is not None:
            self._store(eligible)

    def _store(self, row: SiteRecord) -> None:
        self.stored = True
        self.db.execute(
            "INSERT INTO alleles VALUES (?, ?, ?, ?, ?, 1, ?) "
            "ON CONFLICT(ref, alt) DO UPDATE SET "
            "copies = copies + 1, partial = max(partial, excluded.partial)",
            (
                row.ref.upper(),
                row.alt.upper(),
                row.ref,
                row.alt,
                row.line,
                _partly_missing(row.fmt, row.samples),
            ),
        )

    def finish(self) -> None:
        if not self.stored or self.location is None:
            return
        chrom, pos = self.location
        for ref, alt, line, copies in self.db.execute(
            "SELECT first_ref, first_alt, line, copies FROM alleles WHERE copies > 1 ORDER BY line"
        ):
            self.findings["VG013"].add(
                f"{chrom}:{pos} {ref}>{alt} occurs {copies} times, first at line {line}.",
                copies - 1,
            )
        for ref_key, line in self.db.execute(
            "SELECT a.ref, a.line FROM alleles a WHERE a.line = "
            "(SELECT min(b.line) FROM alleles b WHERE b.ref = a.ref) ORDER BY a.line"
        ):
            n_alt, copies, partial = self.db.execute(
                "SELECT count(*), sum(copies), max(partial) FROM alleles WHERE ref = ?",
                (ref_key,),
            ).fetchone()
            if n_alt < 2:
                continue
            finding = self.findings["VG017" if partial else "VG016"]
            if len(finding.evidence) == 5:
                finding.count += 1
                continue
            first, second = self.db.execute(
                "SELECT first_ref, first_alt FROM alleles WHERE ref = ? ORDER BY line LIMIT 2",
                (ref_key,),
            )
            alternatives = (
                f"{first[1]} and {second[1]}"
                if n_alt == 2
                else f"{first[1]}, {second[1]} and {n_alt - 2} more"
            )
            finding.add(
                f"{chrom}:{pos} REF {first[0]} has {copies} records with ALT {alternatives}, from line {line}."
            )
        self.db.execute("DELETE FROM alleles")
        self.stored = False
