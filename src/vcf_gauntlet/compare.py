"""Compare the record fields and ordered contig declarations of VCF outputs."""

import re
from dataclasses import dataclass
from hashlib import sha256

_CONTIG = b"##contig=<"
_ATTRIBUTE = re.compile(rb'(?:^|,)([^,="]+)=("(?:[^"\\]|\\.)*"|[^,"]*)(?=,|$)')
_Contig = tuple[bytes | None, bytes | None]


def _contig(line: bytes) -> _Contig:
    # The final closing bracket ends the declaration even when the input has
    # CRLF, or a quoted attribute contains commas or ">" characters.
    body, _, _ = line[len(_CONTIG) :].rpartition(b">")
    attrs = {}
    for match in _ATTRIBUTE.finditer(body):
        key, value = match.groups()
        if key in (b"ID", b"length"):
            if value.startswith(b'"'):
                value = re.sub(rb'\\(["\\])', rb"\1", value[1:-1])
            attrs[key] = value
    return attrs.get(b"ID"), attrs.get(b"length")


@dataclass
class _Projection:
    records: list[bytes]
    contigs: list[_Contig]

    @classmethod
    def parse(cls, data: bytes) -> "_Projection":
        lines = data.split(b"\n")
        if not lines[-1]:
            lines.pop()  # Empty file, or sentinel after the last LF.
        records = [line for line in lines if not line.startswith(b"#")]
        contigs = [_contig(line) for line in lines if line.startswith(_CONTIG)]
        return cls(records, contigs)

    def digest(self) -> str:
        """Hash ordered contig attributes, then raw record bytes excluding LF.

        Each contig starts with ASCII C. Its ID and length each use a minus
        for missing, or a plus followed by eight-byte big-endian byte length
        and the attribute bytes. Each record starts with ASCII R followed by
        the same eight-byte length and the unmodified bytes (including any CR).
        """
        digest = sha256()
        for contig in self.contigs:
            digest.update(b"C")
            for value in contig:
                if value is None:
                    digest.update(b"-")
                else:
                    digest.update(b"+" + len(value).to_bytes(8, "big") + value)
        for line in self.records:
            digest.update(b"R" + len(line).to_bytes(8, "big") + line)
        return digest.hexdigest()


def _order_unphased_gt(line: bytes) -> bytes:
    # Keep CR attached to the same row, including when its final token is GT.
    cr = b"\r" if line.endswith(b"\r") else b""
    fields = line.removesuffix(cr).split(b"\t")
    if len(fields) < 10:
        return line
    keys = fields[8].split(b":")
    if b"GT" not in keys:
        return line
    gt_index = keys.index(b"GT")
    for i in range(9, len(fields)):
        sample = fields[i].split(b":")
        if gt_index >= len(sample):
            continue
        pair = sample[gt_index].split(b"/")
        if len(pair) == 2 and all(a == b"." or a.isdigit() for a in pair):
            sample[gt_index] = b"/".join(sorted(pair))
            fields[i] = b":".join(sample)
    return b"\t".join(fields) + cr


def _records_vs(actual: list[bytes], expected: list[bytes]) -> str:
    if actual == expected:
        return "identical"
    if len(actual) == len(expected) and all(
        a == b or _order_unphased_gt(a) == _order_unphased_gt(b)
        for a, b in zip(actual, expected, strict=True)
    ):
        return "equivalent"
    return "different"


def compare_output(
    data: bytes, input_data: bytes, base_data: bytes
) -> tuple[str, dict[str, object]]:
    """Classify a tool's output against its input first, then the clean base."""
    actual = _Projection.parse(data)
    original = _Projection.parse(input_data)
    base = _Projection.parse(base_data)
    records_input = _records_vs(actual.records, original.records)
    records_base = _records_vs(actual.records, base.records)
    contigs_input = actual.contigs == original.contigs
    contigs_base = actual.contigs == base.contigs
    if records_input != "different" and contigs_input:
        result = "equals_input"
    elif records_base != "different" and contigs_base:
        result = "equals_base"
    else:
        result = "differs"
    return result, {
        "record_count": len(actual.records),
        "records_vs_input": records_input,
        "records_vs_base": records_base,
        "contigs_vs_input": contigs_input,
        "contigs_vs_base": contigs_base,
        "comparison_sha256": actual.digest(),
    }
