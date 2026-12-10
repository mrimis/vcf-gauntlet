"""A stand-in for a reader that accepts or rejects a corpus VCF."""

import re
import sys
from pathlib import Path


def rejection(data: bytes) -> str | None:
    if b"\r" in data:
        return "Carriage return in the file"
    if not data.endswith(b"\n"):
        return "Missing final line feed"

    lines = data.split(b"\n")
    declared = set()
    for line in lines:
        if line.startswith(b"##contig=<"):
            fields = line.removeprefix(b"##contig=<").removesuffix(b">")
            # Quoted metadata values may contain commas.
            for field in re.findall(rb'(?:[^,"]|"(?:[^"\\]|\\.)*")+', fields):
                if field.startswith(b"ID="):
                    declared.add(field[3:])
    records = [
        line.split(b"\t", 2) for line in lines if line and not line.startswith(b"#")
    ]
    if any(row[0] not in declared for row in records):
        return "Record CHROM has no contig declaration"

    seen = set()
    previous_chrom = None
    for row in records:
        chrom = row[0]
        if chrom != previous_chrom:
            if chrom in seen:
                return "Contig records form more than one block"
            seen.add(chrom)
            previous_chrom = chrom

    for left, right in zip(records, records[1:]):
        if left[0] == right[0] and int(right[1]) < int(left[1]):
            return "POS decreases within a contig"
    return None


if __name__ == "__main__":
    reason = rejection(Path(sys.argv[1]).read_bytes())
    if reason is not None:
        sys.exit(reason)
