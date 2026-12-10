"""Check the published page against the reviewer's copy and the raw project data."""

import re
import tomllib

import pytest
from test_site import CORPUS, ROOT, build, observations, page_at


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    return build(tmp_path_factory.mktemp("front-page") / "site")


@pytest.fixture(scope="module")
def front(site):
    return page_at(site, "index.html").find(".//main")


@pytest.fixture(scope="module")
def copy():
    # The archived prompt provides the independent, approved wording.
    prompt = (ROOT / "docs/prompts/task-13.md").read_text(encoding="utf-8")
    return {
        block.split(".", 1)[0]: block.splitlines()[1:]
        for block in prompt.split("\n\n")
        if re.match(r"^[AC]\d+\.", block)
    }


def text(node):
    return "".join(node.itertext()).strip()


def catalogue_titles():
    titles = {}
    for path in (ROOT / "catalogue/defects").glob("*.toml"):
        entry = tomllib.loads(path.read_text(encoding="utf-8"))
        titles[entry["id"]] = entry["title"]
    return titles


def test_section_order_heading_lead_and_problem(site, front, copy):
    expected_sections = [
        ("problem", "The problem"),
        ("what", "What vcf-gauntlet is"),
        ("examples", "Three examples from the record"),
        ("uses", "What you can do with it"),
        ("program", "Is this a program?"),
        ("reading", "How to read the results"),
        ("defects", "Defect summary"),
        ("results", "Results by tool"),
        ("legend", "Legend"),
        ("versions", "Tool versions"),
        ("words", "Words used on this site"),
    ]
    intro, counts, *sections = list(front)
    assert counts.get("id") == "counts"
    assert [(s.get("id"), s.findtext("h2")) for s in sections] == expected_sections
    heading, lead, links = list(intro)
    head = page_at(site, "index.html").find(".//head")
    assert (
        heading.tag == "h1" and text(heading) == head.findtext("title") == copy["A2"][1]
    )
    assert head.find("meta[@name='description']").get("content") == copy["A2"][3]
    assert lead.tag == "p" and [text(lead)] == copy["A3"]
    assert links.get("class") == "entry-links"
    assert [text(p) for p in sections[0].findall("p")] == copy["A5"]


def test_what_the_files_contain(front, copy):
    section = front.find("section[@id='what']")
    base = (CORPUS / "base.vcf").read_text(encoding="utf-8").splitlines()
    columns = next(line for line in base if line.startswith("#CHROM\t")).split("\t")
    rows = observations()
    tools = sorted({r["tool"] for r in rows})
    numbers = {
        "records": sum(not line.startswith("#") for line in base),
        "samples": len(columns[columns.index("FORMAT") + 1 :]),
        "defects": len(catalogue_titles()),
        "operations": len({r["operation"] for r in rows}),
        "observations": len(rows),
        "tools": len(tools),
        "tool names": ", ".join(tools[:-1]) + " and " + tools[-1],
    }
    lines = copy["A6"]
    heading, opening, listing, closing = list(section)
    assert heading.tag == "h2" and text(opening) == lines[0]
    assert [text(li) for li in listing.findall("li")] == [
        line.format_map(numbers) for line in lines[2:5]
    ]
    assert text(closing) == lines[lines.index("Then one paragraph:") + 1]


def test_three_examples_match_retained_messages_and_counts(front, copy):
    rows = observations()
    titles = catalogue_titles()
    lines = copy["A7"]
    section = front.find("section[@id='examples']")
    assert section.findtext("p") == lines[0].format(
        operations=len({r["operation"] for r in rows})
    )
    cards = section.findall(".//article")
    for card, defect in zip(cards, ("VG001", "VG015", "VG008"), strict=True):
        parts = ["h3", "p", "dl"]
        if defect != "VG008":
            parts.extend(["p", "pre"])
        assert [child.tag for child in card] == parts
        link = card.find("h3/a")
        assert link.get("href") == f"defects/{defect}.html"
        assert text(link).startswith(defect + " ") and text(link).endswith(
            titles[defect]
        )
        assert card.findtext("p") == lines[lines.index(f"Sentences for {defect}:") + 1]
        labels = (
            "Stopped with an error",
            "Finished, same as the file it was given",
            "Finished, same as the clean file",
            "Finished, other output",
            "Finished, no VCF written",
        )
        counts = [0] * len(labels)
        for row in rows:
            if row["defect_id"] != defect:
                continue
            if row["status"] != "exit0":
                index = 0
            else:
                index = {"equals_input": 1, "equals_base": 2, "none": 4}.get(
                    row["output"], 3
                )
            counts[index] += 1
        shown = [
            (group.findtext("dt"), int(group.findtext("dd")))
            for group in card.findall("dl/div")
        ]
        assert shown == list(zip(labels, counts, strict=True))
        if defect != "VG008":
            message_link = card.find("p/a")
            assert message_link.text == "bcftools-norm"
            assert message_link.get("href") == f"defects/{defect}.html#bcftools-norm"
            assert (
                text(card.findall("p")[1]) == "One recorded message, from bcftools-norm"
            )
            observation = next(
                r
                for r in rows
                if r["defect_id"] == defect and r["operation"] == "bcftools-norm"
            )
            assert card.findtext("pre/code") == observation["stderr_tail"][0]


def test_uses_and_program(front, site, copy):
    cards = front.findall("section[@id='uses']//article")
    hrefs = ["messages.html", "#defects", "#defects", "use.html"]
    lines = copy["A8"]
    for i, (card, href) in enumerate(zip(cards, hrefs, strict=True)):
        title, para, link = list(card)
        assert title.tag == "h3" and text(title) == lines[3 * i].removeprefix("Title: ")
        assert para.tag == "p" and text(para) == lines[3 * i + 1].removeprefix("Text: ")
        assert link.tag == "a" and link.get("href") == href
        assert text(link) == lines[3 * i + 2].split('"')[1]
    program = front.find("section[@id='program']")
    assert [child.tag for child in program] == ["h2", "p", "p", "pre", "p"]
    assert [text(p) for p in program.findall("p")] == [
        *copy["A9"][:2],
        copy["A9"][-1] + " Roadmap",
    ]
    commands = program.findtext("pre/code")
    assert len(commands.splitlines()) == 3
    assert commands == page_at(site, "use.html").findtext(".//main//pre/code")
    (roadmap,) = program.iter("a")
    assert text(roadmap) == "Roadmap"
    assert (
        roadmap.get("href")
        == "https://github.com/mrimis/vcf-gauntlet/blob/main/docs/ROADMAP.md"
    )


def test_reading_groups_glossary_and_picture(front, copy):
    reading = front.find("section[@id='reading']")
    lines = copy["A10"]
    assert [text(p) for p in reading.findall("p")] == [lines[0], lines[-2]]
    rows = reading.findall("dl/div")
    group_copy = [line.split(": ", 1) for line in lines[2:7]]
    for svg in reading.findall(".//svg"):
        swatches = svg.findall(".//g[@data-legend-group]")
        for row, (name, definition), swatch in zip(
            rows, group_copy, swatches, strict=True
        ):
            mark = row.find("dt/span")
            letter, svg_name = [text(t) for t in swatch.findall("text")]
            fill = swatch.find("rect").get("fill")
            assert text(mark) == letter
            assert f"background-color:{fill}" in mark.get("style").replace(" ", "")
            assert text(row.find("dt")) == f"{letter} {name}"
            assert svg_name == name and row.findtext("dd") == definition
    terms = front.findall("section[@id='words']/dl/div")
    assert [(t.findtext("dt"), t.findtext("dd")) for t in terms] == [
        tuple(entry.split(": ", 1)) for entry in copy["A11"]
    ]


def test_readme_purpose_and_links(copy):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    before, section = readme.split("## What it is for\n\n")
    (first_paragraph,) = copy["C1"]
    assert before.split("\n\n")[2] == first_paragraph
    assert before.endswith("](docs/overview.svg)\n\n")
    body = section.split("\n## ", 1)[0].strip()
    link = r"\[([^\]]+)\]\(([^)]+)\)"
    hrefs = [href for _, href in re.findall(link, body)]
    base = "https://mrimis.github.io/vcf-gauntlet/"
    assert hrefs[1] in {base + "#defects", base + "index.html#defects"}
    assert hrefs == [
        base + "messages.html",
        hrefs[1],
        "docs/CATALOGUE.md",
        "docs/USAGE.md",
        "docs/ROADMAP.md",
    ]
    assert body.endswith("[Roadmap](docs/ROADMAP.md)")
    plain = re.sub(link, r"\1", body)
    actual = [re.sub(r"^\* ", "- ", line) for line in plain.splitlines() if line]
    expected = copy["C2"]
    assert actual == [*expected[:-1], expected[-1] + " Roadmap"]
