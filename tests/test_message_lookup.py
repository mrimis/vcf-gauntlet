import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from test_site import build, page_at

from vcf_gauntlet.catalogue import bundled_catalogue
from vcf_gauntlet.message_lookup import MessageIndex, collapse_line, line_form
from vcf_gauntlet.repair_results import bundled_results_directory
from vcf_gauntlet.results import Results, load_results

CASES = json.loads(
    (Path(__file__).parent / "data" / "message-lookup.json").read_text(encoding="utf-8")
)


@pytest.fixture(scope="module")
def index():
    return MessageIndex(load_results(bundled_results_directory()), bundled_catalogue())


@pytest.mark.parametrize("case", CASES["forms"], ids=lambda row: row["case"])
def test_line_forms(case):
    assert " ".join(line_form(collapse_line(case["line"]))) == case["form"]


def test_bundled_forms(index):
    assert len(index.kinds) == 67
    forms = sorted(" ".join(tokens) for tokens in index.kinds)
    text = "".join(line + "\n" for line in forms).encode()
    assert len(text) == 5125
    assert hashlib.sha256(text).hexdigest() == (
        "efd32389bb869400bde5fec99545b036d1415c8fda45e76c071d5e5f26b8b9d7"
    )
    first_matches = [index.match(tokens)[1][0] for tokens in index.kinds]
    assert sum(match["recorded_lines"] for match in first_matches) == 109
    assert sum(match["clean_file"] for match in first_matches) == 14


@pytest.mark.parametrize("case", CASES["matches"], ids=lambda row: row["case"])
def test_match_with_bundled_record(index, case):
    kind, matches = index.match(line_form(collapse_line(case["line"])))
    assert kind == case["match"]
    if kind == "none":
        assert matches == []
    else:
        assert len(matches) == case["matches"]
        first = matches[0]
        assert first["score"] == case["score"]
        assert first["clean_file"] == case["clean"]
        assert [entry["id"] for entry in first["defects"]] == case["defects"]


def test_links_reach_the_exact_recorded_line(tmp_path, index):
    page = page_at(build(tmp_path / "site"), "messages.html")
    for tokens in index.kinds:
        match = index.match(tokens)[1][0]
        url = urlsplit(match["url"])
        assert (url.scheme, url.netloc, url.path) == (
            "https",
            "mrimis.github.io",
            "/vcf-gauntlet/messages.html",
        )
        element = page.find(f".//li[@id='{url.fragment}']/pre/a/code")
        assert element is not None and element.text == match["recorded_line"]


def test_part_ties_follow_first_pair_and_stop_at_three():
    # Four candidates with the same score, deliberately inserted in reverse tool order.
    rows = {}
    versions = {}
    tools = {}
    for tool in ("zed", "echo", "delta", "bravo"):
        rows["base.vcf", tool] = {
            "tool": tool,
            "stderr_tail": [f"{tool} could not read these records"],
            "report_head": [],
        }
        versions[tool] = tool
        tools[tool] = tool
    record = Results(rows, {"base.vcf": None}, versions, tools)
    kind, matches = MessageIndex(record, ()).match(
        line_form("could not read these records")
    )
    assert kind == "part"
    assert [m["tools"][0]["tool"] for m in matches] == ["bravo", "delta", "echo"]
    assert all(m["score"] == 0.91 for m in matches)
