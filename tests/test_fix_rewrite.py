"""Check the round boundary and the read-back integrity check."""

from pathlib import Path

import pytest

from vcf_gauntlet import fix_rewrite
from vcf_gauntlet.check_report import check_file

HEADER = b"##contig=<ID=chr1,length=4>\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n"
ROW = b"chr1\t1\t.\tA\tC\t.\tPASS\t."


def test_mixed_line_endings_with_both_fixes_enabled(tmp_path):
    source = tmp_path / "input.vcf"
    # The first declaration has CRLF, the column line has LF and the last
    # record ends in CR alone. Both line-ending fixes are already authorized.
    source.write_bytes(HEADER.replace(b">\n", b">\r\n") + ROW + b"\r")
    target = tmp_path / "round.vcf"
    with fix_rewrite.prepare_round(source, check_file(source), None, tmp_path) as plan:
        assert plan.rewrite(target).keys() == {"VG008", "VG020"}
    assert target.read_bytes() == HEADER + ROW + b"\n"


@pytest.mark.parametrize("damage", ["missing", "different"])
def test_sort_readback_rejects_missing_or_changed_records(
    tmp_path, monkeypatch, damage
):
    source = tmp_path / "input.vcf"
    source.write_bytes(HEADER + ROW.replace(b"\t1\t", b"\t2\t") + b"\n" + ROW + b"\n")
    real_verify = fix_rewrite._verify

    def damage_candidate(path: Path, expected, dropped, count):
        raw = path.read_bytes()
        replacement = (
            b"" if damage == "missing" else ROW.replace(b"\tC\t", b"\tT\t") + b"\n"
        )
        path.write_bytes(raw.replace(ROW + b"\n", replacement))
        real_verify(path, expected, dropped, count)

    monkeypatch.setattr(fix_rewrite, "_verify", damage_candidate)
    with fix_rewrite.prepare_round(source, check_file(source), None, tmp_path) as plan:
        with pytest.raises(
            ValueError,
            match=r"^The fixer could not verify its output\. It wrote nothing\.$",
        ):
            plan.rewrite(tmp_path / "candidate")


@pytest.mark.parametrize(
    ("name", "target_name"), [(rb"T\q", rb"chrT\q"), (rb"chrT\q", rb"T\q")]
)
def test_cr_index_and_quoted_declarations_change_only_target_bytes(
    tmp_path, name, target_name
):
    fasta = tmp_path / "reference.fa"
    reference = b">first\nA\n>" + target_name + b"\nA\n"
    fasta.write_bytes(reference)
    index = tmp_path / "reference.fa.fai"
    index.write_bytes(
        b"first\t1\t7\t1\t2\r"
        + target_name
        + b"\t1\t"
        + str(len(reference) - 2).encode()
        + b"\t1\t2\r"
    )
    # ID-looking text inside another field, quotes, unknown escapes and an
    # opaque byte outside the edited values must all keep their spelling.
    prefix = (
        b'##contig=<Description="before,ID=decoy,length=2,>after",Other="\xff",ID="'
    )

    def vcf(id_value, length):
        return (
            prefix
            + id_value
            + b'",length="'
            + length
            + b'">\n'
            + HEADER.split(b"\n", 1)[1]
            + ROW.replace(b"chr1", id_value)
            + b"\n"
        )

    source = tmp_path / "input.vcf"
    source.write_bytes(vcf(name, b"007"))
    for next_name, wanted, changed in (
        ("names.vcf", vcf(target_name, b"007"), {"VG001": 1}),
        ("lengths.vcf", vcf(target_name, b"1"), {"VG010": 1}),
    ):
        out = tmp_path / next_name
        with fix_rewrite.prepare_round(
            source, check_file(source, fasta), fasta, tmp_path
        ) as plan:
            assert plan.rewrite(out) == changed
        assert out.read_bytes() == wanted
        source = out
