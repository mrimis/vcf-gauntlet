"""Read the displayed shell words back and compare them with the source TOML."""

import shlex
import tomllib

import pytest
from test_site import ROOT, build, page_at

from vcf_gauntlet.operations import shell_argument


@pytest.mark.parametrize(
    ("argument", "shown"),
    [
        ("plain", "plain"),
        ("{input}", "{input}"),
        ("AZaz09_@%+=:,./-{}", "AZaz09_@%+=:,./-{}"),
        ("", "''"),
        ("a b", "'a b'"),
        ("it's", r"'it'\''s'"),
        ("$HOME", "'$HOME'"),
        ('a"b', """'a"b'"""),
        (r"back\slash", r"'back\slash'"),
        ("*.vcf", "'*.vcf'"),
        ("!x", "'!x'"),
        ("~/x", "'~/x'"),
        ("a;b", "'a;b'"),
        ("é", "'é'"),
    ],
)
def test_shell_argument(argument, shown):
    assert shell_argument(argument) == shown
    assert shlex.split(shown, posix=True) == [argument]


def assert_steps(shown, steps):
    assert [shlex.split(line, posix=True) for line in shown.splitlines()] == [
        step["args"] + ([">", step["stdout"]] if "stdout" in step else [])
        for step in steps
    ]


def test_shown_operations_and_repairs_round_trip_to_the_toml(tmp_path):
    site = build(tmp_path / "site")
    tools = ROOT / "tools"
    operations = tomllib.loads((tools / "operations.toml").read_text(encoding="utf-8"))[
        "operation"
    ]
    repairs = tomllib.loads((tools / "repairs.toml").read_text(encoding="utf-8"))[
        "repair"
    ]
    operations_page = page_at(site, "operations.html").find(".//main")
    heading, explanation = list(operations_page)[:2]
    assert heading.tag == "h1" and heading.text == "Operations"
    assert explanation.tag == "p"
    assert "".join(explanation.itertext()) == (
        "The commands are written for a POSIX shell. A name in braces is a placeholder: "
        "{input} is the VCF file, {reference} is the reference FASTA, {workdir} is the working folder, "
        "where the harness also puts the support files of the corpus, and {tools} is the folder tools of the repository."
    )
    assert [code.text for code in explanation.findall("code")] == [
        "{input}",
        "{reference}",
        "{workdir}",
        "{tools}",
    ]
    displayed = {}
    for section in operations_page.findall("section"):
        for index, child in enumerate(section):
            if child.tag == "h3":
                displayed[child.get("id")] = section[index + 1].findtext("code")
    observations = page_at(site, "defects/VG001.html").find(
        ".//section[@id='observations']"
    )
    cards = {
        card.get("data-operation"): card.findtext("pre[@class='commands']/code")
        for card in observations.findall("article")
    }
    assert displayed.keys() == cards.keys() == {op["id"] for op in operations}
    for op in operations:
        assert_steps(displayed[op["id"]], op["steps"])
        assert_steps(cards[op["id"]], op["steps"])

    blocks = {}
    for path in sorted((site / "defects").glob("*.html")):
        page = page_at(site, "defects/" + path.name)
        for article in page.findall(".//section[@id='repairs']/article"):
            blocks[path.stem, article.get("id")] = article.findtext(
                "pre[@class='commands']/code"
            )
    assert blocks.keys() == {
        (defect, "repair-" + repair["id"])
        for repair in repairs
        for defect in repair["defects"]
    }
    for repair in repairs:
        for defect in repair["defects"]:
            assert_steps(blocks[defect, "repair-" + repair["id"]], repair["steps"])

    expected_lines = r"""
awk 'BEGIN { print "1 chr1"; print "2 chr2"; print "3 chr3"; print "X chrX"; print "MT chrM" }' > {workdir}/chr-names.txt
awk '!/^##contig=/' {input} > {workdir}/no-contigs.vcf
awk '{ sub(/\r$/, ""); print }' {input}
awk 'BEGIN { FS = OFS = "\t" } /^#/ { print; next } { $1 = ($1 == "MT") ? "chrM" : "chr" $1; print }' {input}
awk '/^#/ || !seen[$0]++' {input}
awk 'BEGIN { FS = OFS = "\t" } !/^#/ && $1 == "chr3" { $2 = $2 + 1 } { print }' {input}
awk 'BEGIN { FS = OFS = "\t" } !/^#/ { $4 = toupper($4); if ($5 !~ /[<>\[\]]/) $5 = toupper($5) } { print }' {input}
""".strip().splitlines()
    assert set(expected_lines) <= {
        line for block in blocks.values() for line in block.splitlines()
    }
