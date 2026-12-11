"""Check genotype text, allele numbers and INFO cardinality in small VCFs."""

import pytest

from vcf_gauntlet.check_report import check_file

HEADER = """##fileformat=VCFv4.2
##contig=<ID=chr1,length=6000>
##INFO=<ID=DP,Number=1,Type=Integer,Description="Depth">
##INFO=<ID=AF,Number=A,Type=Float,Description="Allele frequency">
##INFO=<ID=AD,Number=R,Type=Integer,Description="Allele depths">
##INFO=<ID=PR,Number=2,Type=Integer,Description="A pair">
##INFO=<ID=GL,Number=G,Type=Float,Description="Per genotype">
##INFO=<ID=ANY,Number=.,Type=Integer,Description="Any number">
##INFO=<ID=TXT,Number=1,Type=String,Description="Text, with a comma">
##INFO=<ID=FLG,Number=0,Type=Flag,Description="A flag">
##INFO=<ID=TW,Number=1,Type=Integer,Description="Declared twice, first">
##INFO=<ID=TW,Number=2,Type=Integer,Description="Declared twice, second">
##FORMAT=<ID=GT,Number=1,Type=String,Description="Genotype">
##FORMAT=<ID=DP,Number=1,Type=Integer,Description="Depth">
"""
IDS = ("VG021", "VG022", "VG023")
NO_GT = "no record has a GT field"
NO_INFO = "no INFO field with a declared number of values could be compared"

# Each data line lists ALT, INFO and any FORMAT and sample fields. The expected
# counts are in ID order. None means that the check could not run.
CASES = [
    ("K01", "C DP=1 GT 12-Dec 1-Jan", (2, 0, 0)),
    ("K02", "C DP=1 GT:DP 2-Feb:35 0/1:20", (1, 0, 0)),
    ("K03", "C DP=1 GT 1-jan 0/0", (0, 0, 0)),
    ("K04", "C DP=1 GT Jan-1 0/0", (0, 0, 0)),
    ("K05", "C DP=1 GT 001-Jan 0/0", (0, 0, 0)),
    ("K06", "C DP=1 DP:GT 1-Jan:0/1 3:0/1", (None, None, 0)),
    ("K07", "C DP=1 GT 1-January 0/0", (0, 0, 0)),
    ("K08", "C DP=1 GT 1|2 0/0", (0, 1, 0)),
    ("K09", "C DP=1 GT 0/2/2 2/2", (0, 2, 0)),
    ("K10", "C DP=1 GT ./2 0/0", (0, 1, 0)),
    ("K11", "C DP=1 GT 2 0/0", (0, 1, 0)),
    ("K12", "C DP=1 GT 0/10 0/0", (0, 1, 0)),
    ("K13", "C DP=1 GT 01/01 0/0", (0, 0, 0)),
    ("K14", ". DP=1 GT 0/1 0/0", (0, 0, 0)),
    ("K15", "<NON_REF> DP=1 GT 0/1 0/2", (0, 1, 0)),
    ("K16", "C DP=1 GT:DP 0/1:2 1/1:99", (0, 0, 0)),
    ("K17", "C,G DP=1 GT 1/2 2/2", (0, 0, 0)),
    ("K18", "C,G DP=1 GT 0/3 0/0", (0, 1, 0)),
    ("K19", "C,G,T,AA,AC,AG,AT,CA,CC,CG,CT DP=1 GT 0/11 0/12", (0, 1, 0)),
    ("K20", "C DP=1", (None, None, 0)),
    ("K21", "C PR=1 GT 0/1 0/0", (0, 0, 1)),
    ("K22", "C,G AF=0.5 GT 0/1 0/0", (0, 0, 1)),
    ("K23", "C,G AF=0.5,0.1 GT 0/1 0/0", (0, 0, 0)),
    ("K24", "C AD=3,4 GT 0/1 0/0", (0, 0, 0)),
    ("K25", "C AD=3,4,5 GT 0/1 0/0", (0, 0, 1)),
    ("K26", "C GL=1 GT 0/1 0/0", (0, 0, None)),
    ("K27", "C ANY=1,2,3 GT 0/1 0/0", (0, 0, None)),
    ("K28", "C TXT=a,b GT 0/1 0/0", (0, 0, None)),
    ("K29", "C,G AF=.;DP=. GT 0/1 0/0", (0, 0, None)),
    ("K30", "C DP;FLG GT 0/1 0/0", (0, 0, None)),
    ("K31", ". AF=0.5;AD=1 GT 0/0 0/0", (0, 0, None)),
    ("K32", "C TW=1,2 GT 0/1 0/0", (0, 0, 1)),
    ("K33", "C DP=1,2;PR=1 GT 0/1 0/0\nC PR=1,2,3 GT 0/1 0/0", (0, 0, 2)),
    ("K34", "C XX=1,2 GT 0/1 0/0", (0, 0, None)),
    ("K35", "C . GT 0/1 0/0", (0, 0, None)),
]


def write_case(path, records, sample_names=("S1", "S2")):
    columns = "#CHROM POS ID REF ALT QUAL FILTER INFO FORMAT".split()
    lines = ["\t".join([*columns, *sample_names])]
    for number, row in enumerate(records.splitlines(), start=1):
        alt, info, *samples = row.split()
        fields = ["chr1", str(10 * number), ".", "A", alt, ".", "PASS", info, *samples]
        lines.append("\t".join(fields))
    path.write_bytes((HEADER + "\n".join(lines) + "\n").encode())
    return path


@pytest.mark.parametrize("case_id,records,expected", CASES, ids=[c[0] for c in CASES])
def test_value_checks(case_id, records, expected, tmp_path):
    result = check_file(write_case(tmp_path / "case.vcf", records))
    defects = {d["id"]: d for d in result["defects"]}
    for defect_id, count in zip(IDS, expected, strict=True):
        defect = defects[defect_id]
        if count is None:
            assert defect["status"] == "not_checked"
            assert defect["reason"] == (NO_INFO if defect_id == "VG023" else NO_GT)
        else:
            assert defect["status"] == ("found" if count else "not_found")
            assert defect["reason"] is None
        assert defect["count"] == (count or 0)
    if case_id == "K09":
        assert defects["VG022"]["evidence"] == [
            "Line 16: chr1:10, sample S1: 0/2/2. The record has 1 ALT allele.",
            "Line 16: chr1:10, sample S2: 2/2. The record has 1 ALT allele.",
        ]
    if case_id == "K19":
        assert defects["VG022"]["evidence"] == [
            "Line 16: chr1:10, sample S2: 0/12. The record has 11 ALT alleles."
        ]
    if case_id == "K22":
        assert defects["VG023"]["evidence"] == [
            "Line 16: chr1:10 INFO AF has 1 value. Its ##INFO line says Number=A "
            "and the record has 2 ALT alleles."
        ]
    if case_id == "K33":
        assert defects["VG023"]["evidence"] == [
            "Line 16: chr1:10 INFO DP has 2 values. Its ##INFO line says Number=1.",
            "Line 17: chr1:20 INFO PR has 3 values. Its ##INFO line says Number=2.",
        ]


def test_unnamed_samples_use_their_column_numbers(tmp_path):
    path = write_case(tmp_path / "unnamed.vcf", "C DP=1 GT 0/0 1-Jan 0/2", ("S1",))
    defects = {d["id"]: d for d in check_file(path)["defects"]}
    assert defects["VG021"]["evidence"] == [
        "Line 16: chr1:10, sample column 11: 1-Jan."
    ]
    assert defects["VG022"]["evidence"] == [
        "Line 16: chr1:10, sample column 12: 0/2. The record has 1 ALT allele."
    ]


def test_multidigit_allele_beside_an_empty_allele(tmp_path):
    path = write_case(tmp_path / "empty-allele.vcf", "C DP=1 GT 10/ 0/1")
    defects = {d["id"]: d for d in check_file(path)["defects"]}
    assert defects["VG022"]["count"] == 1


def test_only_sample_text_before_the_first_colon_counts(tmp_path):
    path = write_case(tmp_path / "suffix.vcf", "C DP=1 GT 1-Jan:99 0/1:0/9")
    defects = {d["id"]: d for d in check_file(path)["defects"]}
    assert defects["VG021"]["evidence"] == ["Line 16: chr1:10, sample S1: 1-Jan."]
    assert defects["VG022"]["status"] == "not_found"
