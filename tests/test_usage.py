import json
import re
from html import escape
from pathlib import Path

import pytest
from test_site import build, page_at

from vcf_gauntlet import CITED_VERSION, LATEST_RELEASE
from vcf_gauntlet.cli import main

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = (
    "test_with_vcf_gauntlet.py",
    "toy_tool.py",
    "run_all.sh",
    "github-actions.yml",
)
SECTIONS = [
    "Check your own VCF",
    "Check many files",
    "Fix what can be fixed",
    "Look up an error message",
    "Run the recorded commands with your own tools",
    "Get the corpus",
    "Check what you got",
    "Test your tool with pytest",
    "Test your tool from a shell",
    "Run it in GitHub Actions",
    "Read the published observations",
    "Pin a release and cite it",
]


@pytest.fixture(scope="module")
def guide(tmp_path_factory):
    directory = tmp_path_factory.mktemp("guide")
    out = directory / "docs" / "USAGE.md"
    assert main(["usage", "--out", str(out)]) == 0
    assert out.read_bytes() == (ROOT / "docs" / "USAGE.md").read_bytes()
    site = build(directory / "site")
    return out.read_text(encoding="utf-8"), site, page_at(site, "use.html")


def test_usage_sections_sources_and_release_tag(guide):
    markdown, site, page = guide
    assert re.findall(r"^## (.+)$", markdown, re.M) == SECTIONS
    assert ["".join(h.itertext()) for h in page.findall(".//main//h2")] == SECTIONS
    md_blocks = re.findall(r"^```[^\n]*\n(.*?)^```$", markdown, re.M | re.S)
    html_blocks = ["".join(c.itertext()) for c in page.findall(".//pre/code")]
    for name in EXAMPLES:
        source = (ROOT / "examples" / name).read_bytes().decode("utf-8")
        assert source in md_blocks, name
        assert source in html_blocks, name
    release_tag = re.compile(r"\bv\d+\.\d+\.\d+(?:[-+][\w.-]+)?")
    # Third-party version strings are part of the unedited checker report.
    report = (
        page.find(".//section[h2='Check your own VCF']").findall("pre/code")[1].text
    )
    for text, shown_report in (
        (markdown, report),
        ((site / "use.html").read_text(encoding="utf-8"), escape(report)),
    ):
        assert shown_report in text
        assert set(release_tag.findall(text.replace(shown_report, ""))) == {
            LATEST_RELEASE
        }
        assert f"select version {LATEST_RELEASE}." in text
    section = page.find(".//section[h2='Read the published observations']")
    assert section.find(".//a[@href='messages.html']").text == "message index"
    published = markdown.split("## Read the published observations\n", 1)[1].split(
        "\n## ", 1
    )[0]
    assert (
        "[message index](https://mrimis.github.io/vcf-gauntlet/messages.html)"
        in published
    )
    for path in (ROOT / "examples").iterdir():
        if path.is_file():
            tags = release_tag.findall(path.read_text(encoding="utf-8"))
            assert all(tag == LATEST_RELEASE for tag in tags), path.name
    install = f"python -m pip install vcf-gauntlet=={LATEST_RELEASE[1:]} pytest"
    step = f"      - run: {install}"
    workflow = (ROOT / "examples/github-actions.yml").read_text(encoding="utf-8")
    assert step in workflow.splitlines()
    assert step in markdown.splitlines()
    assert "git+" not in workflow
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    citation = readme.split("## How to cite\n\n", 1)[1].split("\n\n", 1)[0]
    assert citation in markdown
    guide_citation = page.find(".//section[h2='Pin a release and cite it']").findall(
        "p"
    )[-1]
    for text in (citation, "".join(guide_citation.itertext())):
        assert re.findall(r"Dataset, version ([^\s]+)\.", text) == [CITED_VERSION]


def field_paths(value, prefix=""):
    """Collect named fields, including fields that occur only in later array elements."""
    paths = set()
    if isinstance(value, dict):
        for key, item in value.items():
            path = f"{prefix}.{key}" if prefix else key
            paths.add(path)
            paths.update(field_paths(item, path))
    elif isinstance(value, list):
        for item in value:
            paths.update(field_paths(item, prefix + "[]"))
    return paths


def test_record_comparisons_follow_the_observation_fields(guide):
    markdown, _, page = guide
    observation = markdown.split("### Observation fields\n", 1)[1]
    obs_table, paragraph, following = observation.lstrip("\n").split("\n\n", 2)
    assert obs_table.startswith("| Field | Meaning |")
    assert paragraph.startswith("The record comparison values are")
    assert following.startswith("### Repair fields\n\n")

    section = list(page.find(".//section[h2='Read the published observations']"))
    obs_list = page.find(".//dl[@id='observation-fields']")
    comparison, repairs = section[section.index(obs_list) + 1 :][:2]
    assert comparison.tag == "p"
    assert "".join(comparison.itertext()) == paragraph.replace("`", "")
    assert repairs.tag == "h3" and repairs.text == "Repair fields"


def test_documented_fields_match_published_data(guide):
    markdown, site, page = guide
    manifest = json.loads((site / "corpus/manifest.json").read_bytes())
    catalogue = json.loads((site / "data/catalogue.json").read_bytes())
    observations = [
        json.loads(line)
        for line in (site / "data/observations.jsonl").read_bytes().splitlines()
    ]
    repairs = [
        json.loads(line)
        for line in (site / "data/repairs.jsonl").read_bytes().splitlines()
    ]
    assert "https://mrimis.github.io/vcf-gauntlet/data/repairs.jsonl" in markdown
    assert page.find(".//a[@href='data/repairs.jsonl']") is not None
    env = json.loads((site / "data/environment.json").read_bytes())
    repair_keys = {k for k in env if k.startswith("repair")}
    env_list = page.find(".//dl[@id='repair-environment-fields']")
    assert {k.text for k in env_list.findall("div/dt/code")} == repair_keys
    for key in repair_keys:
        assert f"| `{key}` |" in markdown
    for name, items in (
        ("Manifest", [manifest]),
        ("Catalogue", catalogue),
        ("Observation", observations),
        ("Repair", repairs),
    ):
        actual = set().union(*(field_paths(item) for item in items))
        (field_list,) = page.findall(f".//dl[@id='{name.lower()}-fields']")
        definitions = []
        for group in field_list:
            assert group.tag == "div"
            term, meaning = group
            assert term.tag == "dt" and meaning.tag == "dd"
            definitions.append(("".join(term.itertext()), "".join(meaning.itertext())))
        section = markdown.split(f"### {name} fields\n", 1)[1].split("\n#", 1)[0]
        md_rows = re.findall(r"^\| `([^`]+)` \| (.+) \|$", section, re.M)
        assert definitions == md_rows
        assert sorted(key for key, _ in definitions) == sorted(actual), name


@pytest.mark.parametrize("html", [False, True])
@pytest.mark.parametrize("release,shown", [("v0.2.0", True), ("v0.3.0", False)])
def test_development_install_note_follows_the_latest_release(
    monkeypatch, html, release, shown
):
    from vcf_gauntlet import usage

    monkeypatch.setattr(usage, "LATEST_RELEASE", release)
    rendered = usage._render(html, report="", fix_report="", repair_coverage="")
    install = 'python -m pip install "vcf-gauntlet @ git+https://github.com/mrimis/vcf-gauntlet@main"'
    assert ((escape(install) if html else install) in rendered) is shown
    for command in ("check-many", "explain", "rerun"):
        section = rendered.split(f'id="{command}"', 1)[1]
        section = section.split("</section>" if html else "\n## ", 1)[0]
        note = f"The command {command} is newer than release 0.2.0. Until the next release, install the development version to use it:"
        assert (note in section) is shown
        assert ((escape(install) if html else install) in section) is shown


def test_rerun_example_in_both_guides_matches_the_hosted_report(guide):
    markdown, _, page = guide
    example = (ROOT / "results/rerun-example.txt").read_bytes().decode("utf-8")
    section = page.find(".//section[@id='rerun']")
    assert section.findall("pre/code")[-1].text == example
    excerpt = markdown.split("## Run the recorded commands with your own tools", 1)[
        1
    ].split("\n## ", 1)[0]
    assert "```text\n" + example + "```" in excerpt


def test_explain_example_in_both_guides_matches_the_command(guide, capsys):
    markdown, site, page = guide
    section = page.find(".//section[@id='explain']")
    commands, report = [code.text for code in section.findall("pre/code")][-2:]
    message = "Reference allele mismatch at chr17:43044295 .. REF_SEQ:'G' vs VCF:'A'"
    assert commands.splitlines()[1] == f'vcf-gauntlet explain "{message}"'
    assert main(["explain", message]) == 0
    assert capsys.readouterr().out == report
    excerpt = markdown.split("## Look up an error message\n", 1)[1].split("\n## ", 1)[0]
    assert "```text\n" + report + "```" in excerpt
    intro = page_at(site, "messages.html").find(".//main/div/p")
    assert intro.find("a[@href='use.html#explain']").text == "vcf-gauntlet explain"
    assert "".join(intro.itertext()).endswith(
        "To look up a message of your own in these lines, use the command vcf-gauntlet explain."
    )


def test_many_example_in_both_guides_matches_the_command(
    guide, tmp_path, monkeypatch, capsys
):
    markdown, _, page = guide
    section = page.find(".//section[@id='check-many']")
    commands, report, multiqc = [code.text for code in section.findall("pre/code")][-3:]
    assert commands.splitlines() == [
        "vcf-gauntlet check-many calls/*.vcf.gz --reference genome.fa --out gauntlet",
        "vcf-gauntlet check-many --list files.txt --out gauntlet",
    ]
    assert multiqc.splitlines() == [
        "vcf-gauntlet check sample1.vcf.gz --multiqc sample1.vcf-gauntlet_mqc.json",
        "multiqc .",
    ]
    assert (
        section.find("p/a[@href='https://docs.seqera.io/multiqc/custom_content/']").text
        == "custom content"
    )
    monkeypatch.chdir(tmp_path)
    corpus = ROOT / "corpus"
    files = [corpus / "base.vcf"]
    for defect in ("VG001", "VG004", "VG015"):
        (file,) = (corpus / "defects").glob(f"{defect}-*.vcf")
        files.append(file)
    assert (
        main(
            [
                "check-many",
                *(str(file) for file in files),
                "--reference",
                str(corpus / "reference.fa"),
                "--out",
                "gauntlet",
            ]
        )
        == 1
    )
    assert capsys.readouterr().out == report
    excerpt = markdown.split("## Check many files\n", 1)[1].split("\n## ", 1)[0]
    assert "```text\n" + report + "```" in excerpt
