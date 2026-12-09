import json
import re
import shutil
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree.ElementTree import Element, SubElement

import pytest

from vcf_gauntlet.catalogue import bundled_catalogue
from vcf_gauntlet.cli import main

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "corpus"
RESULTS = ROOT / "results"


class Page(HTMLParser):
    """Read the generated semantic HTML without a browser dependency."""

    void = {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }

    def __init__(self, source):
        super().__init__()
        self.root = Element("document")
        self.stack = [self.root]
        self.feed(source)
        self.close()
        assert self.stack == [self.root]

    def handle_starttag(self, tag, attrs):
        node = SubElement(self.stack[-1], tag, {k: v or "" for k, v in attrs})
        if tag not in self.void:
            self.stack.append(node)

    def handle_endtag(self, tag):
        if tag not in self.void:
            assert self.stack.pop().tag == tag

    def handle_data(self, data):
        parent = self.stack[-1]
        if len(parent):
            child = parent[-1]
            child.tail = (child.tail or "") + data
        else:
            parent.text = (parent.text or "") + data


def snapshot(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


def build(out, results=RESULTS):
    assert (
        main(
            [
                "site",
                "--results",
                str(results),
                "--corpus",
                str(CORPUS),
                "--out",
                str(out),
            ]
        )
        == 0
    )
    return out


@pytest.fixture(scope="module")
def website(tmp_path_factory):
    return build(tmp_path_factory.mktemp("website") / "site")


def observations():
    return [
        json.loads(line)
        for line in (RESULTS / "observations.jsonl").read_bytes().splitlines()
    ]


def test_two_sites_and_all_corpus_downloads_are_byte_identical(website, tmp_path):
    second = build(tmp_path / "second")
    assert snapshot(website) == snapshot(second)
    assert snapshot(build(second)) == snapshot(website)
    assert snapshot(website / "corpus") == snapshot(CORPUS)


def test_site_never_publishes_over_its_inputs(tmp_path):
    results = tmp_path / "results"
    corpus = tmp_path / "corpus"
    shutil.copytree(RESULTS, results)
    shutil.copytree(CORPUS, corpus)
    previous = snapshot(tmp_path)
    for out in (results, corpus, tmp_path):
        assert (
            main(
                [
                    "site",
                    "--results",
                    str(results),
                    "--corpus",
                    str(corpus),
                    "--out",
                    str(out),
                ]
            )
            != 0
        )
        assert snapshot(tmp_path) == previous


def test_site_requires_the_corpus_used_for_the_observations(tmp_path):
    other = tmp_path / "corpus"
    out = tmp_path / "site"
    assert main(["build", "--seed", "second seed", "--out", str(other)]) == 0
    args = [
        "site",
        "--results",
        str(RESULTS),
        "--corpus",
        str(other),
        "--out",
        str(out),
    ]
    assert main(args) != 0
    assert not (out / "index.html").exists()
    (other / "base.vcf").unlink()
    assert main(args) != 0
    assert not (out / "index.html").exists()


def test_offline_links_navigation_and_resources(website):
    pages = {
        path: Page(path.read_text(encoding="utf-8")).root
        for path in website.rglob("*.html")
    }
    assert set(pages) == {
        website / n for n in ("index.html", "operations.html", "about.html")
    } | {website / "defects" / f"{entry.id}.html" for entry in bundled_catalogue()}
    (css,) = website.rglob("*.css")
    css_text = css.read_text(encoding="utf-8")
    assert "prefers-color-scheme" in css_text
    assert not re.search(r"@import|url\(\s*['\"]?(?:https?:|//)", css_text, re.I)
    ids = {
        path: {e.attrib["id"] for e in root.iter() if "id" in e.attrib}
        for path, root in pages.items()
    }
    menus = set()
    for path, root in pages.items():
        assert root.find("html").get("lang") == "en"
        assert len(root.findall(".//h1")) == 1
        assert all(
            e.get("scope") in {"row", "col", "rowgroup", "colgroup"}
            for e in root.iter("th")
        )
        assert root.find(".//script") is None and root.find(".//base") is None
        (nav,) = root.findall(".//nav")
        menu = []
        for node in nav.iter("a"):
            link = urlsplit(node.attrib["href"])
            menu.append(
                (
                    "".join(node.itertext()).strip(),
                    (path.parent / link.path).resolve() if link.path else path,
                    link.fragment,
                )
            )
        assert len(menu) == 4
        menus.add(tuple(menu))
        assert root.find(".//a").get("href") == "#" + root.find(".//main").attrib["id"]
        for node in root.iter():
            assert not any(name.startswith("on") for name in node.attrib)
            for attr in ("src", "href"):
                if attr not in node.attrib:
                    continue
                url = urlsplit(node.attrib[attr])
                if url.scheme or url.netloc:
                    assert node.tag == "a" and url.scheme in {"https", "http"}
                    continue
                assert not url.path.startswith("/")
                target = (
                    (path.parent / unquote(url.path)).resolve() if url.path else path
                )
                assert target.is_relative_to(website) and target.is_file(), (
                    path,
                    target,
                )
                if url.fragment:
                    assert unquote(url.fragment) in ids[target]
    assert len(menus) == 1


def test_index_counts_and_all_per_defect_observations(website):
    rows = observations()
    index = Page((website / "index.html").read_text(encoding="utf-8")).root
    entries = bundled_catalogue()
    expected_counts = {
        "defects": len(entries),
        "tools": len({r["tool"] for r in rows}),
        "operations": len({r["operation"] for r in rows}),
        "observations": len(rows),
    }
    displayed_counts = {
        e.attrib["data-count"]: int("".join(e.itertext()))
        for e in index.findall(".//dd[@data-count]")
    }
    assert expected_counts == displayed_counts
    assert len(index.findall(".//table[@data-tool]")) == expected_counts["tools"]
    summary = index.find(".//table[@id='summary']")
    assert {
        tr.attrib["data-defect"] for tr in summary.findall(".//tr[@data-defect]")
    } == {entry.id for entry in entries}
    for entry in entries:
        file_rows = [r for r in rows if r["defect_id"] == entry.id]
        cells = summary.find(f".//tr[@data-defect='{entry.id}']")
        groups = Counter(
            r["output"] if r["status"] == "exit0" else "unsuccessful" for r in file_rows
        )
        expected = [
            groups["unsuccessful"],
            groups["equals_input"],
            groups["equals_base"],
            sum(
                groups[k]
                for k in ("differs", "equals_clean_run", "core_input", "core_base")
            ),
            groups["none"],
        ]
        assert [int("".join(cell.itertext())) for cell in list(cells)[-5:]] == expected
        page = Page(
            (website / "defects" / f"{entry.id}.html").read_text(encoding="utf-8")
        ).root
        cards = page.findall(".//article[@data-operation]")
        assert Counter(card.attrib["data-operation"] for card in cards) == Counter(
            r["operation"] for r in file_rows
        )
        links = {a.get("href") for a in page.iter("a")}
        assert "../corpus/base.vcf" in links
        assert f"../corpus/defects/{entry.id}-{entry.slug}.vcf" in links
        assert set(entry.sources) <= links


def test_diff_limits_and_line_ending_only_defects(website):
    def changes(defect):
        page = Page(
            (website / "defects" / f"{defect}.html").read_text(encoding="utf-8")
        ).root
        return page.find(".//*[@id='changes']")

    def listings(section):
        return ["".join(pre.itertext()).splitlines() for pre in section.iter("pre")]

    for entry in bundled_catalogue():
        before, after = listings(changes(entry.id))
        assert max(len(before), len(after)) <= 12
        assert before or after
    crlf = changes("VG008")
    before, after = listings(crlf)
    assert len(before) == len(after) == 12
    assert "CRLF" in after[0] and "LF" in before[0]
    omitted = len((CORPUS / "base.vcf").read_bytes().splitlines()) - 12
    assert str(omitted) in "".join(crlf.itertext())
    before, after = listings(changes("VG020"))
    assert len(before) == len(after) == 1 and before != after


def test_observed_markup_is_plain_text(tmp_path):
    directory = tmp_path / "results"
    shutil.copytree(RESULTS, directory)
    rows = observations()
    row = next(r for r in rows if r["defect_id"])
    diagnostic = "<script>printed by tool</script> & additional detail"
    row["stderr_tail"] = [
        diagnostic,
        r"2077-07-08: opened /tmp/site-input.vcf and C:\private\site-input.vcf",
    ]
    (directory / "observations.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8", newline="\n"
    )
    out = build(tmp_path / "site", directory)
    html = (out / "defects" / f"{row['defect_id']}.html").read_text(encoding="utf-8")
    page = Page(html).root
    assert page.find(".//script") is None
    assert diagnostic in "".join(page.itertext())
    assert "&lt;script&gt;" in html
    assert "2077-07-08" not in html
    assert (
        "/tmp/site-input.vcf" not in html and r"C:\private\site-input.vcf" not in html
    )
    assert "7 Nov 2026" not in html
