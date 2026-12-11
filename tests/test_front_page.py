"""Check the published page against the reviewer's copy and the raw project data."""

import json
import re
import tomllib

import pytest
from test_site import CORPUS, FIXABLE, ROOT, build, observations, page_at
from value_wording import VALUE_CHECKS, VALUE_FIXES

from vcf_gauntlet import LATEST_RELEASE
from vcf_gauntlet.cli import main
from vcf_gauntlet.usage import CHECK_VCF_COMMANDS


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    return build(tmp_path_factory.mktemp("front-page") / "site")


@pytest.fixture(scope="module")
def front(site):
    return page_at(site, "index.html").find(".//main")


def reviewed_wording(part):
    # Keep the approved wording independent of the page generator.
    return json.loads((ROOT / "tests/data/reviewed-wording.json").read_bytes())[part]


@pytest.fixture(scope="module")
def copy():
    return reviewed_wording("front-page")


@pytest.fixture(scope="module")
def checker():
    return reviewed_wording("checker")


@pytest.fixture(scope="module")
def fixer():
    return reviewed_wording("fixer")


def text(node):
    return "".join(node.itertext()).strip()


def catalogue_titles():
    titles = {}
    for path in (ROOT / "catalogue/defects").glob("*.toml"):
        entry = tomllib.loads(path.read_text(encoding="utf-8"))
        titles[entry["id"]] = entry["title"]
    return titles


def test_section_order_heading_lead_and_problem(site, front, copy, fixer):
    expected_sections = [
        ("check", "Check your own VCF"),
        ("fix", "Fix what can be fixed"),
        ("more", "More commands"),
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
    description = fixer["C4"][1].split(": ", 1)[1]
    assert head.find("meta[@name='description']").get("content") == description
    assert head.find("meta[@property='og:description']").get("content") == description
    assert (
        lead.tag == "p"
        and text(lead) == copy["A3"][0] + " " + fixer["C4"][0].split("with: ", 1)[1]
    )
    assert links.get("class") == "entry-links"
    assert [text(p) for p in front.findall("section[@id='problem']/p")] == copy["A5"]


def test_more_commands_match_guide_and_readme(front, site):
    wording = reviewed_wording("commands")
    section = front.find("section[@id='more']")
    heading, opening, cards = section
    assert heading.tag == "h2" and text(heading) == wording["heading"]
    assert opening.tag == "p" and text(opening) == wording["opening"]
    assert cards.get("class") == "use-list"

    guide = page_at(site, "use.html")
    examples = [
        "vcf-gauntlet check-many calls/*.vcf.gz --reference genome.fa --out gauntlet",
        "vcf-gauntlet explain --file error.log",
        "vcf-gauntlet rerun",
    ]
    bullets = []
    for card, item, example in zip(cards, wording["cards"], examples, strict=True):
        name, title, sentences = item["name"], item["title"], item["sentences"]
        assert card.tag == "article"
        assert [child.tag for child in card] == ["h3", "p", "pre", "a"]
        guide_section = guide.find(f".//section[@id='{name}']")
        assert card.findtext("h3") == guide_section.findtext("h2") == title
        assert text(card.find("p")) == f"The command {name} {sentences}"
        assert card.findtext("pre/code").splitlines() == [example]
        assert guide_section.findtext("pre/code").splitlines()[0] == example
        href = f"use.html#{name}"
        link = card.find("a")
        assert (text(link), link.get("href")) == (f"{name} in the guide", href)
        bullets.append(
            f"- `{name}` {sentences} [{title}](https://mrimis.github.io/vcf-gauntlet/{href})"
        )

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    _, body = readme.split(f"\n\n## {wording['heading']}\n\n")
    body, _ = body.split("\n\n## What it is for\n\n")
    assert body.split("\n\n") == [
        wording["opening"],
        "\n".join(["```sh", *examples, "```"]),
        "\n".join(bullets),
    ]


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


def test_uses_and_program(front, site, copy, checker, fixer):
    new, *cards = front.findall("section[@id='uses']//article")
    title, para, link, fix_link = new
    item = checker["C4"][11].split("Title: ", 1)[1]
    expected_title, remaining = item.split(". Text: ", 1)
    _, remaining = remaining.split(" Link: ", 1)
    expected_para = fixer["C4"][10].split("section of d: ", 1)[1]
    assert title.tag == "h3" and text(title) == expected_title
    assert para.tag == "p" and text(para) == expected_para
    assert (
        link.tag == "a"
        and link.get("href") == "#check"
        and text(link) == remaining.split('"')[1]
    )
    assert (
        fix_link.tag == "a"
        and fix_link.get("href") == "#fix"
        and text(fix_link) == "Fix what can be fixed"
    )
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
        checker["C4"][13].split(": ", 1)[1],
        reviewed_wording("commands")["program"],
        checker["C4"][16].split(": ", 1)[1],
    ]
    commands = program.findtext("pre/code")
    assert len(commands.splitlines()) == 3
    assert commands == page_at(site, "use.html").findtext(
        ".//section[h2='Get the corpus']/pre/code"
    )
    assert not list(program.iter("a"))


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
        *(tuple(entry.split(": ", 1)) for entry in copy["A11"]),
        (
            "Repair",
            "A command of another tool that was run on a test file and gave back the clean base.",
        ),
    ]


def repair_coverage_text():
    rows = [
        json.loads(line)
        for line in (ROOT / "results/repairs.jsonl").read_bytes().splitlines()
    ]
    left = set(catalogue_titles()) - FIXABLE
    repaired = {row["defect_id"] for row in rows if row["equals_base"]}
    return (
        f"For {len(left & repaired)} of the {len(left)} defects that the fixer leaves, the list of repairs holds "
        "a command of another tool that was run on the test file and gave back the clean file."
    )


def test_readme_purpose_and_links(copy, checker, fixer):
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    before, rest = readme.split("## Check your own VCF\n\n")
    check, rest = rest.split("## Fix what can be fixed\n\n")
    fix, rest = rest.split("## More commands\n\n")
    _, section = rest.split("## What it is for\n\n")
    (first_paragraph,) = copy["C1"]
    reviewed = checker["C3"]
    assert (
        before.split("\n\n")[2]
        == first_paragraph + " " + fixer["C3"][0].split("with: ", 1)[1]
    )
    assert before.endswith("](docs/overview.svg)\n\n")
    first, code, last = check.strip().split("\n\n")
    assert first == reviewed[2]
    install = CHECK_VCF_COMMANDS.splitlines()[0]
    assert install.endswith(f'@{LATEST_RELEASE}"')
    assert code.splitlines()[1:-1] == [install, *checker["C2"][4:6]]
    assert last == reviewed[4] + " [Usage guide](docs/USAGE.md)"
    first, code, last = fix.strip().split("\n\n")
    assert first == fixer["C3"][2]
    assert code.splitlines()[1:-1] == fixer["C2"][3:5]
    assert (
        last
        == fixer["C3"][4]
        + " "
        + repair_coverage_text()
        + " [Repairs with other tools](docs/REPAIRS.md) [Usage guide](docs/USAGE.md)"
    )
    body = section.split("\n## ", 1)[0].strip()
    link = r"\[([^\]]+)\]\(([^)]+)\)"
    hrefs = [href for _, href in re.findall(link, body)]
    base = "https://mrimis.github.io/vcf-gauntlet/"
    assert hrefs[2] in {base + "#defects", base + "index.html#defects"}
    assert hrefs == [
        "docs/USAGE.md",
        base + "messages.html",
        hrefs[2],
        "docs/CATALOGUE.md",
        "docs/USAGE.md",
    ]
    plain = re.sub(link, r"\1", body)
    actual = [re.sub(r"^\* ", "- ", line) for line in plain.splitlines() if line]
    expected = copy["C2"]
    assert actual == [
        *expected[:2],
        "- " + reviewed[6].removeprefix("New first item: "),
        *expected[2:-1],
        fixer["C3"][5].split("with: ", 1)[1],
    ]


def test_checker_in_guide_and_front_page(site, front, checker, capsys):
    guide = page_at(site, "use.html")
    section = guide.find(".//main/section")
    href = front.find("section[@id='check']/p/a[@href='use.html#check-your-own-vcf']")
    assert text(href) == "The whole report and all options"
    assert href.get("href") == f"use.html#{section.get('id')}"
    guide_text = checker["C2"].copy()
    guide_text[1] = reviewed_wording("install")["C1"][0]
    guide_text[3] = CHECK_VCF_COMMANDS.splitlines()[0]
    assert section.findtext("h2") == "Check your own VCF"
    browser_text = "You can run the check in your browser, with nothing to install."
    label = "Check your VCF in the browser"
    assert [text(p) for p in section.findall("p")] == [
        browser_text + " " + label,
        *(guide_text[i] for i in (0, 1, 7, 8, 9, 11, 12, 13)),
    ]
    assert section.find("p/a").get("href") == "check.html"
    commands, guide_report = [c.text for c in section.findall("pre/code")]
    assert commands == "\n".join(guide_text[3:6]) + "\n"
    case = CORPUS / "defects/VG015-positions-zero-based.vcf"
    assert main(["check", str(case), "--reference", str(CORPUS / "reference.fa")]) == 1
    fresh = capsys.readouterr().out
    assert guide_report == fresh
    markdown = (ROOT / "docs/USAGE.md").read_text(encoding="utf-8")
    first_section = markdown.split("## Check your own VCF\n\n", 1)[1].split("\n## ", 1)[
        0
    ]
    block = r"^```[^\n]*\n(.*?)^```$"
    assert re.findall(block, first_section, re.M | re.S) == [commands, fresh]
    md_prose = re.sub(block, "", first_section, flags=re.M | re.S)
    assert [line for line in md_prose.splitlines() if line] == [
        browser_text
        + " ["
        + label
        + "](https://mrimis.github.io/vcf-gauntlet/check.html)",
        *(guide_text[i] for i in (0, 1, 7, 8, 9, 11, 12, 13)),
    ]
    section = front.find("section[@id='check']")
    assert section.find("p/a").get("href") == "check.html"
    assert [child.tag for child in section] == [
        "h2",
        "p",
        "p",
        "pre",
        "p",
        "p",
        "pre",
        "p",
        "p",
    ]
    expected = checker["C4"]
    assert [text(p) for p in section.findall("p")[:-1]] == [
        browser_text + " " + label,
        expected[4].format(defects=len(catalogue_titles())),
        expected[6],
        expected[7],
        expected[9],
    ]
    command_node, excerpt = section.findall("pre/code")
    assert command_node.text == commands
    assert (excerpt.text or "").rstrip("\n") == fresh.split("\nNOT FOUND (", 1)[
        0
    ].rstrip("\n")
    assert fresh.startswith(excerpt.text)


def test_published_checks_use_reviewed_catalogue_text(site, checker):
    expected = dict(line.split(": ", 1) for line in checker["C1"]) | VALUE_CHECKS
    published = json.loads((site / "data/catalogue.json").read_bytes())
    assert {entry["id"]: entry["check"] for entry in published} == expected
    for defect, description in expected.items():
        page = page_at(site, f"defects/{defect}.html")
        assert (
            page.findtext(".//section[h2='What the checker looks for']/p")
            == description
        )


def test_fixer_in_guide_and_front_page(site, front, fixer, tmp_path, capsys):
    guide = page_at(site, "use.html")
    section = guide.find(".//section[h2='Fix what can be fixed']")
    definition = fixer["C2"]
    paragraphs = [definition[i] for i in (0, 1, 6, 8, 9, 11, 12, 13, 14)]
    paragraphs[2] += (
        " While it works, the fixer needs free space in the folder of the output, about three times the size of the unpacked VCF. If the fixer is killed, a hidden folder whose name starts with .vcf-gauntlet- can stay in that folder, and you can delete it."
    )
    paragraphs.insert(-1, repair_coverage_text() + " Repairs with other tools")
    assert [text(p) for p in section.findall("p")] == paragraphs
    assert section.findall("p")[-2].find("a").get("href") == "repairs.html"
    bgzf = section.findall("p")[2]
    assert (bgzf.text, text(bgzf.find("a")), bgzf.find("a").get("href")) == (
        "The output is plain text, or ",
        "BGZF",
        "https://www.htslib.org/doc/bgzip.html",
    )
    commands, shown_report = [c.text for c in section.findall("pre/code")]
    assert commands == "\n".join(definition[3:5]) + "\n"
    case = CORPUS / "defects/VG009-chrom-unprefixed-in-records.vcf"
    assert (
        main(
            [
                "fix",
                str(case),
                "--out",
                str(tmp_path / "fixed.vcf.gz"),
                "--reference",
                str(CORPUS / "reference.fa"),
            ]
        )
        == 0
    )
    fresh = capsys.readouterr().out
    assert shown_report == fresh

    titles = catalogue_titles()
    descriptions = dict(line.split(": ", 1) for line in fixer["C1"]) | VALUE_FIXES
    items = [
        f"{i} {titles[i]}: {descriptions[i]}"
        for i in sorted(titles, key=lambda value: int(value[2:]))
    ]
    assert [text(item) for item in section.findall("ul/li")] == items
    markdown = (ROOT / "docs/USAGE.md").read_text(encoding="utf-8")
    body = markdown.split("## Fix what can be fixed\n\n", 1)[1].split("\n## ", 1)[0]
    block = r"^```[^\n]*\n(.*?)^```$"
    assert re.findall(block, body, re.M | re.S) == [commands, fresh]
    md_paragraphs = paragraphs.copy()
    md_paragraphs[-2] = (
        repair_coverage_text() + " [Repairs with other tools](REPAIRS.md)"
    )
    md_paragraphs[2] = md_paragraphs[2].replace(
        "BGZF", "[BGZF](https://www.htslib.org/doc/bgzip.html)", 1
    )
    plain = re.sub(block, "", body, flags=re.M | re.S)
    assert [line for line in plain.splitlines() if line] == [
        *md_paragraphs,
        *("- " + item for item in items),
    ]

    preview = front.find("section[@id='fix']")
    assert [child.tag for child in preview] == [
        "h2",
        "p",
        "pre",
        "p",
        "pre",
        "p",
        "p",
        "p",
    ]
    copy = fixer["C4"]
    assert [text(p) for p in preview.findall("p")[:-1]] == [
        copy[4].format(fixable=len(FIXABLE), defects=len(titles)),
        copy[6],
        copy[8],
        repair_coverage_text() + " Repairs with other tools",
    ]
    assert preview.findall("p")[-2].find("a").get("href") == "repairs.html"
    href = preview.findall("p")[-1].find("a")
    assert (text(href), href.get("href")) == (
        "What the fixer does for each defect",
        "use.html#" + section.get("id"),
    )
    shown_commands, excerpt = [c.text for c in preview.findall("pre/code")]
    assert shown_commands == commands
    assert excerpt.rstrip("\n").splitlines()[-1].startswith("Verified: ")
    assert fresh.startswith(excerpt) and fresh[len(excerpt) :].lstrip("\n").startswith(
        "Cite: "
    )


def test_published_fixes_use_reviewed_catalogue_text(site, fixer):
    expected = dict(line.split(": ", 1) for line in fixer["C1"]) | VALUE_FIXES
    data = json.loads((site / "data/catalogue.json").read_bytes())
    assert {entry["id"]: entry["fix"] for entry in data} == expected
    for defect, fix in expected.items():
        main = page_at(site, f"defects/{defect}.html").find(".//main")
        checker = main.find("section[h2='What the checker looks for']")
        following = list(main)[list(main).index(checker) + 1]
        assert following.findtext("h2") == "What the fixer does"
        assert following.findtext("p") == fix
    guide = page_at(site, "use.html")
    row = next(
        r
        for r in guide.findall(".//dl[@id='catalogue-fields']/div")
        if r.findtext("dt/code") == "fix"
    )
    assert (
        row.findtext("dd")
        == "What the fixer does with the defect in a VCF supplied by the reader."
    )
