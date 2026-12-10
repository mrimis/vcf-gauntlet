import json
from collections import defaultdict
from urllib.parse import unquote, urlsplit

from test_site import RESULTS, build, observations, page_at


def test_each_message_and_all_its_observations(tmp_path):
    site = build(tmp_path / "site")
    main = page_at(site, "messages.html").find(".//main")
    intro = main.findtext("div/p")
    assert "last three stderr lines and the first three report lines" in intro
    assert "printed for the clean base as well does not point to a defect." in intro

    rows = observations()
    expected = defaultdict(lambda: defaultdict(dict))
    base_lines = defaultdict(set)
    for row in rows:
        tool = row["tool"]
        defect_id = row["defect_id"]
        for field in ("stderr_tail", "report_head"):
            for line in row[field]:
                page = f"defects/{defect_id}.html" if defect_id else "base.html"
                expected[tool][line][page + "#" + row["operation"]] = row
                if defect_id is None:
                    base_lines[tool].add(line)

    sections = main.findall("section")
    sections_start = list(main).index(sections[0])
    opening, link_line = list(main)[:sections_start]
    assert opening.findtext("p") == intro
    jumps = [(a.text, a.get("href")) for a in link_line.iter("a")]
    assert jumps == [(s.findtext("h2"), "#" + s.attrib["id"]) for s in sections]
    assert [section.findtext("h2") for section in sections] == sorted(
        {row["tool"] for row in rows}
    )
    ids = set()
    pages = {}
    for section in sections:
        tool = section.findtext("h2")
        assert [h.text for h in section.findall("h3")] == [
            "Printed only for defect files",
            "Printed for the clean base as well",
        ]
        lists = section.findall("ul")
        groups = [expected[tool].keys() - base_lines[tool], base_lines[tool]]
        for listing, lines in zip(lists, groups, strict=True):
            entries = listing.findall("li")
            assert [e.findtext("pre/a/code") for e in entries] == sorted(lines)
            for entry in entries:
                message = entry.findtext("pre/a/code")
                anchor = entry.attrib["id"]
                assert anchor and anchor not in ids
                assert entry.find("pre/a").get("href") == "#" + anchor
                ids.add(anchor)
                runs = entry.findall("./ul/li")
                matched = set()
                for run in runs:
                    link = run.find("a")
                    href = link.attrib["href"]
                    assert href not in matched
                    matched.add(href)
                    row = expected[tool][message][href]
                    assert [el.text for el in link.findall("code")] == [
                        row["operation"],
                        row["file"],
                    ]
                    badge = run.find("span")
                    assert "badge" in badge.get("class").split()
                    assert badge.text == badge.get("data-tone") == row["status"]
                    url = urlsplit(href)
                    if url.path not in pages:
                        pages[url.path] = page_at(site, url.path)
                    target = pages[url.path]
                    card = target.find(f".//article[@id='{unquote(url.fragment)}']")
                    assert card.get("data-operation") == row["operation"]
                    label = "".join(link.itertext())
                    assert target.findtext(".//h1") in label
                    if row["defect_id"] is not None:
                        assert row["defect_id"] in label
                assert matched == expected[tool][message].keys()


def test_permalink_stability_escaping_and_duplicate_lines(tmp_path):
    normal = build(tmp_path / "first")
    result_dir = tmp_path / "edited"
    result_dir.mkdir()
    for name in ("environment.json", "repairs.jsonl"):
        (result_dir / name).write_bytes((RESULTS / name).read_bytes())

    rows = observations()
    line = '\t<script title="a&b">message</script>  '
    tools = sorted({row["tool"] for row in rows})[:2]
    for tool in tools:
        row = next(row for row in rows if row["tool"] == tool and row["defect_id"])
        row["stderr_tail"] = [line, line, line.rstrip()]
        row["report_head"] = [line]
    (result_dir / "observations.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in reversed(rows)),
        encoding="utf-8",
        newline="\n",
    )
    edited = build(tmp_path / "second", result_dir)

    def anchors(site):
        main = page_at(site, "messages.html").find(".//main")
        assert main.find(".//script") is None
        result = {}
        for section in main.findall("section"):
            tool = section.findtext("h2")
            for entry in section.findall("./ul/li"):
                text = entry.findtext("pre/a/code")
                result[tool, text] = entry.attrib["id"]
                if text == line:
                    assert len(entry.findall("./ul/li/a")) == 1
        return result

    original = anchors(normal)
    changed = anchors(edited)
    for key in original.keys() & changed.keys():
        assert original[key] == changed[key]
    assert changed[tools[0], line] != changed[tools[1], line]
    assert changed[tools[0], line] != changed[tools[0], line.rstrip()]
