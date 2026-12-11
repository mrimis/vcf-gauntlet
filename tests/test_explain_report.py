import hashlib
from dataclasses import replace

import pytest

from vcf_gauntlet import __version__
from vcf_gauntlet.catalogue import bundled_catalogue
from vcf_gauntlet.check_report import cite_text
from vcf_gauntlet.explain import explain, render_report
from vcf_gauntlet.repair_results import bundled_results_directory
from vcf_gauntlet.results import Results, load_results

ONE_LINE = "Reference allele mismatch at chr17:43044295 .. REF_SEQ:'G' vs VCF:'A'"
LOG = (
    "[W::vcf_parse] Contig 'chr1' is not defined in the header. (Quick workaround: index the file with tabix.)\n"
    "[W::vcf_parse] Contig 'chr2' is not defined in the header. (Quick workaround: index the file with tabix.)\n"
    "\n"
    "Lines   total/split/joined/realigned/removed/skipped:\t60/0/0/0/0/0\n"
    "is not defined in the header\n"
    "12345\n"
    "[E::vcf_format] Invalid BCF, CONTIG id=7 not present in the header\n"
    "[flush_buffer] Error: cannot write to -\n"
    "Segmentation fault (core dumped)\n"
    "something else went wrong here\n"
)


@pytest.fixture(scope="module")
def lookup():
    record = load_results(bundled_results_directory())
    catalogue = bundled_catalogue()

    def run(text):
        return explain(text, record, catalogue)

    return run


@pytest.mark.parametrize(
    ("text", "size", "digest"),
    [
        (
            ONE_LINE,
            1037,
            "1a3e8900593864e3589e216c61ca69f577408731de41393e2f03ece0dfaee792",
        ),
        (LOG, 3977, "6f5094f1b422c14754fd708e447c534e83697c864fd54686adf7b2186ec378ff"),
    ],
)
def test_report_bytes(lookup, text, size, digest):
    lines = iter(render_report(lookup(text)).splitlines(keepends=True))
    assert next(lines) == f"vcf-gauntlet explain, version {__version__}\n"
    # The version and the citation follow the package; the rest is fixed.
    body = []
    citations = []
    for line in lines:
        (citations if line.startswith("Cite: ") else body).append(line)
    assert citations == [f"Cite: {cite_text()}\n"]
    payload = "".join(body).encode()
    assert len(payload) == size
    assert hashlib.sha256(payload).hexdigest() == digest


def test_report_json(lookup):
    report = lookup(LOG)
    assert list(report) == [
        "tool",
        "version",
        "command",
        "lines",
        "lines_left_out",
        "kinds",
        "matched",
        "messages",
        "citation",
    ]
    assert (report["tool"], report["version"], report["command"]) == (
        "vcf-gauntlet",
        __version__,
        "explain",
    )
    assert (
        report["lines"],
        report["lines_left_out"],
        report["kinds"],
        report["matched"],
    ) == (8, 0, 7, 5)
    assert report["citation"] == {"cite": cite_text()}
    messages = report["messages"]
    assert [m["lines"] for m in messages] == [2, 1, 1, 1, 1, 1, 1]
    assert [m["match"] for m in messages] == [
        "same",
        "similar",
        "part",
        "same",
        "similar",
        "none",
        "none",
    ]
    assert [m["message"] for m in messages] == [
        " ".join(LOG.splitlines()[i].split()) for i in (0, 3, 4, 6, 7, 8, 9)
    ]
    assert all(list(m) == ["message", "lines", "match", "matches"] for m in messages)
    assert messages[-2]["matches"] == messages[-1]["matches"] == []
    matches = [match for message in messages for match in message["matches"]]
    for match in matches:
        assert list(match) == [
            "score",
            "recorded_line",
            "recorded_lines",
            "tools",
            "clean_file",
            "defects",
            "url",
        ]
    assert [m["score"] for m in matches] == [1.0, 0.8, 0.63, 0.55, 1.0, 0.8]
    assert [m["recorded_lines"] for m in matches] == [4, 7, 1, 4, 2, 1]
    assert [m["clean_file"] for m in matches] == [
        False,
        True,
        False,
        False,
        False,
        False,
    ]
    assert matches[1]["defects"] == []
    assert matches[0]["tools"] == [
        {
            "tool": "bcftools",
            "version": "bcftools 1.25",
            "operations": ["bcftools-view"],
        },
        {
            "tool": "cyvcf2",
            "version": "cyvcf2 0.35.0",
            "operations": ["cyvcf2-roundtrip"],
        },
    ]
    assert matches[0]["defects"] == [
        {
            "id": "VG002",
            "title": "No ##contig lines in the header",
            "url": "https://mrimis.github.io/vcf-gauntlet/defects/VG002.html",
        },
        {
            "id": "VG009",
            "title": "CHROM values without the chr prefix, header unchanged",
            "url": "https://mrimis.github.io/vcf-gauntlet/defects/VG009.html",
        },
    ]


@pytest.mark.parametrize(
    ("text", "result"),
    [
        ("Done", "the record has a match for this line."),
        ("NoSuchWord", "the record has no match for this line."),
        ("Done\nDONE", "the record has a match for these lines."),
        ("NoSuchWord\nnoSuchWord", "the record has no match for these lines."),
        ("Done\nNoSuchWord", "the record has a match for 1 of the 2 kinds of lines."),
        (
            "NoSuchWord\nAbsentWord",
            "the record has no match for any of the 2 kinds of lines.",
        ),
    ],
)
def test_report_result(lookup, text, result):
    report = lookup(text)
    output = render_report(report)
    assert "RESULT: " + result in output.splitlines()
    assert "Next step:" not in output
    if report["kinds"] == 1:
        assert "NO MATCH (" not in output
    if report["lines"] > 1 and report["kinds"] == 1:
        assert "Lines read: 2, of 1 kind." in output


def test_list_of_unmatched_lines(lookup):
    lines = [f"absentword{letter}" for letter in "abcdefghijklm"]
    report = lookup("\n".join(lines))
    assert report["matched"] == 0
    assert [message["message"] for message in report["messages"]] == lines
    output = render_report(report).splitlines()
    start = output.index("NO MATCH (13)") + 1
    assert output[start : start + 10] == ["  " + line for line in lines[:10]]
    assert (
        output[start + 10]
        == "  and 3 more. The JSON report lists every line. Write it with --json."
    )
    assert output[start + 11] == ""


def test_group_with_a_clean_run_from_another_tool():
    # The catalogue title and the version lines are supplied by the caller.
    defect = replace(bundled_catalogue()[0], title="Test title")
    rows = {}
    for file, tool, id_, line in [
        ("a.vcf", "beta", defect.id, "Look at chr2"),
        ("b.vcf", "alpha", None, "Look at chr1"),
    ]:
        rows[file, tool + "-read"] = {
            "file": file,
            "tool": tool,
            "tool_version": tool + " 7",
            "operation": tool + "-read",
            "defect_id": id_,
            "stderr_tail": [line],
            "report_head": [],
            "steps": [],
        }
    record = Results(
        rows,
        {"a.vcf": defect.id, "b.vcf": None},
        {"alpha": "alpha 7", "beta": "beta 7"},
        {"alpha-read": "alpha", "beta-read": "beta"},
    )
    report = explain("Look\t at chr3\nlook at chr4", record, (defect,))
    [message] = report["messages"]
    assert message["message"] == "Look at chr3" and message["lines"] == 2
    [match] = message["matches"]
    assert match["recorded_line"] == "Look at chr1" and match["recorded_lines"] == 2
    assert match["defects"] == [] and match["clean_file"] is True
    assert [t["tool"] for t in match["tools"]] == ["alpha", "beta"]
    assert "Next step:" not in render_report(report)
