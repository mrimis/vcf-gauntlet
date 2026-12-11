"""Render an index of the exact lines retained from each tool."""

import hashlib
import json
from collections.abc import Callable
from html import escape
from typing import Any
from urllib.parse import quote

from .catalogue import Defect
from .results import Results, has_script_report


def retained_lines(row: dict[str, Any]) -> set[str]:
    """Return the distinct lines of this observation that belong in the message index."""
    lines: set[str] = set(row["stderr_tail"])
    if not has_script_report(row):
        lines.update(row["report_head"])
    return lines


def message_id(tool: str, line: str) -> str:
    pair = json.dumps([tool, line], ensure_ascii=False, separators=(",", ":"))
    return "message-" + hashlib.sha256(pair.encode("utf-8")).hexdigest()


def render_messages(
    matrix: Results, entries: tuple[Defect, ...], badge: Callable[[str, str], str]
) -> str:
    """Return the message index body with links to each contributing observation."""
    titles = {entry.id: entry.title for entry in entries}
    by_tool: dict[str, dict[str, list[str]]] = {tool: {} for tool in matrix.versions}
    base_lines: dict[str, set[str]] = {tool: set() for tool in matrix.versions}
    for (file, op), row in matrix.rows.items():
        tool = row["tool"]
        lines = retained_lines(row)
        defect_id = matrix.files[file]
        if defect_id is None:
            base_lines[tool].update(lines)
            page, title = "base.html", "Clean base"
        else:
            page = f"defects/{quote(defect_id, safe='')}.html"
            title = f"{defect_id} · {titles[defect_id]}"
        href = page + "#" + quote(op, safe="")
        status = badge(row["status"], row["status"])
        link = (
            f'<li><a href="{href}"><code>{escape(op)}</code> · '
            f"<code>{escape(file)}</code> · {escape(title)}</a> {status}</li>"
        )
        for line in lines:
            by_tool[tool].setdefault(line, []).append(link)

    body = [
        '<div class="intro"><h1>Find by message</h1>'
        "<p>This index lists the lines that each tool printed during the corpus runs. "
        "For each run, the harness keeps only the last three stderr lines and the first "
        "three report lines. A line printed for the clean base as well does not point "
        "to a defect. A report that one of this project's own scripts writes is left out. "
        "The page of the file shows it. To look up a message of your own in these lines, "
        'use the command <a href="use.html#explain">vcf-gauntlet explain</a>.</p></div>'
    ]
    tool_ids = {tool: "tool-" + quote(tool, safe="") for tool in by_tool}
    links = " ".join(
        f'<a href="#{quote(anchor)}">{escape(tool)}</a>'
        for tool, anchor in tool_ids.items()
    )
    body.append(f'<p class="tool-jumps">{links}</p>')
    for tool, messages in by_tool.items():
        body.append(f'<section id="{tool_ids[tool]}"><h2>{escape(tool)}</h2>')
        groups = (
            ("Printed only for defect files", messages.keys() - base_lines[tool]),
            ("Printed for the clean base as well", base_lines[tool]),
        )
        for heading, group in groups:
            body.append(f'<h3>{heading}</h3><ul class="message-list">')
            for line in sorted(group):
                anchor = message_id(tool, line)
                body.append(
                    f'<li id="{anchor}"><pre><a href="#{anchor}" title="Link to this message">'
                    f'<code>{escape(line)}</code></a></pre><ul class="message-runs">'
                    + "".join(messages[line])
                    + "</ul></li>"
                )
            body.append("</ul>")
            if not group:
                body.append('<p class="empty">None</p>')
        body.append("</section>")
    return "".join(body)
