"""Reviewed text and data-backed examples for the public front page."""

from html import escape

from .catalogue import FIXABLE_IDS, Defect
from .overview import GROUP_SWATCHES, render_overview
from .results import GROUP_COUNT_LABELS, GROUP_TITLES, Counts, Results
from .usage import (
    CHECK_VCF_COMMANDS,
    COMMAND_EXAMPLES,
    FIX_VCF_COMMANDS,
    GET_CORPUS_COMMANDS,
)

TITLE = "Small VCF files with known defects, and what real tools do with them"
DESCRIPTION = "Small VCF test files with one known defect each, a record of what widely used tools did with them, and a checker and a fixer for your own VCF."
LEAD = (
    "A VCF file lists the genetic variants found in a group of samples. "
    "On its way from the sequencer to a result, the file passes through many programs. "
    "vcf-gauntlet is a set of small test files, each with one known defect, together "
    "with a record of what widely used tools did with each one. "
    "Its checker looks for the same defects in your own VCF, and its fixer repairs the ones that it safely can."
)

_EXAMPLES = {
    "VG001": "The file names its chromosomes 1, 2 and X. The reference genome names them chr1, chr2 and chrX. Both ways of naming are in common use.",
    "VG015": "Every variant on one chromosome is written one position too early. This can happen when positions are copied from a format that counts from zero.",
    "VG008": "The file was saved by a program that ends lines the Windows way. Every line carries one extra character that cannot be seen.",
}
_GROUP_TEXT = {
    "nonzero": "The command stopped and reported an error.",
    "same": "The command finished. Its output holds the same records and contig lines as the file it was given.",
    "base": "The command finished. Its output holds the same records and contig lines as the clean file.",
    "other": "The command finished. Its output matches neither of the two.",
    "none": "The command finished and wrote no VCF. Validators and indexers are of this kind.",
}
_WORDS = {
    "VCF": "Variant Call Format. A text file with one line per variant and one column per sample.",
    "Variant": "A place where the DNA of a sample differs from the reference genome.",
    "Reference genome": "The agreed standard sequence that samples are compared with.",
    "Contig": "A named sequence in the reference. In most files a contig is a chromosome, such as chr1.",
    "Header": "The lines at the top of a VCF that start with #. They describe the rest of the file.",
    "Record": "One line of a VCF below the header. It describes one variant.",
    "REF and ALT": "The reference base or bases at a variant, and the alternative found in the samples.",
    "Genotype": "What one sample carries at a variant. 0/1 means one reference copy and one alternative copy.",
    "Indel": "An insertion or a deletion of bases.",
    "Multi-allelic site": "A variant with more than one alternative.",
    "INFO": "A column that holds extra facts about a variant, such as read depth.",
    "Tool and operation": "A tool is a program, such as bcftools. An operation is one command of a tool, such as bcftools sort.",
    "Exit status": "The number that a command returns when it ends. Zero means that it reported success.",
    "Clean base": "The test file without any defect.",
    "Defect": "One deliberate change to the clean base.",
    "Repair": "A command of another tool that was run on a test file and gave back the clean base.",
}


def _examples(matrix: Results, summary: list[tuple[Defect, Counts]]) -> str:
    files = {defect: file for file, defect in matrix.files.items()}
    examples = {entry.id: (entry.title, counts) for entry, counts in summary}
    blocks = []
    for defect, description in _EXAMPLES.items():
        if defect not in examples:
            raise ValueError(f"Missing front-page example {defect}")
        title, counts = examples[defect]
        page = f"defects/{defect}.html"
        numbers = "".join(
            f"<div><dt>{label}</dt><dd>{count}</dd></div>"
            for label, count in zip(GROUP_COUNT_LABELS, counts, strict=True)
        )
        message = ""
        if defect in {"VG001", "VG015"}:
            op = "bcftools-norm"
            row = matrix.rows.get((files[defect], op))
            if not row or not row["stderr_tail"]:
                raise ValueError(f"No retained stderr line for {op} on {defect}")
            message = (
                f'<p>One recorded message, from <a href="{page}#{op}">{op}</a></p>'
                f"<pre><code>{escape(row['stderr_tail'][0])}</code></pre>"
            )
        blocks.append(
            f'<article data-example="{defect}"><h3><a href="{page}">{defect} · {escape(title)}</a></h3>'
            f'<p>{description}</p><dl class="example-counts">{numbers}</dl>{message}</article>'
        )
    return (
        '<section id="examples"><h2>Three examples from the record</h2>'
        f"<p>Each example is one defect file. The numbers count the {len(matrix.operation_tools)} commands that were run on it.</p>"
        '<div class="example-list">' + "".join(blocks) + "</div></section>"
    )


def _more_commands() -> str:
    descriptions = {
        "check-many": "checks every VCF file that you name and writes one table, with a row for each file and a column for each defect. It also writes a table for MultiQC.",
        "explain": "takes an error message of a tool and looks it up in the lines that the tools printed for the test files. It names the test files that gave the same message.",
        "rerun": "runs the recorded commands again with the tools on your computer and compares every run with the record.",
    }
    cards = []
    for name, description in descriptions.items():
        title, command = COMMAND_EXAMPLES[name]
        cards.append(
            f"<article><h3>{escape(title)}</h3><p>The command {name} {description}</p>"
            f"<pre><code>{escape(command)}</code></pre>"
            f'<a href="use.html#{name}">{name} in the guide</a></article>'
        )
    return (
        '<section id="more"><h2>More commands</h2>'
        '<p>These commands come with the same install.</p><div class="use-list">'
        + "".join(cards)
        + "</div></section>"
    )


def render_introduction(
    matrix: Results,
    summary: list[tuple[Defect, Counts]],
    base_counts: dict[str, int],
    report: str,
    fix_report: str,
    repair_coverage: str,
) -> str:
    names = [escape(name) for name in sorted(matrix.versions)]
    tool_names = (
        f"{', '.join(names[:-1])} and {names[-1]}" if len(names) > 1 else names[0]
    )
    excerpt = report.split("\nNOT FOUND (", 1)[0]
    fix_excerpt = fix_report.split("\nCite: ", 1)[0] + "\n"
    fixable = sum(entry.id in FIXABLE_IDS for entry, _ in summary)
    return f"""<section id="check"><h2>Check your own VCF</h2>
<p>You can run the check in your browser, with nothing to install. <a href="check.html">Check your VCF in the browser</a></p>
<p>Give the checker your VCF file. It looks for the {len(summary)} defects of the catalogue. For each one that it finds, it shows what it saw in your file and what the recorded commands did with the test file that has the same defect.</p>
<pre><code>{escape(CHECK_VCF_COMMANDS)}</code></pre>
<p>The command reads the file on your computer and sends nothing anywhere. Some checks need the reference genome that the file was made with.</p>
<p>A report starts like this. It is the real report for the test file VG015 with the reference of the corpus.</p>
<pre><code>{escape(excerpt)}</code></pre>
<p>The check covers the defects of the catalogue and nothing else. A file without a finding can still have other problems. The tool results belong to the test files of the corpus. They are not a forecast for your file.</p>
<p><a href="use.html#check-your-own-vcf">The whole report and all options</a></p></section>
<section id="fix"><h2>Fix what can be fixed</h2>
<p>The fixer writes a repaired copy of your file. Your own file stays as it is. It repairs {fixable} of the {len(summary)} defects: the ones that it can repair without changing a position, an allele or a genotype. It names the others and leaves them alone.</p>
<pre><code>{escape(FIX_VCF_COMMANDS)}</code></pre>
<p>Here is the real report for the test file VG009 with the reference of the corpus.</p>
<pre><code>{escape(fix_excerpt)}</code></pre>
<p>After a fix the fixer reads its output back and compares it with the input, record by record. If the two differ in more than the fixes, it writes nothing.</p>
<p>{escape(repair_coverage)} <a href="repairs.html">Repairs with other tools</a></p>
<p><a href="use.html#fix-what-can-be-fixed">What the fixer does for each defect</a></p></section>
{_more_commands()}
<section id="problem"><h2>The problem</h2>
<p>Two VCF files can both look fine and still differ in small ways. One names a chromosome 1 and the other names it chr1. One counts positions from zero. One was saved by a Windows program.</p>
<p>When such a file reaches the next program, the program may stop with an error. It may repair the file. Or it may finish and pass the problem on.</p>
<p>The last case is the hardest to notice, because the run looks like a success. Files change hands often: from a sequencing centre to a lab, between two cohorts that are merged, or on the way to a collaborator.</p></section>
<section id="what"><h2>What vcf-gauntlet is</h2>
<p>vcf-gauntlet works like a set of control samples. In the lab, an assay is first run on samples with a known answer. These files are samples with a known answer for software that reads VCF.</p>
<ul><li>One clean file. It is a small, made-up VCF with {base_counts["records"]} variant records for {base_counts["samples"]} samples. It holds no human data.</li>
<li>{len(summary)} defect files. Each is the clean file with one deliberate change, such as a record written twice, positions that are off by one or chromosome names without chr.</li>
<li>A record of {len(matrix.rows)} runs. {len(matrix.operation_tools)} commands from {len(names)} tools were run on every file. Each run records whether the command stopped with an error and whether its output still matched the file it was given or the clean file. The tools are {tool_names}.</li></ul>
<p>Each result describes one command on one file with one version of a tool. It is an observation and not a verdict on the tool.</p></section>
{_examples(matrix, summary)}
<section id="uses"><h2>What you can do with it</h2><div class="use-list">
<article><h3>You have a VCF file</h3><p>Run the checker on it. It names the known defects in your file and shows what the recorded commands did with the test file that has the same defect. Then run the fixer. It repairs what it safely can.</p><a href="#check">Check your own VCF</a> <a href="#fix">Fix what can be fixed</a></article>
<article><h3>You got an error message</h3><p>Open the message index and search the page for a few words of your message. Each entry links to the files and commands that printed it.</p><a href="messages.html">Find by message</a></article>
<article><h3>You want to understand one defect</h3><p>Pick a defect in the summary below. Its page shows the changed lines next to the clean ones and what every command did with the file.</p><a href="#defects">Defect summary</a></article>
<article><h3>You pass files to other people</h3><p>Read the list of defects as a checklist before a file goes to a collaborator, a core facility or an analysis service.</p><a href="#defects">Defect summary</a></article>
<article><h3>You write or run a pipeline</h3><p>Download the files and run your own tool on each one. The guide has ready examples for pytest, the shell and GitHub Actions.</p><a href="use.html">Use the corpus</a></article>
</div></section>
<section id="program"><h2>Is this a program?</h2>
<p>Partly. vcf-gauntlet is a set of files and a record of results, and it comes with one small program.</p>
<p>The program checks your own VCF for the defects of the catalogue, one file or many files in one run. It writes a repaired copy of your VCF where a repair changes no position, allele or genotype. It looks up an error message of a tool in the recorded lines, and it runs the recorded commands again with the tools on your computer. It also rebuilds the test files on your computer and checks that they match the published ones byte for byte. It needs Python 3.11 or newer and Git.</p>
<pre><code>{escape(GET_CORPUS_COMMANDS)}</code></pre>
<p>The program looks at the format of a file. It does not judge variants or samples.</p></section>"""


def render_reading(matrix: Results, entries: tuple[Defect, ...]) -> str:
    groups = []
    for key, name in GROUP_TITLES.items():
        mark, tone = GROUP_SWATCHES[key]
        groups.append(
            f'<div><dt><span class="badge group-mark" style="background-color:var(--{tone})">{mark}</span> {name}</dt>'
            f"<dd>{_GROUP_TEXT[key]}</dd></div>"
        )
    return f"""<section id="reading"><h2>How to read the results</h2>
<p>Each cell in the picture and in the tables is one run: one command on one file. Every run falls into one of five groups.</p>
<dl class="reading-groups">{"".join(groups)}</dl>
<p>The comparison looks at the variant records and the contig lines. It does not look at the other header lines.</p>
<figure class="overview-figure"><div class="overview-box">
{render_overview(matrix, entries, inline=True)}
{render_overview(matrix, entries, inline=True, compact=True)}</div>
<figcaption>The tables below hold the same data.</figcaption></figure></section>"""


def render_words() -> str:
    definitions = "".join(
        f"<div><dt>{term}</dt><dd>{meaning}</dd></div>"
        for term, meaning in _WORDS.items()
    )
    return (
        '<section id="words"><h2>Words used on this site</h2>'
        f'<dl class="field-list">{definitions}</dl></section>'
    )
