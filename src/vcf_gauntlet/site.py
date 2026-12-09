"""Render an offline, text-only website from the catalogue, corpus and observations."""

import difflib
import re
from html import escape
from pathlib import Path
from shlex import join
from urllib.parse import quote, urlsplit

from . import __version__
from ._site_files import GENERATOR, corpus_downloads, publish
from .catalogue import Defect, bundled_catalogue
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

_MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*"
_DATE = re.compile(
    rf"\b(?:\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}} {_MONTH} \d{{4}}|{_MONTH} \d{{1,2}},? \d{{4}})\b",
    re.I,
)
_QUOTED_PATH = re.compile(r"""(["'])(?:/(?!/)|[A-Za-z]:[\\/]|\\\\)[^"'\n]+\1""")
_ABSOLUTE_PATH = re.compile(
    r"""(?<![\w./}<\-])(?:[A-Za-z]:[\\/]|\\\\|/(?![ /]))[^\s"'<>]+"""
)


def _text(value: str) -> str:
    """Escape recorded text and replace machine paths and calendar dates for display."""
    value = _QUOTED_PATH.sub(r"\1{path}\1", value)
    value = _ABSOLUTE_PATH.sub("{path}", value)
    return escape(_DATE.sub("{date}", value))


def _version(value: str) -> str:
    # Preserve the version identifier when an upstream tool appends its build date.
    value = re.sub(r"\s*\(" + _DATE.pattern + r"\)", "", value, flags=re.I)
    return _text(value)


def _page(title: str, body: str, *, nested: bool = False) -> str:
    root = "../" if nested else ""
    links = (
        ("Overview", "index.html"),
        ("Results", "index.html#results"),
        ("Operations", "operations.html"),
        ("About", "about.html"),
    )
    nav = "".join(f'<a href="{root}{url}">{name}</a>' for name, url in links)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
{GENERATOR}
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_text(title)} · vcf-gauntlet</title>
<link rel="stylesheet" href="{root}style.css">
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="mast"><div class="wrap bar">
<a class="brand" href="{root}index.html"><span class="mark" aria-hidden="true"></span>vcf-gauntlet</a>
<nav aria-label="Main navigation">{nav}</nav>
</div></header>
<main id="main" class="wrap" tabindex="-1">{body}</main>
</body>
</html>
"""


def _badge(value: str, tone: str) -> str:
    return f'<span class="badge" data-tone="{escape(tone, quote=True)}">{_text(value)}</span>'


def _table(
    headers: tuple[str, ...], rows: list[str], label: str, attrs: str = ""
) -> str:
    headings = "".join(f'<th scope="col">{_text(h)}</th>' for h in headers)
    return (
        f'<div class="table-box" role="region" aria-label="{_text(label)}" tabindex="0">'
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
    return f'<a class="id-link" href="defects/{escape(entry.id)}.html">{_text(entry.id)}</a>'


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
        f"<div><dt>{_badge(label, tones.get(label, 'neutral'))}</dt><dd>{_text(description)}</dd></div>"
        for label, description in LEGEND
    )
    return f'<section id="legend"><h2>Legend</h2><p>{_text(CORE_DESCRIPTION)}</p><dl class="legend">{definitions}</dl></section>'


def _index(matrix: Results, entries: tuple[Defect, ...]) -> str:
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
        f"""<div class="intro"><h1>VCF compatibility corpus</h1>
<p>This public corpus pairs small VCF files with known defects and a clean answer key. The tables record how real tools respond to each file.</p></div>
<dl id="counts" class="counts">{stats}</dl>
<section id="defects"><h2>Defect summary</h2><p>Counts show operations per defect. The non-zero exit group includes signals and timeouts.</p>"""
    ]
    rows = []
    for entry, totals in summary_rows(matrix, entries):
        rows.append(
            _row(
                _defect_link(entry),
                [
                    _text(entry.title),
                    _text(entry.category),
                    _text(entry.spec_validity),
                    *(str(total) for total in totals),
                ],
                f'data-defect="{escape(entry.id)}"',
            )
        )
    body.append(
        _table(
            ("ID", "Title", "Category", "Spec validity", *GROUP_LABELS),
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
                first = '<a href="corpus/base.vcf">base.vcf</a>'
                title = "Clean base"
            else:
                entry = by_id[defect_id]
                first = _defect_link(entry)
                title = _text(entry.title)
            cells = [title]
            for op in columns:
                result = matrix.rows[file, op]
                tone = (
                    result["output"]
                    if result["status"] == "exit0"
                    else result["status"]
                )
                cells.append(_badge(cell_label(result), tone))
            rows.append(_row(first, cells))
        body.append(f"<h3>{_text(tool)}</h3>")
        body.append(
            _table(
                ("File", "Title", *columns), rows, tool, f'data-tool="{_text(tool)}"'
            )
        )
    body.extend(
        ["</section>", _legend(), '<section id="versions"><h2>Tool versions</h2>']
    )
    body.append(
        _table(
            ("Tool", "Version line"),
            [
                _row(_text(tool), [f"<code>{_version(version)}</code>"])
                for tool, version in matrix.versions.items()
            ],
            "Tool versions",
        )
    )
    return _page("VCF compatibility corpus", "".join(body) + "</section>")


def _commands(steps: list[dict[str, object]]) -> str:
    commands = []
    for step in steps:
        args = step["args"]
        if not isinstance(args, list) or not all(isinstance(arg, str) for arg in args):
            raise ValueError("Operation command arguments must be strings")
        line = join(args)
        if step.get("stdout"):
            line += " > " + join([str(step["stdout"])])
        commands.append(line)
    return '<pre class="commands"><code>' + _text("\n".join(commands)) + "</code></pre>"


def _operations(matrix: Results) -> str:
    body = ["<h1>Operations</h1>"]
    file = next(iter(matrix.files))
    for tool, version in matrix.versions.items():
        body.append(
            f'<section><h2>{_text(tool)}</h2><p class="version">{_version(version)}</p>'
        )
        for op, name in matrix.operation_tools.items():
            if name == tool:
                row = matrix.rows[file, op]
                body.append(f"<h3>{_text(op)}</h3>{_commands(row['steps'])}")
        body.append("</section>")
    return _page("Operations", "".join(body))


def _changes(before: bytes, after: bytes) -> str:
    # Keeping terminators makes an otherwise identical final line visible in
    # VG020 and exposes every changed line in the CRLF case.
    old = before.splitlines(keepends=True)
    new = after.splitlines(keepends=True)
    changes = difflib.SequenceMatcher(None, old, new, autojunk=False)
    before_lines: list[bytes] = []
    after_lines: list[bytes] = []
    for tag, a, b, c, d in changes.get_opcodes():
        if tag != "equal":
            before_lines.extend(old[a:b])
            after_lines.extend(new[c:d])
    endings_changed = any(
        not line.endswith(b"\n") or line.endswith(b"\r\n")
        for line in before_lines + after_lines
    )
    panels = []
    for label, lines in (("Before", before_lines), ("After", after_lines)):
        displayed = []
        for line in lines[:12]:
            value = (
                line.removesuffix(b"\n")
                .removesuffix(b"\r")
                .decode("utf-8", errors="replace")
            )
            if endings_changed:
                ending = (
                    "CRLF"
                    if line.endswith(b"\r\n")
                    else "LF"
                    if line.endswith(b"\n")
                    else "no final LF"
                )
                value += f" [{ending}]"
            displayed.append(value)
        omission = len(lines) - len(displayed)
        panels.append(
            f"<div><h3>{label}</h3><pre><code>{_text(chr(10).join(displayed))}</code></pre>"
            f"<p>{omission} line{'s' if omission != 1 else ''} omitted</p></div>"
        )
    return (
        '<section id="changes"><h2>Changed lines</h2><div class="diff">'
        + "".join(panels)
        + "</div></section>"
    )


def _defect(
    entry: Defect, filename: str, contents: bytes, base: bytes, matrix: Results
) -> str:
    facts = (
        ("Category", entry.category),
        ("Spec validity", entry.spec_validity),
        ("Repairable", entry.repairable),
        ("Needs reference", "yes" if entry.needs_reference else "no"),
    )
    body = [
        f'<div class="intro"><span class="identifier">{_text(entry.id)}</span><h1>{_text(entry.title)}</h1>'
        f'<p>{_text(entry.summary)}</p></div><dl class="facts">'
    ]
    body.extend(
        f"<div><dt>{name}</dt><dd>{_text(value)}</dd></div>" for name, value in facts
    )
    body.append("</dl>")
    if entry.spec_note:
        body.append(f'<p class="spec-note">{_text(entry.spec_note)}</p>')
    if entry.sources:
        links = []
        for url in entry.sources:
            parsed = urlsplit(url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError(f"Invalid source URL for {entry.id}")
            label = parsed.path.rsplit("/", 1)[-1] or parsed.netloc
            links.append(f'<a href="{escape(url, quote=True)}">{_text(label)}</a>')
        body.append('<p class="sources">Sources · ' + " · ".join(links) + "</p>")
    body.append(
        f'<p class="downloads"><a download href="../corpus/{quote(filename)}">Download defect VCF</a>'
        ' <a download href="../corpus/base.vcf">Download clean base</a></p>'
    )
    body.append(_changes(base, contents))
    body.append('<section id="observations"><h2>Observations</h2>')
    for op in matrix.operation_tools:
        row = matrix.rows[filename, op]
        body.append(
            f'<article class="observation" data-operation="{_text(op)}"><h3>{_text(op)}</h3>'
            f'<p class="version">{_version(row["tool_version"])}</p>{_commands(row["steps"])}<dl class="facts">'
        )
        body.append(
            f"<div><dt>Status</dt><dd>{_badge(row['status'], row['status'])}</dd></div>"
            f"<div><dt>Exit code</dt><dd>{_text(str(row['exit_code']) if row['exit_code'] is not None else 'None')}</dd></div>"
            f"<div><dt>Output class</dt><dd>{_badge(row['output'], row['output'])}</dd></div>"
            f"<div><dt>Warned</dt><dd>{'yes' if row['warned'] else 'no'}</dd></div></dl>"
        )
        for label, key in (
            ("Stderr tail", "stderr_tail"),
            ("Report head", "report_head"),
        ):
            body.append(f"<h4>{label}</h4>")
            body.append(
                "<pre><code>" + _text("\n".join(row[key])) + "</code></pre>"
                if row[key]
                else '<p class="empty">None</p>'
            )
        body.append("</article>")
    return _page(
        f"{entry.id} · {entry.title}", "".join(body) + "</section>", nested=True
    )


def _about() -> str:
    return _page(
        "About",
        f"""<h1>About the corpus</h1>
<section><h2>Reading an observation</h2>
<p>Each cell records one command or command sequence on one VCF file with one tool version. The harness runs it twice in separate work directories and requires the two observations to agree. A cell is an observation, not a verdict on a tool.</p>
<p><code>exit0</code> means every step returned zero. <code>nonzero</code> records a nonzero exit code, <code>signal</code> records termination by a signal, and <code>timeout</code> records a step exceeding its time limit. Execution stops at the first unsuccessful step.</p>
<p>After a successful VCF-producing operation, the harness compares the output with the input, the clean base and, for a defect, the same operation’s output on the clean base. A full match requires equal record fields and equal contig IDs, lengths and order. The two alleles in an unphased diploid genotype can appear in either order.</p>
<p>If there is no full match, the harness compares the core fields with the input and then the clean base, in record order. {_text(CORE_DESCRIPTION)} An operation with no VCF output or an unsuccessful operation has output class <code>none</code>.</p>
<p>A warning marker <code>(w)</code> means that a retained stderr or report line matched the operation’s warning pattern. The published excerpts contain the last three stderr lines and the first three report lines. The site displays calendar dates and absolute machine paths as placeholders.</p>
</section><section><h2>Corpus files</h2><p>Each defect page includes a download of its VCF. The clean base and support files are available here.</p><ul class="file-list">
{"".join(f'<li><a download href="corpus/{name}">{name}</a></li>' for name in ("base.vcf", "reference.fa", "reference.fa.fai", "reference.dict", "samples.psam", "manifest.json"))}
</ul></section><section><h2>Licences</h2><p>The code is licensed under the <a href="https://opensource.org/license/mit/">MIT License</a>. The corpus, catalogue and results use <a href="https://creativecommons.org/licenses/by/4.0/">Creative Commons Attribution 4.0 International</a>.</p>
</section><section><h2>How to cite</h2><p>Mrinal Mishra. <cite>vcf-gauntlet: a test corpus of VCF files with known defects and observed tool behaviour</cite>. Version {escape(__version__)}. <a href="https://github.com/mrimis/vcf-gauntlet">mrimis/vcf-gauntlet</a>.</p></section>""",
    )


def write_site(results: Path, corpus: Path, out: Path) -> None:
    """Write the self-contained static site, preserving the bytes of its downloads."""
    matrix = load_results(results)
    entries = bundled_catalogue()
    destination = out.resolve()
    for source in (corpus.resolve(), results.resolve()):
        if destination.is_relative_to(source) or source.is_relative_to(destination):
            raise ValueError(
                "Site output must be separate from the corpus and results directories"
            )
    payloads = corpus_downloads(corpus, entries, matrix)
    pages = {
        "index.html": _index(matrix, entries),
        "operations.html": _operations(matrix),
        "about.html": _about(),
    }
    base = payloads["corpus/base.vcf"]
    for entry in entries:
        filename = f"defects/{entry.id}-{entry.slug}.vcf"
        pages[f"defects/{entry.id}.html"] = _defect(
            entry, filename, payloads["corpus/" + filename], base, matrix
        )
    payloads.update((name, page.encode("utf-8")) for name, page in pages.items())
    stylesheet = Path(__file__).with_name("site.css").read_text(encoding="utf-8")
    payloads["style.css"] = stylesheet.encode("utf-8")
    publish(out, payloads)
