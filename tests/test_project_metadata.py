import json
import re
import tomllib
from pathlib import Path

import pytest

from vcf_gauntlet import __version__
from vcf_gauntlet.catalogue import FIXABLE_IDS, bundled_catalogue
from vcf_gauntlet.repair_pages import coverage
from vcf_gauntlet.repair_results import load_repairs
from vcf_gauntlet.web_assets import runtime_pin

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("document", ["README.md", f"docs/releases/{__version__}.md"])
def test_published_counts_match_catalogue_and_observations(document):
    catalogue_ids = set()
    for path in (ROOT / "catalogue" / "defects").glob("*.toml"):
        with path.open("rb") as stream:
            catalogue_ids.add(tomllib.load(stream)["id"])
    observations = [
        json.loads(line)
        for line in (ROOT / "results" / "observations.jsonl").read_bytes().splitlines()
    ]
    assert {r["defect_id"] for r in observations if r["defect_id"]} == catalogue_ids
    counts = {
        "defects": len(catalogue_ids),
        "tools": len({r["tool"] for r in observations}),
        "operations": len({r["operation"] for r in observations}),
        "observations": len(observations),
    }
    overview = (ROOT / document).read_text(encoding="utf-8").split("\n## ", 1)[0]
    sections = [overview]
    if document == "README.md":
        count_line, alt_text = re.search(
            r"^(\[.*? observations\]\(docs/RESULTS\.md\))\n\n!\[([^\]]+)\]\(docs/overview\.svg\)$",
            overview,
            re.M,
        ).groups()
        sections = [count_line, alt_text]
    for section in sections:
        for label, count in counts.items():
            assert re.findall(rf"\b(\d+) {label}\b", section) == [str(count)], label


def test_citation_version_matches_package():
    citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    assert re.findall(r"^version: ([^\n]+)$", citation, re.MULTILINE) == [__version__]
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    cite = readme.split("## How to cite\n\n", 1)[1].split("\n\n", 1)[0]
    assert re.findall(r"Dataset, version ([^\s]+)\.", cite) == [__version__]


def test_zenodo_and_citation_share_dataset_metadata():
    citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    raw = (ROOT / ".zenodo.json").read_bytes()
    assert b"\r" not in raw and raw.endswith(b"\n")
    zenodo = json.loads(raw.decode("utf-8"))

    def scalar(key):
        (value,) = re.findall(rf"^[ ]*(?:- )?{key}: (.+)$", citation, re.MULTILINE)
        return json.loads(value) if value.startswith('"') else value

    assert len(re.findall(r'^abstract: "[^"\n]+"$', citation, re.MULTILINE)) == 1
    authors = re.search(r"^authors:\n((?: +[^\n]+\n)+)", citation, re.MULTILINE)
    assert (
        authors
        and sum(line.startswith("  - ") for line in authors[1].splitlines()) == 1
    )
    assert "affiliation:" not in authors[1]
    keyword_block = re.search(r"^keywords:\n((?:  - .+\n)+)", citation, re.MULTILINE)
    assert keyword_block
    keywords = [line.removeprefix("  - ") for line in keyword_block[1].splitlines()]
    assert scalar("type") == "dataset"
    assert scalar("license") == "CC-BY-4.0"
    assert scalar("orcid") == "https://orcid.org/0000-0001-6581-1726"
    assert zenodo == {
        "title": scalar("title"),
        "description": scalar("abstract"),
        "upload_type": scalar("type"),
        "creators": [
            {
                "name": f"{scalar('family-names')}, {scalar('given-names')}",
                "orcid": scalar("orcid").removeprefix("https://orcid.org/"),
            }
        ],
        "keywords": keywords,
        "license": scalar("license"),
    }


def test_release_notes_preserve_readme_limits_and_provenance():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    notes = (ROOT / "docs" / "releases" / f"{__version__}.md").read_text(
        encoding="utf-8"
    )
    for heading in ("Limits", "How it was built"):
        delimiter = f"## {heading}\n\n"
        expected = readme.split(delimiter, 1)[1].split("\n\n", 1)[0]
        actual = notes.split(delimiter, 1)[1].split("\n\n", 1)[0]
        assert actual == expected


def test_release_notes_match_fixer_coverage_and_runtime():
    notes = (ROOT / "docs" / "releases" / "0.2.0.md").read_text(encoding="utf-8")
    entries = bundled_catalogue()
    assert f"It repairs {len(FIXABLE_IDS)} of the {len(entries)} defects," in notes
    assert coverage(entries, load_repairs(ROOT / "results")) in notes
    assert f"runs on Pyodide {runtime_pin().version}," in notes


def test_corpus_files_match_release_0_1_0():
    baseline = ROOT / "tests" / "data" / "corpus-files-0.1.0.json"
    manifest = json.loads((ROOT / "corpus" / "manifest.json").read_bytes())
    assert manifest["files"] == json.loads(baseline.read_bytes())
