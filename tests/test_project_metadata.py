import json
import re
import tomllib
from pathlib import Path

from vcf_gauntlet import __version__

ROOT = Path(__file__).resolve().parents[1]


def test_readme_counts_match_catalogue_and_observations():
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
    overview = (ROOT / "README.md").read_text(encoding="utf-8").split("\n## ", 1)[0]
    for label, count in counts.items():
        assert re.findall(rf"\b(\d+) {label}\b", overview) == [str(count)], label


def test_citation_version_matches_package():
    citation = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    assert re.findall(r"^version: ([^\n]+)$", citation, re.MULTILINE) == [__version__]
