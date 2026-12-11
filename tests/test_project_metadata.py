import json
import re
import tomllib
from pathlib import Path

import pytest

from vcf_gauntlet import CITED_VERSION, LATEST_RELEASE, __version__
from vcf_gauntlet.catalogue import bundled_catalogue
from vcf_gauntlet.repair_pages import coverage
from vcf_gauntlet.repair_results import load_repairs
from vcf_gauntlet.web_assets import runtime_pin

ROOT = Path(__file__).resolve().parents[1]
RELEASE_VERSION = r"[0-9]+\.[0-9]+\.[0-9]+"
requires_release_preparation = pytest.mark.skipif(
    not re.fullmatch(RELEASE_VERSION, __version__)
    or LATEST_RELEASE == f"v{__version__}",
    reason="Release notes are compared with current data only while preparing a release.",
)


@pytest.mark.parametrize(
    "document",
    [
        "README.md",
        pytest.param(
            f"docs/releases/{__version__}.md", marks=requires_release_preparation
        ),
    ],
)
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


def test_package_and_citation_versions():
    version = re.fullmatch(rf"{RELEASE_VERSION}(\.dev[0-9]+)?", __version__)
    assert version
    assert CITED_VERSION == (
        LATEST_RELEASE.removeprefix("v") if version[1] else __version__
    )
    citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    assert re.findall(r"^version: ([^\n]+)$", citation, re.MULTILINE) == [CITED_VERSION]
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    cite = readme.split("## How to cite\n\n", 1)[1].split("\n\n", 1)[0]
    assert re.findall(r"Dataset, version ([^\s]+)\.", cite) == [CITED_VERSION]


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


@requires_release_preparation
def test_release_notes_preserve_readme_limits():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    notes = (ROOT / "docs" / "releases" / f"{__version__}.md").read_text(
        encoding="utf-8"
    )
    delimiter = "## Limits\n\n"
    expected = readme.split(delimiter, 1)[1].split("\n\n", 1)[0]
    actual = notes.split(delimiter, 1)[1].split("\n\n", 1)[0]
    assert actual == expected


@pytest.fixture
def release_notes():
    return (ROOT / "docs" / "releases" / f"{__version__}.md").read_text(
        encoding="utf-8"
    )


@requires_release_preparation
def test_release_notes_section_order(release_notes):
    assert re.findall(r"^## (.+)$", release_notes, re.MULTILINE) == [
        "What is new",
        "Install and run",
        "Get and verify the corpus",
        "Limits",
        "How to cite",
        "Licences",
    ]


@requires_release_preparation
def test_release_notes_name_their_own_version_and_tag(release_notes):
    tag = f"v{__version__}"
    repo = "https://github.com/mrimis/vcf-gauntlet"
    lines = release_notes.splitlines()
    assert lines[0] == f"# vcf-gauntlet {__version__}"
    assert f'python -m pip install "vcf-gauntlet @ git+{repo}@{tag}"' in lines
    assert f"git clone --branch {tag} --depth 1 {repo}.git" in lines
    licences = release_notes.split("## Licences\n", 1)[1]
    for name in ("LICENSE", "LICENSE-DATA"):
        assert f"({repo}/blob/{tag}/{name})" in licences
    cite = release_notes.split("## How to cite\n\n", 1)[1].splitlines()[0]
    assert f"Dataset, version {__version__}. Zenodo." in cite
    assert set(re.findall(rf"v{RELEASE_VERSION}", release_notes)) == {tag}


@requires_release_preparation
def test_release_notes_match_repair_coverage_and_tool_versions(release_notes):
    assert (
        coverage(bundled_catalogue(), load_repairs(ROOT / "results")) in release_notes
    )
    assert f"runs on Pyodide {runtime_pin().version}," in release_notes
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    (multiqc_version,) = re.findall(
        r'python -m pip install "multiqc==([^"]+)"', workflow
    )
    assert (
        f"reads both with MultiQC {multiqc_version} and compares every cell."
        in release_notes
    )


@requires_release_preparation
def test_release_notes_match_added_corpus_files(release_notes):
    baseline = json.loads((ROOT / "tests/data/corpus-files-0.2.0.json").read_bytes())
    files = json.loads((ROOT / "corpus/manifest.json").read_bytes())["files"]
    assert all(entry in files for entry in baseline)
    added = [entry["defect_id"] for entry in files if entry not in baseline]
    assert sorted(added) == ["VG021", "VG022", "VG023"]
    assert set(re.findall(r"VG[0-9]+", release_notes)) == set(added)
    assert (
        "The release adds three test files. Every corpus file of release 0.2.0 "
        "is still there, byte for byte." in release_notes
    )
