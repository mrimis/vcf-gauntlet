import json
import re
import shutil
import tomllib
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree.ElementTree import Element, SubElement

import pytest
from test_project_metadata import requires_release_preparation

from vcf_gauntlet import CITED_VERSION, CONCEPT_DOI, __version__
from vcf_gauntlet.catalogue import bundled_catalogue
from vcf_gauntlet.cli import main

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "corpus"
RESULTS = ROOT / "results"
# The eleven fixes defined in the published task.
FIXABLE = {
    "VG001",
    "VG002",
    "VG003",
    "VG004",
    "VG008",
    "VG009",
    "VG010",
    "VG012",
    "VG013",
    "VG019",
    "VG020",
}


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


def test_published_data_matches_source_results_toml_and_manifest(website):
    data = website / "data"
    assert {p.name for p in data.iterdir()} == {
        "catalogue.json",
        "observations.jsonl",
        "environment.json",
        "repairs.jsonl",
    }
    for name in ("observations.jsonl", "environment.json", "repairs.jsonl"):
        assert (data / name).read_bytes() == (RESULTS / name).read_bytes()
    raw = (data / "catalogue.json").read_bytes()
    records = json.loads(raw)
    assert raw == (json.dumps(records, indent=2, ensure_ascii=False) + "\n").encode(
        "utf-8"
    )
    keys = [
        "id",
        "slug",
        "title",
        "category",
        "summary",
        "check",
        "fix",
        "spec_validity",
        "needs_reference",
        "repairable",
        "added_in",
        "sources",
        "spec_note",
        "fixable",
        "path",
    ]
    entries = {}
    for toml in (ROOT / "catalogue" / "defects").glob("*.toml"):
        original = tomllib.loads(toml.read_text(encoding="utf-8"))
        original.setdefault("spec_note", None)
        entries[original["id"]] = original
    manifest = json.loads((CORPUS / "manifest.json").read_bytes())
    paths = {
        row["defect_id"]: row["path"]
        for row in manifest["files"]
        if row["defect_id"] is not None
    }
    assert set(paths) == set(entries)
    assert [record["id"] for record in records] == sorted(
        entries, key=lambda id_: int(id_[2:])
    )
    for record in records:
        defect_id = record["id"]
        assert list(record) == keys
        assert isinstance(record["fixable"], bool)
        assert record == {
            **entries[defect_id],
            "fixable": defect_id in FIXABLE,
            "path": paths[defect_id],
        }
        assert (website / "corpus" / record["path"]).is_file()


def test_older_site_can_upgrade_without_replacing_unrelated_data(website, tmp_path):
    old = tmp_path / "site"
    shutil.copytree(website, old)
    (old / "use.html").unlink()
    index = old / "index.html"
    index.write_bytes(index.read_bytes().replace(b'<a href="use.html">Use</a>', b""))
    shutil.rmtree(old / "data")
    (old / "data").mkdir()
    (old / "data/observations.jsonl").write_text("unrelated file", encoding="utf-8")
    original = snapshot(old)
    assert (
        main(
            [
                "site",
                "--results",
                str(RESULTS),
                "--corpus",
                str(CORPUS),
                "--out",
                str(old),
            ]
        )
        != 0
    )
    assert snapshot(old) == original
    shutil.rmtree(old / "data")
    assert snapshot(build(old)) == snapshot(website)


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
        website / n
        for n in (
            "index.html",
            "check.html",
            "operations.html",
            "about.html",
            "base.html",
            "use.html",
            "messages.html",
            "repairs.html",
        )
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
        assert root.find(".//img") is None
        assert len(ids[path]) == len(root.findall(".//*[@id]"))
        head = root.find(".//head")
        description = head.find("meta[@name='description']").attrib["content"]
        assert (
            description
            and head.find("meta[@property='og:description']").get("content")
            == description
        )
        assert head.find("meta[@property='og:title']").get("content") == head.findtext(
            "title"
        )
        assert head.find("meta[@property='og:type']").get("content")
        if path.name == "index.html":
            assert description == (
                "Small VCF test files with one known defect each, a record of what widely used "
                "tools did with them, and a checker and a fixer for your own VCF."
            )
        elif path.parent.name == "defects":
            assert description == next(
                e.summary for e in bundled_catalogue() if e.id == path.stem
            )
        footer = root.find(".//body")[-1]
        assert footer.tag == "footer"
        assert all(
            s in "".join(footer.itertext())
            for s in (__version__, "Code: MIT", "Data: CC BY 4.0")
        )
        assert {a.get("href") for a in footer.iter("a")} >= {
            "https://github.com/mrimis/vcf-gauntlet",
            ("../" if path.parent.name == "defects" else "") + "about.html#citation",
        }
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
        assert [name for name, _, _ in menu] == [
            "Overview",
            "Check",
            "Results",
            "Use",
            "Operations",
            "About",
        ]
        assert menu[1][1:] == (website / "check.html", "")
        assert menu[3][1:] == (website / "use.html", "")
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
        assert [int("".join(cell.itertext())) for cell in list(cells)[4:-1]] == expected
        page = Page(
            (website / "defects" / f"{entry.id}.html").read_text(encoding="utf-8")
        ).root
        cards = page.findall(".//article[@data-operation]")
        assert Counter(card.attrib["data-operation"] for card in cards) == Counter(
            r["operation"] for r in file_rows
        )
        links = {a.get("href") for a in page.iter("a")}
        assert "../base.html" in links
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
    row["steps"] = [
        {
            "args": ["example", "two words", "'literal'", "x&y", "{input}"],
            "stdout": "my file",
        }
    ]
    diagnostic = "<script>printed by tool</script> & additional detail"
    row["stderr_tail"] = [
        diagnostic,
        r"2077-07-08: opened /tmp/site-input.vcf and C:\private\site-input.vcf",
    ]
    (directory / "observations.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8", newline="\n"
    )
    out = build(tmp_path / "site", directory)
    assert (out / "data/observations.jsonl").read_bytes() == (
        directory / "observations.jsonl"
    ).read_bytes()
    html = (out / "defects" / f"{row['defect_id']}.html").read_text(encoding="utf-8")
    page = Page(html).root
    assert page.find(".//script") is None
    card = page.find(f".//article[@id='{row['operation']}']")
    assert (
        card.findtext("pre[@class='commands']/code")
        == r"""example 'two words' ''\''literal'\''' 'x&y' {input} > 'my file'"""
    )
    assert diagnostic in "".join(page.itertext())
    assert "&lt;script&gt;" in html
    assert row["stderr_tail"][1] in "".join(page.itertext())


def page_at(website, name):
    return Page((website / name).read_text(encoding="utf-8")).root


def test_observation_links_and_recorded_text(website):
    rows = observations()
    index = page_at(website, "index.html")
    operations = page_at(website, "operations.html")
    versions = {
        tr.findtext("th"): tr.findtext("td/code")
        for tr in index.findall(".//*[@id='versions']//tbody/tr")
    }
    assert versions == {r["tool"]: r["tool_version"] for r in rows}
    by_id = {entry.id: entry.title for entry in bundled_catalogue()}
    linked = set()
    for table in index.findall(".//table[@data-tool]"):
        tool = table.attrib["data-tool"]
        head = table.findall("./thead/tr/th")[2:]
        ops = [th.findtext("a") for th in head]
        assert set(ops) == {r["operation"] for r in rows if r["tool"] == tool}
        for th, op in zip(head, ops, strict=True):
            assert th.find("a").get("href") == "operations.html#" + op
            assert operations.findtext(f".//h3[@id='{op}']") == op
        for tr in table.findall("./tbody/tr"):
            name = tr.findtext("th/a")
            dest = "base.html" if name == "base.vcf" else f"defects/{name}.html"
            entry = tr.find("th/a")
            assert entry.get("href") == dest
            if name in by_id:
                assert entry.get("title") == by_id[name]
                assert entry.get("aria-label") == f"{name}: {by_id[name]}"
            for cell, op in zip(tr.findall("td")[1:], ops, strict=True):
                anchor = cell.find("a")
                assert anchor.get("href") == f"{dest}#{op}"
                assert "badge" in anchor.get("class").split()
                linked.add((name, op))
    assert linked == {(r["defect_id"] or "base.vcf", r["operation"]) for r in rows}

    for key in {r["defect_id"] for r in rows}:
        doc = page_at(website, f"defects/{key}.html" if key else "base.html")
        cards = {el.get("id"): el for el in doc.findall(".//article[@data-operation]")}
        selected = [r for r in rows if r["defect_id"] == key]
        assert set(cards) == {r["operation"] for r in selected}
        for r in selected:
            op = r["operation"]
            card = cards[op]
            assert card.get("data-operation") == op
            assert card.findtext("p[@class='version']") == r["tool_version"]
            parts = list(card)
            for label, field in (
                ("Stderr tail", "stderr_tail"),
                ("Report head", "report_head"),
            ):
                heading = next(
                    i for i, e in enumerate(parts) if e.tag == "h4" and e.text == label
                )
                shown = "".join(parts[heading + 1].itertext())
                assert shown == ("\n".join(r[field]) if r[field] else "None")
            commands = card.findtext("pre[@class='commands']/code").splitlines()
            if op == "bcftools-norm":
                assert commands == ["bcftools norm -f {reference} {input}"]
            elif op == "htslib-bgzip-tabix":
                assert commands[0] == "bgzip -c {input} > {workdir}/input.vcf.gz"


def test_observation_records_fact_matches_input_and_output(website):
    rows = observations()
    for filename in {r["file"] for r in rows}:
        selected = [r for r in rows if r["file"] == filename]
        defect = selected[0]["defect_id"]
        doc = page_at(website, f"defects/{defect}.html" if defect else "base.html")
        with (CORPUS / filename).open(encoding="utf-8") as source:
            count = sum(
                1 for line in source if line.strip() and not line.startswith("#")
            )
        for row in selected:
            card = doc.find(f".//article[@data-operation='{row['operation']}']")
            facts = card.findall("dl/div")
            counts = [f.findtext("dd") for f in facts if f.findtext("dt") == "Records"]
            if row["output"] == "none" or row["output_detail"].get("missing_output"):
                assert counts == []
            else:
                output = row["output_detail"]["record_count"]
                assert counts == [f"{count} in the input, {output} in the output"]
                assert [f.findtext("dt") for f in facts][-2:] == ["Warned", "Records"]


def test_vcfr_roundtrip_records_on_vg020(website):
    doc = page_at(website, "defects/VG020.html")
    card = doc.find(".//article[@data-operation='vcfr-roundtrip']")
    assert card is not None
    assert (
        card.findtext("dl/div[dt='Records']/dd") == "60 in the input, 59 in the output"
    )


def test_numbered_changes_match_each_source(website):
    base = (CORPUS / "base.vcf").read_bytes().splitlines(keepends=True)
    for entry in bundled_catalogue():
        changed = (
            (CORPUS / "defects" / f"{entry.id}-{entry.slug}.vcf")
            .read_bytes()
            .splitlines(keepends=True)
        )
        section = page_at(website, f"defects/{entry.id}.html").find(
            ".//*[@id='changes']"
        )
        panels = section.findall(".//pre/code")
        for panel, source in zip(panels, (base, changed), strict=True):
            rendered = "".join(panel.itertext()).splitlines()
            if rendered == ["No lines"]:
                assert (entry.id, source is base) in {
                    ("VG002", False),
                    ("VG011", False),
                    ("VG013", True),
                }
                continue
            assert 1 <= len(rendered) <= 12
            previous = 0
            for row in rendered:
                n, contents = row.split(" ", 1)
                number = int(n)
                assert previous < number <= len(source)
                previous = number
                raw = source[number - 1]
                expected = raw.decode("utf-8").rstrip("\r\n")
                if entry.id in {"VG008", "VG020"}:
                    ending = (
                        "CRLF"
                        if raw.endswith(b"\r\n")
                        else "LF"
                        if raw.endswith(b"\n")
                        else "no final LF"
                    )
                    expected += f" [{ending}]"
                assert contents == expected


def test_base_header_downloads_and_counts(website):
    doc = page_at(website, "base.html")
    lines = (CORPUS / "base.vcf").read_bytes().decode("utf-8").splitlines()
    header = [line for line in lines if line.startswith("#")]
    assert doc.findtext(".//*[@id='header']//code") == "\n".join(header)
    counts = {
        e.get("data-count"): int(e.text) for e in doc.findall(".//dd[@data-count]")
    }
    assert counts == {
        "records": len(lines) - len(header),
        "samples": len(header[-1].split("\t")) - 9,
        "contigs": sum(line.startswith("##contig=") for line in header),
    }
    downloads = {a.get("href") for a in doc.iter("a")}
    manifest = json.loads((CORPUS / "manifest.json").read_bytes())
    assert {
        "corpus/" + r["path"] for r in manifest["files"] if r["defect_id"] is None
    } <= downloads


def test_project_links_and_build_credit(website):
    index = page_at(website, "index.html")
    intro = index.find(".//div[@class='intro']")
    assert [(a.text, a.get("href")) for a in intro.iter("a")] == [
        ("Check a VCF in your browser", "check.html"),
        ("Check your own VCF", "#check"),
        ("Fix what can be fixed", "#fix"),
        ("Skip to the results", "#defects"),
        ("Words used on this site", "#words"),
        ("Source on GitHub", "https://github.com/mrimis/vcf-gauntlet"),
        ("How to cite", "about.html#citation"),
    ]
    about = page_at(website, "about.html")
    section = about.find(".//*[@id='how-built']")
    assert section.findtext("h2") == "How it was built"
    paragraph = (
        (ROOT / "README.md")
        .read_text(encoding="utf-8")
        .split("## How it was built\n", 1)[1]
        .strip()
        .split("\n\n", 1)[0]
    )
    assert "".join(section.find("p").itertext()) == paragraph


def test_concept_doi_in_citation_metadata_readme_and_site(website):
    cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    (doi,) = re.findall(r"^doi: (.+)$", cff, re.MULTILINE)
    assert doi.strip('"') == CONCEPT_DOI
    url = f"https://doi.org/{CONCEPT_DOI}"
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    cite = readme.split("## How to cite\n", 1)[1].split("\n## ", 1)[0]
    assert url in cite
    about = page_at(website, "about.html").find(".//section[@id='citation']")
    paragraphs = ["".join(p.itertext()) for p in about.findall("p")]
    assert f"Version {CITED_VERSION}." in paragraphs[0]
    if ".dev" in __version__:
        assert paragraphs[1] == (
            f"This site is built from development version {__version__}. "
            f"It holds the work since release {CITED_VERSION}."
        )
    else:
        assert all("built from development version" not in text for text in paragraphs)
    assert any(a.get("href") == url and a.text == url for a in about.iter("a"))


def test_index_picture_precedes_the_summary(website):
    page = page_at(website, "index.html")
    main = page.find(".//main")
    reading = main.find("section[@id='reading']")
    figure = reading.find("figure")
    assert list(main).index(reading) < list(main).index(
        main.find("section[@id='defects']")
    )
    assert figure.findtext("figcaption") == "The tables below hold the same data."
    container = figure.find("div")
    assert container.get("tabindex") is None and container.get("role") is None
    svgs = container.findall("svg")
    assert len(svgs) == 2
    editions = set()
    for svg in svgs:
        classes = svg.get("class").split()
        assert "result-overview" in classes
        (edition,) = set(classes) & {"overview-compact", "overview-wide"}
        editions.add(edition)
        assert svg.get("role") == "img"
        for attr, tag in (("aria-labelledby", "title"), ("aria-describedby", "desc")):
            label = svg.find(tag)
            assert label.text and label.get("id") == svg.get(attr)
    assert editions == {"overview-compact", "overview-wide"}
    css = (website / "style.css").read_text(encoding="utf-8")
    media_rule = re.search(
        r"@media\s*\(\s*min-width\s*:\s*74rem\s*\)\s*\{((?:[^{}]|\{[^{}]*\})*)\}", css
    )
    assert media_rule
    narrow, wide = css[: media_rule.start()], media_rule[1]

    def display(styles, selector):
        return re.search(
            rf"\.{selector}\s*\{{[^{{}}]*\bdisplay:\s*(\w+)", styles
        ).group(1)

    assert display(narrow, "result-overview") == "block"
    assert display(narrow, "overview-wide") == "none"
    assert display(wide, "overview-compact") == "none"
    assert display(wide, "overview-wide") == "block"


def test_message_page_upgrade_preserves_an_unrelated_file(website, tmp_path):
    site = tmp_path / "old"
    shutil.copytree(website, site)
    index = site / "index.html"
    link = b'<a href="messages.html">Find by message</a>'
    assert link in index.read_bytes()
    index.write_bytes(index.read_bytes().replace(link, b""))
    message = site / "messages.html"
    message.write_bytes(b"unrelated notes")
    previous = snapshot(site)
    assert (
        main(
            [
                "site",
                "--results",
                str(RESULTS),
                "--corpus",
                str(CORPUS),
                "--out",
                str(site),
            ]
        )
        != 0
    )
    assert snapshot(site) == previous
    message.unlink()
    assert snapshot(build(site)) == snapshot(website)


@requires_release_preparation
def test_release_notes_link_to_generated_pages(website):
    notes = (ROOT / "docs" / "releases" / f"{__version__}.md").read_text(
        encoding="utf-8"
    )
    urls = [urlsplit(value) for value in re.findall(r"https?://[^\s)]+", notes)]
    paths = [url.path for url in urls if url.hostname == "mrimis.github.io"]
    assert paths
    for path in paths:
        assert path.startswith("/vcf-gauntlet/")
        page = website / (path.removeprefix("/vcf-gauntlet/") or "index.html")
        assert page.suffix == ".html" and page.is_file(), path
