"""Generate both editions of the adoption guide from the same text and examples."""

import re
from html import escape
from pathlib import Path

from . import (
    CITATION_AUTHOR,
    CITATION_TITLE,
    CITED_VERSION,
    CONCEPT_DOI,
    LATEST_RELEASE,
)
from .catalogue import bundled_catalogue
from .check_many import example_many_report
from .check_report import example_report
from .explain import explain, render_report
from .fixer import example_fix_report
from .repair_pages import coverage
from .repair_results import bundled_results_directory, load_repairs
from .results import load_results

_SITE = "https://mrimis.github.io/vcf-gauntlet/"
_REPO = "https://github.com/mrimis/vcf-gauntlet"

CHECK_VCF_COMMANDS = (
    f'python -m pip install "vcf-gauntlet @ git+{_REPO}@{LATEST_RELEASE}"\n'
    "vcf-gauntlet check my.vcf.gz\n"
    "vcf-gauntlet check my.vcf.gz --reference genome.fa\n"
)
FIX_VCF_COMMANDS = (
    "vcf-gauntlet fix my.vcf.gz --out fixed.vcf.gz\n"
    "vcf-gauntlet fix my.vcf.gz --out fixed.vcf.gz --reference genome.fa\n"
)
EXAMPLE_MESSAGE = (
    "Reference allele mismatch at chr17:43044295 .. REF_SEQ:'G' vs VCF:'A'"
)
GET_CORPUS_COMMANDS = (
    f'python -m pip install "vcf-gauntlet @ git+{_REPO}@{LATEST_RELEASE}"\n'
    "vcf-gauntlet build --out corpus\nvcf-gauntlet verify corpus\n"
)
# The front page shares these section headings and first command lines.
COMMAND_EXAMPLES = {
    "check-many": (
        "Check many files",
        "vcf-gauntlet check-many calls/*.vcf.gz --reference genome.fa --out gauntlet",
    ),
    "explain": ("Look up an error message", "vcf-gauntlet explain --file error.log"),
    "rerun": ("Run the recorded commands with your own tools", "vcf-gauntlet rerun"),
}

MANIFEST_FIELDS = {
    "generator_version": "Version of the generator that built the corpus.",
    "seed": "Seed used to generate this copy.",
    "files": "List of generated payloads, one entry per file.",
    "files[].path": "Path to the payload relative to the corpus folder.",
    "files[].sha256": "SHA-256 digest of the complete file bytes.",
    "files[].size": "Size of the file in bytes.",
    "files[].defect_id": "Catalogue ID for a defect file, or null for a base or support file.",
}

CATALOGUE_FIELDS = {
    "id": "Permanent identifier for the condition.",
    "slug": "Short name used with the ID in the filename.",
    "title": "Name of the defect as shown in the catalogue.",
    "category": "Group of compatibility conditions to which the defect belongs.",
    "summary": "Rule used to change the clean base.",
    "check": "What the checker looks for in a VCF supplied by the reader.",
    "fix": "What the fixer does with the defect in a VCF supplied by the reader.",
    "fixable": "Whether the fixer has a repair for this defect.",
    "spec_validity": "Whether the VCF on its own is valid, invalid or of unknown validity under VCF 4.2.",
    "needs_reference": "Whether evaluating the condition requires the paired reference.",
    "repairable": "Whether the clean base can be recovered exactly from the defect file and reference, recorded as yes, no or unknown.",
    "added_in": "Release series in which the entry was added.",
    "sources": "URLs supporting the entry’s statements about the specification.",
    "spec_note": "Optional explanation of the validity assessment.",
    "path": "Path to the defect VCF relative to the corpus folder.",
}

OBSERVATION_FIELDS = {
    "operation": "ID of the operation that ran.",
    "tool": "Name of the tool configured for the operation.",
    "tool_version": "Version line selected from the version command’s combined stdout and stderr.",
    "file": "Path of the input VCF relative to the corpus folder.",
    "defect_id": "Catalogue ID for the input, or null for the clean base.",
    "input_sha256": "SHA-256 digest of the input VCF bytes.",
    "steps": "Configured command steps in execution order, with placeholders as written.",
    "steps[].args": "List of arguments for one command, starting with the executable.",
    "steps[].stdout": "Optional destination for that step’s standard output.",
    "status": "How the operation ended, recorded as exit0, nonzero, signal or timeout.",
    "exit_code": "Exit code of the last step run, a negative signal number for a signal, or null for a timeout.",
    "failed_step": "Number of the first unsuccessful step, counting from one, or null when all steps succeeded.",
    "output": "Comparison of a produced VCF with the input, clean base or clean run, or none for an operation without a VCF result.",
    "output_detail": "Details of the VCF comparison, or null when no comparison applies.",
    "output_detail.record_count": "Number of records in the output VCF.",
    "output_detail.records_vs_input": "Comparison of the ordered output records with the input records.",
    "output_detail.records_vs_base": "Comparison of the ordered output records with the clean base records.",
    "output_detail.records_vs_clean_run": "Comparison with records from this operation on the clean base, or null if unavailable.",
    "output_detail.contigs_vs_input": "Whether the ordered contig IDs and lengths match the input.",
    "output_detail.contigs_vs_base": "Whether the ordered contig IDs and lengths match the clean base.",
    "output_detail.contigs_vs_clean_run": "Whether the ordered contig IDs and lengths match the clean run, or null if unavailable.",
    "output_detail.comparison_sha256": "SHA-256 digest of the output’s ordered contig IDs, lengths and raw record lines.",
    "warned": "Whether any retained stderr or report line matched the operation’s warning pattern.",
    "stderr_tail": "Last three retained stderr lines, or fewer if fewer were retained.",
    "report_head": "First three retained report lines, or fewer if fewer were retained.",
}


REPAIR_FIELDS = {
    "repair": "ID of the repair in the repairs file.",
    "title": "Title of the repair as recorded.",
    "tool": "Name of the tool configured for the repair.",
    **{
        field: OBSERVATION_FIELDS[field]
        for field in (
            "tool_version",
            "file",
            "defect_id",
            "input_sha256",
            "steps",
            "steps[].args",
            "steps[].stdout",
        )
    },
    "status": "How the repair ended, recorded as exit0, nonzero, signal or timeout.",
    "exit_code": OBSERVATION_FIELDS["exit_code"],
    "failed_step": OBSERVATION_FIELDS["failed_step"],
    "output_detail": "Comparison with the clean base, or null when the repair gave no output.",
    "output_detail.record_count": OBSERVATION_FIELDS["output_detail.record_count"],
    "output_detail.records_vs_base": "Whether the ordered records are identical to, equivalent to, or different from the clean base records.",
    "output_detail.contigs_vs_base": OBSERVATION_FIELDS[
        "output_detail.contigs_vs_base"
    ],
    "output_detail.final_newline": "Whether the output ends with a line feed.",
    "output_detail.identical_to_base": "Whether the output equals the clean base byte for byte.",
    "equals_base": "Whether the repair exited zero and its output has identical or equivalent records, matching ordered contig IDs and lengths, and a final line feed.",
    "stderr_tail": OBSERVATION_FIELDS["stderr_tail"],
}

REPAIR_ENVIRONMENT_FIELDS = {
    "repairs_sha256": "SHA-256 digest of the repairs TOML file used for this run.",
    "repair_tool_versions": "Version line recorded for each tool used by the repairs, keyed by tool name.",
}


class _Guide:
    """Write section headings, paragraphs, listings and field definitions."""

    def __init__(self, html: bool) -> None:
        self.html = html
        self.blocks: list[str] = [
            "<h1>Use the corpus</h1>" if html else "# Use the corpus"
        ]
        self.in_section = False

    def section(self, title: str, *, anchor: str | None = None) -> None:
        if self.html:
            if self.in_section:
                self.blocks.append("</section>")
            attr = f' id="{escape(anchor)}"' if anchor else ""
            self.blocks.append(f"<section{attr}><h2>{escape(title)}</h2>")
            self.in_section = True
        else:
            self.blocks.append(f"## {title}")
            if anchor and anchor != title.lower().replace(" ", "-"):
                self.blocks.append(f'<a id="{escape(anchor)}"></a>')

    def development_install(self, command: str, introduced: str) -> None:
        latest = LATEST_RELEASE.removeprefix("v")
        if tuple(map(int, latest.split("."))) < tuple(map(int, introduced.split("."))):
            self.paragraph(
                f"The command {command} is newer than release {latest}. "
                "Until the next release, install the development version to use it:"
            )
            self.listing(
                f'python -m pip install "vcf-gauntlet @ git+{_REPO}@main"\n', "sh"
            )

    def link(self, label: str, address: str, local: str | None = None) -> str:
        if self.html:
            return f'<a href="{escape(local or address)}">{escape(label)}</a>'
        return f"[{label}]({address})"

    def paragraph(self, text: str) -> None:
        # Prose is authored here. Inline links are formatted by link().
        self.blocks.append(f"<p>{text}</p>" if self.html else text)

    def listing(self, text: str, language: str) -> None:
        # Keep the LF at the end of the example inside the code block.
        if self.html:
            self.blocks.append(f"<pre><code>{escape(text)}</code></pre>")
        else:
            self.blocks.append(f"```{language}\n{text}```")

    def items(self, items: list[str]) -> None:
        if self.html:
            self.blocks.append(
                "<ul>" + "".join(f"<li>{escape(item)}</li>" for item in items) + "</ul>"
            )
        else:
            # Keep punctuation from the catalogue literal in a Markdown list.
            lines = []
            for item in items:
                literal = re.sub(r"([\\`*_\[\]~])", r"\\\1", escape(item, quote=False))
                lines.append("- " + literal.replace("\n", "\n  "))
            self.blocks.append("\n".join(lines))

    def fields(self, title: str, list_id: str, fields: dict[str, str]) -> None:
        if self.html:
            definitions = "".join(
                f"<div><dt><code>{escape(key)}</code></dt><dd>{escape(meaning)}</dd></div>"
                for key, meaning in fields.items()
            )
            self.blocks.append(
                f'<h3>{escape(title)}</h3><dl class="field-list" id="{escape(list_id)}">{definitions}</dl>'
            )
        else:
            self.blocks.append(f"### {title}")
            self.blocks.append(
                "\n".join(
                    [
                        "| Field | Meaning |",
                        "| --- | --- |",
                        *(
                            f"| `{key}` | {meaning} |"
                            for key, meaning in fields.items()
                        ),
                    ]
                )
            )

    def finish(self) -> str:
        if self.html and self.in_section:
            self.blocks.append("</section>")
        return "\n\n".join(self.blocks) + "\n"


def _render(
    html: bool,
    report: str | None = None,
    fix_report: str | None = None,
    repair_coverage: str | None = None,
) -> str:
    guide = _Guide(html)
    examples = Path(__file__).with_name("_examples")
    if not examples.is_dir():
        examples = Path(__file__).resolve().parents[2] / "examples"

    def example(filename: str, language: str) -> None:
        guide.listing((examples / filename).read_bytes().decode("utf-8"), language)

    def inline(value: str) -> str:
        return f"<code>{escape(value)}</code>" if html else f"`{value}`"

    guide.section("Check your own VCF", anchor="check-your-own-vcf")
    browser_link = guide.link(
        "Check your VCF in the browser", _SITE + "check.html", "check.html"
    )
    guide.paragraph(
        f"You can run the check in your browser, with nothing to install. {browser_link}"
    )
    guide.paragraph(
        "The checker reads one VCF file and looks for the defects of the catalogue. For each defect that it finds, it shows what it saw in your file and what the recorded commands did with the test file that has the same defect."
    )
    guide.paragraph(
        "The install line names the latest release. It needs Python 3.11 or newer and Git."
    )
    guide.listing(CHECK_VCF_COMMANDS, "sh")
    guide.paragraph(
        "The file can be plain text or compressed with gzip or bgzip. The command reads it on your computer and sends nothing anywhere."
    )
    guide.paragraph(
        "Some checks compare the file with a reference genome. Give the FASTA that the file was made with. Its index, the .fai file, must stand beside it. Without a reference those checks are listed as not checked."
    )
    guide.paragraph(
        "Here is the report for the test file VG015 with the reference of the corpus."
    )
    guide.listing(report if report is not None else example_report(), "text")
    guide.paragraph(
        "A report has three lists. Found: the defect is in the file. Not found: the check ran and saw nothing. Not checked: the check could not run, and the report says why."
    )
    guide.paragraph(
        "The command ends with status 0 when it finds nothing, with 1 when it finds a defect and with 2 when it cannot check the file. Add --json report.json to get the same content in a form for programs."
    )
    guide.paragraph(
        "The check covers the defects of the catalogue and nothing else. A file without a finding can still have other problems. The tool results in a report belong to the test files of the corpus. They are not a forecast for your file. The checker looks at the format of a file. It does not judge variants or samples."
    )

    title, command = COMMAND_EXAMPLES["check-many"]
    guide.section(title, anchor="check-many")
    guide.paragraph(
        "The command check-many checks every VCF file that you name and writes one table. A row is a file, and every defect of the catalogue has a column."
    )
    guide.development_install("check-many", "0.3.0")
    guide.listing(
        f"{command}\nvcf-gauntlet check-many --list files.txt --out gauntlet\n",
        "sh",
    )
    guide.paragraph(
        "The files can be named on the command line or in a text file with one path in each line. With --list - the command reads the paths from the standard input. A file that is named twice is checked once. The option --reference works as in check and holds for all files."
    )
    guide.paragraph(
        "The command writes a new folder, here gauntlet. The folder must not exist yet. It holds four things. summary.tsv is the table. summary.json holds the same for programs. The folder reports holds the report of check for each file, as text. vcf-gauntlet_mqc.json is a table for MultiQC."
    )
    guide.paragraph(
        "Here is the report for the clean file and three test files of the corpus."
    )
    guide.listing(example_many_report(), "text")
    guide.paragraph(
        "A row carries the name of its file. When two files have the same name, the names of their folders are put in front, as many as it takes to tell the files apart. A file that cannot be read gets a row with the reason, and the other files are still checked."
    )
    guide.paragraph(
        "The command ends with status 0 when no file has a defect, with 1 when at least one file has one and with 2 when at least one file could not be read."
    )
    guide.paragraph(
        "MultiQC reads vcf-gauntlet_mqc.json when it searches the folder. Its report then has a section vcf-gauntlet with one row for each file. MultiQC shortens file names in its own way, for example base.vcf to base. Two files with the same short name share one row there. Its option --fullnames keeps the full names."
    )
    guide.paragraph(
        "A pipeline often checks one file in each step. For that, the option --multiqc of check writes the same kind of table for one file. The name of the table file must end with _mqc.json. MultiQC joins the tables of all steps into one."
    )
    guide.listing(
        "vcf-gauntlet check sample1.vcf.gz --multiqc sample1.vcf-gauntlet_mqc.json\n"
        "multiqc .\n",
        "sh",
    )
    custom_content = guide.link(
        "custom content", "https://docs.seqera.io/multiqc/custom_content/"
    )
    guide.paragraph(
        f"The hosted workflow of this project reads both kinds of table with MultiQC 1.35 and compares every cell. The table file has the format that MultiQC calls {custom_content}."
    )

    guide.section("Fix what can be fixed", anchor="fix-what-can-be-fixed")
    guide.paragraph(
        "The fixer writes a repaired copy of your VCF. Your own file stays as it is."
    )
    guide.paragraph(
        "It repairs only what it can repair without changing a position, an allele or a genotype: line ends, the case of bases, contig names, ##contig lines, the order of records, and exact copies of a record line. It leaves every other defect alone and says so in its report."
    )
    guide.listing(FIX_VCF_COMMANDS, "sh")
    bgzf = guide.link("BGZF", "https://www.htslib.org/doc/bgzip.html")
    guide.paragraph(
        f"The output is plain text, or {bgzf} when its name ends in .gz or .bgz. BGZF is the kind of gzip file that bgzip writes and that tabix can index. The fixer does not overwrite a file. While it works, the fixer needs free space in the folder of the output, about three times the size of the unpacked VCF. If the fixer is killed, a hidden folder whose name starts with .vcf-gauntlet- can stay in that folder, and you can delete it."
    )
    guide.paragraph(
        "Four fixes need the reference genome that the file was made with: contig names, missing ##contig lines, contig lengths and contig order. The fixer takes contig lengths from a reference only when the records of the file agree with it."
    )
    guide.paragraph(
        "Here is the report for the test file VG009 with the reference of the corpus."
    )
    guide.listing(
        fix_report if fix_report is not None else example_fix_report(), "text"
    )
    guide.paragraph(
        "A report has up to three lists. Fixed: the defect was found and is not in the output. Not fixed: the defect is in the output, and the report says why. Not checked: the check could not run."
    )
    guide.paragraph(
        "The fixer checks its own work. After a fix it reads its output back and compares it with the input, record by record. If the two differ in more than the fixes, it writes nothing."
    )
    guide.paragraph(
        "The command ends with status 0 when the output has no finding, with 1 when a defect is left and with 2 when it wrote nothing. It writes nothing when the output file exists already. It also writes nothing when a fix is due and the file has a line that is neither a header line nor a record."
    )
    if repair_coverage is None:
        repair_coverage = coverage(bundled_catalogue(), load_repairs())
    repairs = guide.link("Repairs with other tools", "REPAIRS.md", "repairs.html")
    guide.paragraph(f"{repair_coverage} {repairs}")
    guide.paragraph("What the fixer does for each defect:")
    guide.items(
        [
            f"{entry.id} {entry.title}: {entry.fix}"
            for entry in sorted(bundled_catalogue(), key=lambda item: int(item.id[2:]))
        ]
    )

    title, command = COMMAND_EXAMPLES["explain"]
    guide.section(title, anchor="explain")
    guide.paragraph(
        "A tool has stopped on your VCF, and its message says little about the file. The record of this project holds the lines that the tools printed for the test files. The command explain looks your message up in those lines and names the test files that gave the same message."
    )
    guide.development_install("explain", "0.3.0")
    guide.listing(
        f"{command}\n"
        f'vcf-gauntlet explain "{EXAMPLE_MESSAGE}"\n'
        "vcf-gauntlet explain --file error.log --json explain.json\n",
        "sh",
    )
    guide.paragraph(
        "A message often holds quotes and brackets, and a shell reads those in its own way. So the safe way is a file with the lines that the tool printed. With --file - the command reads the standard input. It reads at most the last 10,000 lines."
    )
    guide.paragraph(
        "The command compares lines by their words. It leaves out what changes from file to file: file names, quoted names, contig names, positions, bases and numbers. It reports the strongest of three kinds of match. The same message: the words are the same, and the names and numbers stand in the same places. A longer or shorter form: one line holds all words of the other in one unbroken run of at least four words. A similar message: the two lists of words reach a score of 0.7 or more, on a scale where 1 means the same words in the same order."
    )
    guide.paragraph("Here is the report for the second command above.")
    guide.listing(
        render_report(
            explain(
                EXAMPLE_MESSAGE,
                load_results(bundled_results_directory()),
                bundled_catalogue(),
            )
        ),
        "text",
    )
    guide.paragraph(
        "A match names the recorded line, the tools that printed it and the test files that gave it. Each test file has one defect, so the list names the defects that are worth a look. The command check looks for them in your file. A line that a tool printed for the clean file as well does not point to a defect, and the report says so."
    )
    guide.paragraph(
        "The command ends with status 0 when the record has a match for at least one line, with 1 when it has none and with 2 when it was given no line with a word. The record keeps only the last three stderr lines and the first three report lines of each run. Most messages of a tool are not in it. The same message can have another cause in your file."
    )

    title, command = COMMAND_EXAMPLES["rerun"]
    guide.section(title, anchor="rerun")
    guide.paragraph(
        "The results of this project were recorded with one version of each tool. Your versions may behave differently. The command rerun runs the recorded commands again with the tools on your computer and compares every run with the record."
    )
    guide.development_install("rerun", "0.3.0")
    guide.listing(
        f"{command}\n"
        "vcf-gauntlet rerun --tool bcftools --tool htslib\n"
        "vcf-gauntlet rerun --json rerun.json\n",
        "sh",
    )
    guide.paragraph(
        "The command builds the test files itself, so it needs no download. It takes every tool from your PATH. The option --tool limits the run to the tools that you name, by their names in the results tables. A tool that is not found is listed under NOT RUN with the reason. pysam, cyvcf2 and scikit-allel run with the program named python, and vcfR runs with Rscript."
    )
    guide.paragraph(
        "For each run the command compares four facts with the record: the status, the exit code, the step that failed and the output class. If one of them differs, the run counts as another result. A run with the recorded result is compared in two more ways: by the contig lines and the records of its output, and by the message lines that the record keeps. The report counts both. The JSON report holds every run with its recorded values and its new values."
    )
    guide.paragraph(
        "Here is the report of a run with bcftools 1.21 and HTSlib 1.21. The hosted workflow of this project made it."
    )
    guide.listing(
        (bundled_results_directory() / "rerun-example.txt")
        .read_bytes()
        .decode("utf-8"),
        "text",
    )
    guide.paragraph(
        "The command ends with status 0 when every run gave the recorded result, with 1 when at least one run gave another result and with 2 when no command was run. Each command runs once. Another result does not say which of the two results is right."
    )

    guide.section("Get the corpus")
    guide.paragraph(
        "To build the corpus in your own project, use Python 3.11 or newer. This pip install needs Git on the machine."
    )
    guide.listing(GET_CORPUS_COMMANDS, "sh")
    guide.paragraph(
        "To get a checkout with the generated files already in its corpus folder, clone the release tag."
    )
    guide.listing(
        f"git clone --branch {LATEST_RELEASE} --depth 1 {_REPO}.git\n"
        "cd vcf-gauntlet\npython -m pip install -e .\n",
        "sh",
    )
    base = guide.link(
        "Download the clean VCF", _SITE + "corpus/base.vcf", "corpus/base.vcf"
    )
    defects = guide.link(
        "choose a defect", _SITE + "index.html#summary", "index.html#summary"
    )
    archive = guide.link("release archive on Zenodo", f"https://doi.org/{CONCEPT_DOI}")
    guide.paragraph(
        f"{base}, or {defects} and use the download link on its page. For the whole checkout, follow the concept DOI to the {archive} and select version {LATEST_RELEASE}."
    )

    guide.section("Check what you got")
    guide.paragraph(
        f"The {inline('verify')} command builds a temporary copy and compares it with your corpus."
    )
    guide.listing("vcf-gauntlet verify corpus\n", "sh")
    manifest = guide.link(
        "manifest.json", _SITE + "corpus/manifest.json", "corpus/manifest.json"
    )
    guide.paragraph(
        f"To check a download without Python, compare its SHA-256 digest with {inline('sha256')} for the same path in {manifest}. For example, on a system with {inline('sha256sum')}, check the clean base with this command."
    )
    guide.listing("sha256sum corpus/base.vcf\n", "sh")

    guide.section("Test your tool with pytest")
    guide.paragraph(
        f"Save the module as {inline('test_with_vcf_gauntlet.py')} in your project. Set {inline('COMMAND')} to run your tool. The test passes the VCF path as its last argument. An exit code of zero means {inline('accept')}, and a nonzero exit code means {inline('reject')}. Set {inline('DECISIONS')} to the outcome you expect for each defect ID."
    )
    example("test_with_vcf_gauntlet.py", "python")
    guide.paragraph(
        f"For a first run, save this stand-in as {inline('toy_tool.py')} beside the test module."
    )
    example("toy_tool.py", "python")
    guide.paragraph(
        f"Run pytest from the folder containing both files. The test reads {inline('corpus/')} in that directory by default. Set {inline('VCF_GAUNTLET_CORPUS')} to use another location."
    )
    guide.listing(
        "python -m pip install pytest\npython -m pytest -v test_with_vcf_gauntlet.py\n",
        "sh",
    )

    guide.section("Test your tool from a shell")
    guide.paragraph(
        f"Save the script as {inline('run_all.sh')}. It prints one tab-separated line per VCF with the exit status and input path."
    )
    example("run_all.sh", "sh")
    guide.paragraph(
        "Run it with the stand-in below, then replace the command and its arguments with your own. The script supplies the input path as the last argument."
    )
    guide.listing("sh run_all.sh corpus python toy_tool.py\n", "sh")

    guide.section("Run it in GitHub Actions")
    guide.paragraph(
        f"Save this workflow as {inline('.github/workflows/vcf-gauntlet.yml')} in your repository. Commit your test module at the repository root along with the program named in {inline('COMMAND')}. To try the example unchanged, commit the stand-in script beside it."
    )
    example("github-actions.yml", "yaml")

    guide.section("Read the published observations")
    messages = guide.link("message index", _SITE + "messages.html", "messages.html")
    guide.paragraph(
        f"Use the {messages} to find every observation that printed a particular line."
    )
    for filename, meaning in (
        (
            "catalogue.json",
            "The catalogue lists defect definitions and the path for each VCF.",
        ),
        (
            "repairs.jsonl",
            "Each line records a repair on a defect file or the clean base, with its steps and the result of the comparison.",
        ),
        ("observations.jsonl", "Each line records one operation on one corpus file."),
        (
            "environment.json",
            "The environment records the harness version, operations file digest and tool version lines.",
        ),
    ):
        local = f"data/{filename}"
        address = _SITE + local
        guide.paragraph(f"{meaning} {guide.link(address, address, local)}")
    guide.paragraph(
        "Use a defect ID to connect a catalogue entry to its manifest item and observations. The clean base has a null defect ID in both the manifest and observations."
    )
    guide.fields("Manifest fields", "manifest-fields", MANIFEST_FIELDS)
    guide.fields("Catalogue fields", "catalogue-fields", CATALOGUE_FIELDS)
    guide.fields("Observation fields", "observation-fields", OBSERVATION_FIELDS)
    guide.paragraph(
        f"The record comparison values are {inline('identical')}, {inline('equivalent')}, {inline('core')} and {inline('different')}. If a successful step produced no file at the expected output path, {inline('missing_output')} is true in {inline('output_detail')} and the output class is {inline('differs')}."
    )
    guide.fields("Repair fields", "repair-fields", REPAIR_FIELDS)
    guide.fields(
        "Repair fields in environment.json",
        "repair-environment-fields",
        REPAIR_ENVIRONMENT_FIELDS,
    )

    guide.section("Pin a release and cite it")
    guide.paragraph(
        f"Pin {LATEST_RELEASE} in your tests to keep using these files. File contents can change between releases. A defect ID keeps its meaning for good."
    )
    title = f"<cite>{escape(CITATION_TITLE)}</cite>" if html else f"*{CITATION_TITLE}*"
    author = escape(CITATION_AUTHOR) if html else CITATION_AUTHOR
    concept_url = f"https://doi.org/{CONCEPT_DOI}"
    concept = guide.link(concept_url, concept_url) if html else concept_url
    guide.paragraph(
        f"{author}. {title}. Dataset, version {CITED_VERSION}. Zenodo. {concept}. "
        "This DOI stands for all releases and always resolves to the latest one. "
        "Each release also has a DOI of its own, listed on that page. "
        f"{guide.link('Repository', _REPO)} · {guide.link('Citation metadata', _REPO + '/blob/main/CITATION.cff')}"
    )
    return guide.finish()


def render_usage_html(
    report: str | None = None,
    fix_report: str | None = None,
    repair_coverage: str | None = None,
) -> str:
    """Return the body of the offline adoption page."""
    return _render(
        html=True, report=report, fix_report=fix_report, repair_coverage=repair_coverage
    )


def write_usage(out: Path) -> None:
    """Write the Markdown adoption guide to the requested path."""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_render(html=False), encoding="utf-8", newline="\n")
