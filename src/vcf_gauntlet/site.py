"""Render an offline website from the catalogue, corpus and observations."""

import difflib
import re
from html import escape
from pathlib import Path
from urllib.parse import quote, urlsplit

from . import (
    CITATION_AUTHOR,
    CITATION_TITLE,
    CITED_VERSION,
    CONCEPT_DOI,
    __version__,
    front_page,
    repair_pages,
)
from ._site_files import GENERATOR, corpus_downloads, data_downloads, publish
from .catalogue import FIXABLE_IDS, Defect, bundled_catalogue
from .check_page import render_check_page
from .check_report import example_report
from .fixer import example_fix_report
from .manifest import BASE_PATHS, MANIFEST_PATH
from .messages import render_messages
from .repair_results import RepairPair, RepairRow, load_repairs
from .results import (
    CORE_DESCRIPTION,
    GROUP_LABELS,
    LEGEND,
    SUCCESS_LABELS,
    Results,
    cell_label,
    load_results,
    summary_rows,
)
from .usage import render_usage_html
from .web_assets import runtime_pin, web_assets

_REPOSITORY = "https://github.com/mrimis/vcf-gauntlet"
_PLACEHOLDER_INTRO = (
    "The commands are written for a POSIX shell. A name in braces is a placeholder: "
    "<code>{input}</code> is the VCF file, <code>{reference}</code> is the reference FASTA"
)
_WORKDIR = "<code>{workdir}</code> is the working folder, where the harness also puts the support files of the corpus"


def _page(
    title: str,
    description: str,
    body: str,
    *,
    nested: bool = False,
    project_suffix: bool = True,
    checker_runtime: bool | None = None,
) -> str:
    document_title = f"{title} · vcf-gauntlet" if project_suffix else title
    root = "../" if nested else ""
    links = (
        ("Overview", "index.html"),
        ("Check", "check.html"),
        ("Results", "index.html#results"),
        ("Use", "use.html"),
        ("Operations", "operations.html"),
        ("About", "about.html"),
    )
    nav = "".join(f'<a href="{root}{url}">{name}</a>' for name, url in links)
    policy = ""
    state = ""
    script = ""
    if checker_runtime is not None:
        policy = (
            '<meta http-equiv="Content-Security-Policy" content="'
            "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self' blob:; "
            "connect-src 'self'; style-src 'self'; img-src 'self'; base-uri 'none'; "
            """form-action 'none'">"""
        )
        state = ' data-state="loading"' if checker_runtime else ' data-state="error"'
        if checker_runtime:
            script = '<script type="module" src="app/check.js"></script>'
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
{GENERATOR}
{policy}
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(document_title)}</title>
<meta name="description" content="{escape(description)}">
<meta property="og:title" content="{escape(document_title)}">
<meta property="og:description" content="{escape(description)}">
<meta property="og:type" content="website">
<link rel="stylesheet" href="{root}style.css">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="mast"><div class="wrap bar">
<a class="brand" href="{root}index.html"><span class="mark" aria-hidden="true"></span>vcf-gauntlet</a>
<nav aria-label="Main navigation">{nav}</nav>
</div></header>
<main id="main" class="wrap" tabindex="-1"{state}>{body}</main>
<footer class="site-footer"><div class="wrap footer-inner"><span>Version {escape(__version__)}</span>
<span>Code: MIT</span> <span>Data: CC BY 4.0</span>
<a href="{_REPOSITORY}">Repository</a> <a href="{root}about.html#citation">How to cite</a>
</div></footer>
{script}</body>
</html>
"""


def _badge(value: str, tone: str, href: str | None = None) -> str:
    if href is not None:
        return f'<a class="badge result-link" data-tone="{escape(tone)}" href="{escape(href)}">{escape(value)}</a>'
    return f'<span class="badge" data-tone="{escape(tone, quote=True)}">{escape(value)}</span>'


def _table(
    headers: tuple[str, ...],
    rows: list[str],
    label: str,
    attrs: str = "",
    *,
    operation_headers: tuple[str, ...] = (),
) -> str:
    headings = "".join(f'<th scope="col">{escape(h)}</th>' for h in headers)
    headings += "".join(
        f'<th scope="col"><a href="operations.html#{quote(op, safe="")}">{escape(op)}</a></th>'
        for op in operation_headers
    )
    return (
        f'<div class="table-box" role="region" aria-label="{escape(label)}" tabindex="0">'
        f"<table {attrs}><thead><tr>{headings}</tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table></div>"
    )


def _row(first: str, cells: list[str], attrs: str = "") -> str:
    return (
        f'<tr {attrs}><th scope="row">{first}</th>'
        + "".join(f"<td>{c}</td>" for c in cells)
        + "</tr>"
    )


def _defect_link(entry: Defect) -> str:
    return (
        f'<a class="id-link" href="defects/{escape(entry.id)}.html" title="{escape(entry.title)}" '
        f'aria-label="{escape(entry.id)}: {escape(entry.title)}">{escape(entry.id)}</a>'
    )


def _legend() -> str:
    tones = {value: key for key, value in SUCCESS_LABELS.items()}
    tones.update(
        {
            "exit N": "nonzero",
            "signal N": "signal",
            "timeout": "timeout",
            "(w)": "warned",
        }
    )
    definitions = "".join(
        f"<div><dt>{_badge(label, tones.get(label, 'neutral'))}</dt><dd>{escape(description)}</dd></div>"
        for label, description in LEGEND
    )
    return f'<section id="legend"><h2>Legend</h2><p>{escape(CORE_DESCRIPTION)}</p><dl class="legend">{definitions}</dl></section>'


def _index(
    matrix: Results,
    entries: tuple[Defect, ...],
    base_counts: dict[str, int],
    report: str,
    fix_report: str,
    pairs: tuple[RepairPair, ...],
    repair_coverage: str,
) -> str:
    summary = summary_rows(matrix, entries)
    counts = (
        ("defects", len(entries)),
        ("tools", len(matrix.versions)),
        ("operations", len(matrix.operation_tools)),
        ("observations", len(matrix.rows)),
    )
    stats = "".join(
        f'<div><dt>{name.capitalize()}</dt><dd data-count="{name}">{n}</dd></div>'
        for name, n in counts
    )
    body = [
        f"""<div class="intro"><h1>{front_page.TITLE}</h1>
<p>{front_page.LEAD}</p>
<p class="entry-links"><a href="check.html">Check a VCF in your browser</a> <a href="#check">Check your own VCF</a> <a href="#fix">Fix what can be fixed</a> <a href="#defects">Skip to the results</a> <a href="#words">Words used on this site</a> <a href="{_REPOSITORY}">Source on GitHub</a> <a href="about.html#citation">How to cite</a></p></div>
<dl id="counts" class="counts">{stats}</dl>""",
        front_page.render_introduction(
            matrix, summary, base_counts, report, fix_report, repair_coverage
        ),
        front_page.render_reading(matrix, entries),
        '<section id="defects"><h2>Defect summary</h2><p>Counts show operations per defect. The non-zero exit group includes signals and timeouts. The last column counts the recorded repairs with other tools.</p>',
    ]
    rows = []
    for entry, totals in summary:
        count = sum(
            pair.on_file["equals_base"] for pair in pairs if pair.defect_id == entry.id
        )
        repairs_link = (
            f'<a href="defects/{entry.id}.html#repairs">{count}</a>' if count else "0"
        )
        rows.append(
            _row(
                _defect_link(entry),
                [
                    escape(entry.title),
                    escape(entry.category),
                    escape(entry.spec_validity),
                    *(str(total) for total in totals),
                    repairs_link,
                ],
                f'data-defect="{escape(entry.id)}"',
            )
        )
    body.append(
        _table(
            ("ID", "Title", "Category", "Spec validity", *GROUP_LABELS, "Repairs"),
            rows,
            "Defect summary",
            'id="summary"',
        )
    )
    body.append('</section><section id="results"><h2>Results by tool</h2>')
    by_id = {entry.id: entry for entry in entries}
    for tool in matrix.versions:
        columns = tuple(
            op for op, name in matrix.operation_tools.items() if name == tool
        )
        rows = []
        for file, defect_id in matrix.files.items():
            if defect_id is None:
                page = "base.html"
                first = '<a href="base.html" title="Clean base" aria-label="base.vcf: Clean base">base.vcf</a>'
                title = "Clean base"
            else:
                entry = by_id[defect_id]
                page = f"defects/{entry.id}.html"
                first = _defect_link(entry)
                title = escape(entry.title)
            cells = [title]
            for op in columns:
                result = matrix.rows[file, op]
                tone = (
                    result["output"]
                    if result["status"] == "exit0"
                    else result["status"]
                )
                cells.append(
                    _badge(cell_label(result), tone, f"{page}#{quote(op, safe='')}")
                )
            rows.append(_row(first, cells))
        body.append(f"<h3>{escape(tool)}</h3>")
        body.append(
            _table(
                ("File", "Title"),
                rows,
                tool,
                f'data-tool="{escape(tool)}"',
                operation_headers=columns,
            )
        )
    body.extend(
        ["</section>", _legend(), '<section id="versions"><h2>Tool versions</h2>']
    )
    body.append(
        _table(
            ("Tool", "Version line"),
            [
                _row(escape(tool), [f"<code>{escape(version)}</code>"])
                for tool, version in matrix.versions.items()
            ],
            "Tool versions",
        )
    )
    body.extend(("</section>", front_page.render_words()))
    return _page(
        front_page.TITLE, front_page.DESCRIPTION, "".join(body), project_suffix=False
    )


def _argument(value: str) -> str:
    if re.fullmatch(r"[a-zA-Z0-9_@%+=:,./{}-]+", value):
        return value
    return "'" + value.replace("'", r"'\''") + "'"


def _commands(steps: list[dict[str, object]]) -> str:
    commands = []
    for step in steps:
        args = step["args"]
        if not isinstance(args, list) or not all(isinstance(arg, str) for arg in args):
            raise ValueError("Operation command arguments must be strings")
        line = " ".join(_argument(arg) for arg in args)
        if isinstance(target := step.get("stdout"), str):
            line += " > " + _argument(target)
        commands.append(line)
    return (
        '<pre class="commands"><code>' + escape("\n".join(commands)) + "</code></pre>"
    )


def _operations(matrix: Results) -> str:
    body = [
        "<h1>Operations</h1>",
        f"<p>{_PLACEHOLDER_INTRO}, {_WORKDIR}, and <code>{{tools}}</code> is the folder tools of the repository.</p>",
    ]
    file = next(iter(matrix.files))
    for tool, version in matrix.versions.items():
        body.append(
            f'<section><h2>{escape(tool)}</h2><p class="version">{escape(version)}</p>'
        )
        for op, name in matrix.operation_tools.items():
            if name == tool:
                row = matrix.rows[file, op]
                body.append(
                    f'<h3 id="{escape(op)}">{escape(op)}</h3>{_commands(row["steps"])}'
                )
        body.append("</section>")
    return _page(
        "Operations",
        "Commands and tool versions used to produce the corpus observations.",
        "".join(body),
    )


def _changes(before: bytes, after: bytes) -> str:
    # Keeping terminators makes an otherwise identical final line visible in
    # VG020 and exposes every changed line in the CRLF case.
    old = before.splitlines(keepends=True)
    new = after.splitlines(keepends=True)
    changes = difflib.SequenceMatcher(None, old, new, autojunk=False)
    before_lines: list[tuple[int, bytes]] = []
    after_lines: list[tuple[int, bytes]] = []
    for tag, a, b, c, d in changes.get_opcodes():
        if tag != "equal":
            before_lines.extend(enumerate(old[a:b], start=a + 1))
            after_lines.extend(enumerate(new[c:d], start=c + 1))
    endings_changed = any(
        not line.endswith(b"\n") or line.endswith(b"\r\n")
        for _, line in before_lines + after_lines
    )
    panels = []
    for label, lines in (("Before", before_lines), ("After", after_lines)):
        displayed = []
        for number, line in lines[:12]:
            value = line.removesuffix(b"\n").removesuffix(b"\r").decode("utf-8")
            if endings_changed:
                ending = (
                    "CRLF"
                    if line.endswith(b"\r\n")
                    else "LF"
                    if line.endswith(b"\n")
                    else "no final LF"
                )
                value += f" [{ending}]"
            displayed.append(
                f'<span class="diff-line" data-line="{number}"><span class="line-number">{number}</span> {escape(value)}</span>'
            )
        omission = len(lines) - len(displayed)
        panels.append(
            f"<div><h3>{label}</h3><pre><code>{chr(10).join(displayed) or 'No lines'}</code></pre>"
            f"<p>{omission} line{'s' if omission != 1 else ''} omitted</p></div>"
        )
    return (
        '<section id="changes"><h2>Changed lines</h2><div class="diff">'
        + "".join(panels)
        + "</div></section>"
    )


def _repair_result(row: RepairRow) -> str:
    if row["status"] != "exit0":
        return _badge(row["status"], row["status"])
    return escape(repair_pages.result_label(row))


def _file_repairs(entry: Defect, filename: str, pairs: tuple[RepairPair, ...]) -> str:
    parts = ['<section id="repairs"><h2>Repairs</h2>']
    if entry.id in FIXABLE_IDS:
        parts.extend(
            (
                "<p>The fixer of vcf-gauntlet gives back the clean base from this file, byte for byte. A test of the project checks that on every change.</p>",
                f"<pre><code>vcf-gauntlet fix {escape(Path(filename).name)} --out fixed.vcf --reference reference.fa</code></pre>",
            )
        )
    if pairs:
        parts.append(
            "<p>Each command below is a command of another tool. It was run on this file and on the clean base with the pinned tools.</p>"
            f"<p>{_PLACEHOLDER_INTRO} and {_WORKDIR}.</p>"
        )
    else:
        parts.append("<p>No repair with another tool is recorded for this defect.</p>")
    for pair in pairs:
        row = pair.on_file
        parts.append(
            f'<article class="observation" id="repair-{escape(row["repair"])}"><h3>{escape(row["title"])}</h3>'
            f'{_commands(row["steps"])}<p class="version">{escape(row["tool"])} · {escape(row["tool_version"])}</p>'
            f'<dl class="field-list"><div><dt>On this file</dt><dd>{_repair_result(row)}</dd></div>'
            f"<div><dt>On the clean base</dt><dd>{_repair_result(pair.on_base)}</dd></div></dl>"
        )
        if row["stderr_tail"]:
            lines = "\n".join(row["stderr_tail"])
            parts.append(f"<h4>Stderr tail</h4><pre><code>{escape(lines)}</code></pre>")
        parts.append("</article>")
    return "".join(parts) + "</section>"


def _repairs_table(entries: tuple[Defect, ...], pairs: tuple[RepairPair, ...]) -> str:
    titles = {entry.id: entry.title for entry in entries}
    rows = []
    for pair in repair_pages.table_order(pairs):
        row = pair.on_file
        rows.append(
            _row(
                escape(pair.defect_id),
                [
                    escape(titles[pair.defect_id]),
                    f'<a href="{escape(repair_pages.block_link(pair))}">{escape(row["title"])}</a>',
                    escape(row["tool"]),
                    _repair_result(row),
                    _repair_result(pair.on_base),
                ],
            )
        )
    intro = repair_pages.introduction('<a href="index.html#fix">its own section</a>')
    body = f"<h1>{repair_pages.TITLE}</h1><p>{intro}</p>" + _table(
        repair_pages.COLUMNS, rows, repair_pages.TITLE, 'id="repair-runs"'
    )
    return _page(
        repair_pages.TITLE,
        "Recorded repair commands on each defect file and the clean base.",
        body,
    )


def _defect(
    entry: Defect,
    filename: str,
    contents: bytes,
    base: bytes,
    matrix: Results,
    pairs: tuple[RepairPair, ...],
) -> str:
    facts = (
        ("Category", entry.category),
        ("Spec validity", entry.spec_validity),
        ("Repairable", entry.repairable),
        ("Needs reference", "yes" if entry.needs_reference else "no"),
    )
    body = [
        f'<div class="intro"><span class="identifier">{escape(entry.id)}</span><h1>{escape(entry.title)}</h1>'
        f'<p>{escape(entry.summary)}</p></div><dl class="facts">'
    ]
    body.extend(
        f"<div><dt>{name}</dt><dd>{escape(value)}</dd></div>" for name, value in facts
    )
    body.append("</dl>")
    if entry.spec_note:
        body.append(f'<p class="spec-note">{escape(entry.spec_note)}</p>')
    if entry.sources:
        links = []
        for url in entry.sources:
            parsed = urlsplit(url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError(f"Invalid source URL for {entry.id}")
            links.append(f'<a href="{escape(url, quote=True)}">{escape(url)}</a>')
        body.append('<p class="sources">Sources · ' + " · ".join(links) + "</p>")
    body.append(
        f'<p class="downloads"><a download href="../corpus/{quote(filename)}">Download defect VCF</a>'
        ' <a download href="../corpus/base.vcf">Download clean base</a> <a href="../base.html">Clean base details</a></p>'
    )
    body.append(
        f"<section><h2>What the checker looks for</h2><p>{escape(entry.check)}</p></section>"
        f"<section><h2>What the fixer does</h2><p>{escape(entry.fix)}</p></section>"
    )
    body.append(_file_repairs(entry, filename, pairs))
    body.append(_changes(base, contents))
    input_count = sum(
        1 for line in contents.splitlines() if line and not line.startswith(b"#")
    )
    body.append(_observations(filename, matrix, input_count))
    return _page(
        f"{entry.id} · {entry.title}", entry.summary, "".join(body), nested=True
    )


def _observations(filename: str, matrix: Results, input_count: int) -> str:
    body = ['<section id="observations"><h2>Observations</h2>']
    for op in matrix.operation_tools:
        row = matrix.rows[filename, op]
        body.append(
            f'<article class="observation" data-operation="{escape(op)}" id="{escape(op)}"><h3>{escape(op)}</h3>'
            f'<p class="version">{escape(row["tool_version"])}</p>{_commands(row["steps"])}<dl class="facts">'
        )
        body.append(
            f"<div><dt>Status</dt><dd>{_badge(row['status'], row['status'])}</dd></div>"
            f"<div><dt>Exit code</dt><dd>{escape(str(row['exit_code']) if row['exit_code'] is not None else 'None')}</dd></div>"
            f"<div><dt>Output class</dt><dd>{_badge(row['output'], row['output'])}</dd></div>"
            f"<div><dt>Warned</dt><dd>{'yes' if row['warned'] else 'no'}</dd></div>"
        )
        detail = row["output_detail"]
        if detail is not None and "record_count" in detail:
            body.append(
                f"<div><dt>Records</dt><dd>{input_count} in the input, "
                f"{escape(str(detail['record_count']))} in the output</dd></div>"
            )
        body.append("</dl>")
        for label, key in (
            ("Stderr tail", "stderr_tail"),
            ("Report head", "report_head"),
        ):
            body.append(f"<h4>{label}</h4>")
            body.append(
                "<pre><code>" + escape("\n".join(row[key])) + "</code></pre>"
                if row[key]
                else '<p class="empty">None</p>'
            )
        body.append("</article>")
    return "".join(body) + "</section>"


def _base_details(data: bytes) -> tuple[list[str], dict[str, int]]:
    lines = data.decode("utf-8").splitlines()
    headers = [line for line in lines if line.startswith("#")]
    columns = next(line for line in headers if line.startswith("#CHROM\t")).split("\t")
    return headers, {
        "records": len(lines) - len(headers),
        "samples": len(columns[9:]),
        "contigs": sum(line.startswith("##contig=<") for line in headers),
    }


def _base(headers: list[str], counts: dict[str, int], matrix: Results) -> str:
    metrics = "".join(
        f'<div><dt>{name.capitalize()}</dt><dd data-count="{name}">{count}</dd></div>'
        for name, count in counts.items()
    )
    files = "".join(
        f'<li><a download href="corpus/{name}">{name}</a></li>'
        for name in (*BASE_PATHS, MANIFEST_PATH)
    )
    header_text = escape("\n".join(headers))
    return _page(
        "Clean base",
        "The clean answer key with its VCF header, support files and recorded tool observations.",
        f"<h1>Clean base</h1><p>The answer key for every defect in the corpus.</p>"
        f'<dl id="counts" class="counts base-counts">{metrics}</dl>'
        f'<section id="header"><h2>VCF header</h2><pre><code>{header_text}</code></pre></section>'
        f'<section><h2>Downloads</h2><ul class="file-list">{files}</ul></section>'
        + _observations("base.vcf", matrix, counts["records"]),
    )


def _about() -> str:
    doi_url = escape(f"https://doi.org/{CONCEPT_DOI}")
    development_note = ""
    if CITED_VERSION != __version__:
        development_note = (
            f"<p>This site is built from development version {escape(__version__)}. "
            f"It holds the work since release {escape(CITED_VERSION)}.</p>"
        )
    return _page(
        "About",
        "How to read, download and cite the vcf-gauntlet corpus and its observations.",
        f"""<h1>About the corpus</h1>
<section><h2>Reading an observation</h2>
<p>Each cell records one command or command sequence on one VCF file with one tool version. The harness runs it twice in separate work directories and requires the two observations to agree. A cell is an observation, not a verdict on a tool.</p>
<p><code>exit0</code> means every step returned zero. <code>nonzero</code> records a nonzero exit code, <code>signal</code> records termination by a signal, and <code>timeout</code> records a step exceeding its time limit. Execution stops at the first unsuccessful step.</p>
<p>After a successful VCF-producing operation, the harness compares the output with the input, the clean base and, for a defect, the same operation’s output on the clean base. A full match requires equal record fields and equal contig IDs, lengths and order. The two alleles in an unphased diploid genotype can appear in either order.</p>
<p>If there is no full match, the harness compares the core fields with the input and then the clean base, in record order. {escape(CORE_DESCRIPTION)} An operation with no VCF output or an unsuccessful operation has output class <code>none</code>.</p>
<p>A warning marker <code>(w)</code> means that a retained stderr or report line matched the operation’s warning pattern. The published excerpts contain the last three stderr lines and the first three report lines.</p>
</section><section><h2>Corpus files</h2><p>Each defect page includes a download of its VCF. The clean base and support files are available here.</p><ul class="file-list">
{"".join(f'<li><a download href="corpus/{name}">{name}</a></li>' for name in ("base.vcf", "reference.fa", "reference.fa.fai", "reference.dict", "samples.psam", "manifest.json"))}
</ul></section><section><h2>Licences</h2><p>The code is licensed under the <a href="https://opensource.org/license/mit/">MIT License</a>. The corpus, catalogue and results use <a href="https://creativecommons.org/licenses/by/4.0/">Creative Commons Attribution 4.0 International</a>.</p>
<p>The browser checker uses <a href="https://pyodide.org">Pyodide</a> {escape(runtime_pin().version)}, licensed under MPL-2.0.</p>
</section><section id="how-built"><h2>How it was built</h2><p>The defect definitions and the prompts were written by Anthropic's Claude. The code was written by OpenAI Codex from those prompts, which are stored in docs/prompts. Claude reviewed every change, checked each defect file against an independent construction and reran the tools before each merge. Mrinal Mishra set the direction, approved each step and is responsible for the content.</p>
</section><section id="citation"><h2>How to cite</h2><p>{escape(CITATION_AUTHOR)}. <cite>{escape(CITATION_TITLE)}</cite>. Version {escape(CITED_VERSION)}. Zenodo. <a href="{doi_url}">{doi_url}</a> (all versions). <a href="https://github.com/mrimis/vcf-gauntlet">mrimis/vcf-gauntlet</a>.</p>{development_note}</section>""",
    )


def write_site(
    results: Path, corpus: Path, out: Path, *, runtime: Path | None = None
) -> None:
    """Write the self-contained static site, preserving the bytes of its downloads."""
    matrix = load_results(results)
    entries = bundled_catalogue()
    destination = out.resolve()
    for source in (corpus.resolve(), results.resolve()):
        if destination.is_relative_to(source) or source.is_relative_to(destination):
            raise ValueError(
                "Site output must be separate from the corpus and results directories"
            )
    if runtime is not None and (
        runtime.resolve().is_relative_to(destination)
        or destination.is_relative_to(runtime.resolve())
    ):
        raise ValueError("Site output must be separate from the runtime directory")
    payloads = corpus_downloads(corpus, entries, matrix)
    payloads.update(data_downloads(results, entries, matrix))
    base = payloads["corpus/base.vcf"]
    payloads.update(web_assets(base, payloads["corpus/reference.fa"], runtime))
    headers, base_counts = _base_details(base)
    pairs = load_repairs(results)
    repair_coverage = repair_pages.coverage(entries, pairs)
    report = example_report()
    fix_report = example_fix_report()
    pages = {
        "check.html": _page(
            "Check your VCF in the browser",
            "Check or fix a VCF on this computer with the same Python code as the command line.",
            render_check_page(runtime is not None),
            checker_runtime=runtime is not None,
        ),
        "base.html": _base(headers, base_counts, matrix),
        "index.html": _index(
            matrix, entries, base_counts, report, fix_report, pairs, repair_coverage
        ),
        "use.html": _page(
            "Use the corpus",
            "Get the corpus, use it in your own tests and read the published observations.",
            render_usage_html(report, fix_report, repair_coverage),
        ),
        "repairs.html": _repairs_table(entries, pairs),
        "messages.html": _page(
            "Find by message",
            "Look up a recorded tool message and open the observations that printed it.",
            render_messages(matrix, entries, _badge),
        ),
        "operations.html": _operations(matrix),
        "about.html": _about(),
    }
    for entry in entries:
        filename = f"defects/{entry.id}-{entry.slug}.vcf"
        pages[f"defects/{entry.id}.html"] = _defect(
            entry,
            filename,
            payloads["corpus/" + filename],
            base,
            matrix,
            tuple(pair for pair in pairs if pair.defect_id == entry.id),
        )
    payloads.update((name, page.encode("utf-8")) for name, page in pages.items())
    stylesheet = Path(__file__).with_name("site.css").read_text(encoding="utf-8")
    payloads["style.css"] = stylesheet.encode("utf-8")
    publish(out, payloads)
