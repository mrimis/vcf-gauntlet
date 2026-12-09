import pytest

from vcf_gauntlet.compare import compare_output

CONTIGS = b"##contig=<ID=chr1,length=99>\n##contig=<ID=chr2,length=32>\n"
COLUMNS = b"#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\tFORMAT\tS1\tS2\n"
ROW = b"chr1\t7\t.\tA\tG,T\t.\tPASS\tDP=17\tDP:GT:AD\t10:0/1:6,4\t7:1/2:0,3,4\n"
BASE = CONTIGS + COLUMNS + ROW


def test_identity_and_ignored_header_metadata():
    annotated = (
        b"##source=tool working in /different/path\n"
        rb'##contig=<assembly="extra,ID=decoy,escaped \" >,length=555",length=99,ID=chr1>'
        b'\n##contig=<ID=chr2,description="x,y",length=32,IDX=1>\n' + COLUMNS + ROW
    )
    status, detail = compare_output(annotated, BASE, BASE)
    assert status == "equals_input"
    assert detail == {
        "record_count": 1,
        "records_vs_input": "identical",
        "records_vs_base": "identical",
        "records_vs_clean_run": None,
        "contigs_vs_input": True,
        "contigs_vs_base": True,
        "contigs_vs_clean_run": None,
        "comparison_sha256": compare_output(BASE, BASE, BASE)[1]["comparison_sha256"],
    }
    assert len(detail["comparison_sha256"]) == 64


@pytest.mark.parametrize(
    ("column", "new"),
    list(
        enumerate(
            [
                b"1",
                b"8",
                b"rs1",
                b"C",
                b"T,G",
                b"0",
                b".",
                b"DP=18",
                b"DP:GP:AD",
                b"10:0/0:6,4",
                b"7:1/2:0,4,3",
            ]
        )
    ),
)
def test_every_record_field_counts(column, new):
    fields = ROW.removesuffix(b"\n").split(b"\t")
    fields[column] = new
    changed = CONTIGS + COLUMNS + b"\t".join(fields) + b"\n"
    core_matches = column in {2, 5, 6, 7, 10}
    assert compare_output(changed, BASE, BASE)[0] == (
        "core_input" if core_matches else "differs"
    )
    result, detail = compare_output(BASE, changed, BASE)
    assert result == "equals_base"
    assert detail["records_vs_input"] == ("core" if core_matches else "different")
    assert detail["records_vs_base"] == "identical"


def test_equivalent_unphased_pairs_in_gt_only():
    flipped = BASE.replace(b":0/1:", b":1/0:").replace(b":1/2:", b":2/1:")
    result, detail = compare_output(flipped, BASE, BASE)
    assert result == "equals_input" and detail["records_vs_input"] == "equivalent"
    assert (
        detail["comparison_sha256"]
        != compare_output(BASE, BASE, BASE)[1]["comparison_sha256"]
    )


@pytest.mark.parametrize(
    ("fmt", "before", "after", "expected"),
    [
        (b"GT", b"1|2", b"2|1", "different"),
        (b"GT", b"1|2", b"1/2", "different"),
        (b"GT", b"0/1/2", b"2/1/0", "different"),
        (b"GT", b"./1", b"1/.", "equivalent"),
        (b"DP:GT", b"17:10/2", b"17:2/10", "equivalent"),
        (b"GT:DP", b"0/1:7", b"1/0:8", "core"),
        (b"XG", b"0/1", b"1/0", "different"),
    ],
)
def test_format_and_ploidy_bound_gt_equivalence(fmt, before, after, expected):
    prefix = b"chr1\t7\t.\tA\tC\t.\tPASS\t.\t" + fmt + b"\t"
    _, detail = compare_output(prefix + after, prefix + before, prefix + before)
    assert detail["records_vs_input"] == expected


def test_cr_is_part_of_the_last_field_even_when_it_is_gt():
    lf = b"chr1\t7\t.\tA\tC\t.\tPASS\t.\tGT\t0/1\n"
    crlf = lf.replace(b"\n", b"\r\n")
    result, detail = compare_output(crlf.replace(b"0/1", b"1/0"), crlf, lf)
    assert result == "equals_input"
    assert detail["records_vs_input"] == "equivalent"
    assert detail["records_vs_base"] == "different"
    assert (
        compare_output(crlf, crlf, lf)[1]["comparison_sha256"]
        != (compare_output(lf, crlf, lf)[1]["comparison_sha256"])
    )
    assert compare_output(BASE.replace(b"\n", b"\r\n"), BASE, BASE)[1][
        "contigs_vs_input"
    ]


@pytest.mark.parametrize(
    "changed",
    [
        CONTIGS.replace(b"chr1", b"1"),
        CONTIGS.replace(b"length=99", b"length=98"),
        CONTIGS.replace(b",length=99", b""),
        b"",
        b"".join(reversed(CONTIGS.splitlines(keepends=True))),
    ],
)
def test_contig_id_length_and_order_count(changed):
    result, detail = compare_output(changed + COLUMNS + ROW, BASE, BASE)
    assert result == "core_input"
    assert detail["records_vs_input"] == "identical"
    assert detail["contigs_vs_input"] is False
    assert (
        detail["comparison_sha256"]
        != compare_output(BASE, BASE, BASE)[1]["comparison_sha256"]
    )


def test_record_order_and_count_are_significant():
    second = ROW.replace(b"chr1", b"chr2")
    two = BASE + second
    status, reordered = compare_output(CONTIGS + COLUMNS + second + ROW, two, two)
    assert status == "differs" and reordered["record_count"] == 2
    assert reordered["records_vs_base"] == "different"
    status, dropped = compare_output(CONTIGS + COLUMNS, two, two)
    assert status == "differs" and dropped["record_count"] == 0


def test_clean_run_precedence_and_contig_requirement():
    # All have the same variant core. Clean-run output uses a distinct INFO,
    # and can match in full even when a sample reverses an unphased GT.
    clean = BASE.replace(b"DP=17", b"AC=2")
    actual = clean.replace(b":1/2:", b":2/1:")
    assert compare_output(actual, clean, clean, clean)[0] == "equals_input"
    assert compare_output(actual, BASE, clean, clean)[0] == "equals_base"
    result, detail = compare_output(actual, BASE, BASE, clean)
    assert result == "equals_clean_run"
    assert detail["records_vs_clean_run"] == "equivalent"
    assert detail["contigs_vs_clean_run"] is True
    result, detail = compare_output(
        actual, BASE, BASE, clean.replace(b"length=99", b"length=88")
    )
    assert result == "core_input"
    assert detail["records_vs_clean_run"] == "equivalent"
    assert detail["contigs_vs_clean_run"] is False


def test_core_uses_gt_in_sample_order_and_ignores_contigs_and_other_fields():
    defect = BASE.replace(b"\tA\tG,T\t", b"\tC\tG,T\t")
    exported = b"chr1\t7\tnew\tA\tG,T\t3\t.\t.\tGT:DP\t1/0:30\t2/1:80\n"
    result, detail = compare_output(exported, defect, BASE)
    assert result == "core_base"
    assert detail["records_vs_input"] == "different"
    assert detail["records_vs_base"] == "core"
    assert detail["contigs_vs_base"] is False
    # A core-only match against the clean run has no output class of its own.
    result, detail = compare_output(exported, defect, defect, BASE)
    assert result == "differs" and detail["records_vs_clean_run"] == "core"
    for different in (
        exported.replace(b"1/0:30\t2/1:80", b"2/1:80\t1/0:30"),
        exported.replace(b"2/1:", b"2|1:"),
        exported.replace(b"\t2/1:80", b""),
        exported.replace(b"2/1:80", b"1/1:80"),
    ):
        assert compare_output(different, defect, BASE)[0] == "differs"
