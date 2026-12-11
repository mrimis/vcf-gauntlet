"""Build a message lookup report and render its plain-text edition."""

from typing import TypedDict

from . import __version__
from .catalogue import Defect
from .check_report import cite_text
from .message_lookup import (
    MESSAGE_INDEX_URL,
    MessageIndex,
    RecordedMatch,
    collapse_line,
    line_form,
)
from .results import Results

_LINE_LIMIT = 10_000
_LIMITS = (
    "Limits: the record keeps the last three stderr lines and the first three report "
    "lines of each run, on small test files with one defect each. The same message, "
    "and still more a similar one, can have another cause in your file. Most messages "
    "of a tool are not in the record."
)


class Message(TypedDict):
    message: str
    lines: int
    match: str
    matches: list[RecordedMatch]


class ExplainReport(TypedDict):
    tool: str
    version: str
    command: str
    lines: int
    lines_left_out: int
    kinds: int
    matched: int
    messages: list[Message]
    citation: dict[str, str]


def explain(text: str, record: Results, catalogue: tuple[Defect, ...]) -> ExplainReport:
    """Look up each distinct input form once, preserving the order in the input."""
    lines = text.splitlines()
    left_out = max(0, len(lines) - _LINE_LIMIT)
    index = MessageIndex(record, catalogue)
    by_form: dict[tuple[str, ...], Message] = {}
    for line in lines[left_out:]:
        collapsed = collapse_line(line)
        form = line_form(collapsed)
        if not form or form == ("<v>",):
            continue
        if form in by_form:
            by_form[form]["lines"] += 1
        else:
            match, matches = index.match(form)
            by_form[form] = Message(
                message=collapsed, lines=1, match=match, matches=matches
            )
    if not by_form:
        raise ValueError("The input holds no line with a word.")
    messages = list(by_form.values())
    return ExplainReport(
        tool="vcf-gauntlet",
        version=__version__,
        command="explain",
        lines=sum(item["lines"] for item in messages),
        lines_left_out=left_out,
        kinds=len(messages),
        matched=sum(bool(item["matches"]) for item in messages),
        messages=messages,
        citation={"cite": cite_text()},
    )


def _result(report: ExplainReport) -> str:
    kinds, matched = report["kinds"], report["matched"]
    if kinds == 1:
        subject = "this line" if report["lines"] == 1 else "these lines"
    else:
        count = str(matched) if matched else "any"
        subject = f"{count} of the {kinds} kinds of lines"
    match = "a match" if matched else "no match"
    return f"RESULT: the record has {match} for {subject}."


def _headline(match: str, count: int) -> str:
    if match == "same":
        return "  The record holds this message, apart from names and numbers."
    if match == "part":
        phrase = (
            "a longer or shorter form"
            if count == 1
            else f"{count} longer or shorter forms"
        )
        return f"  The record holds {phrase} of this message."
    phrase = "a similar message" if count == 1 else f"{count} similar messages"
    return f"  The record holds {phrase}."


def _message_block(item: Message) -> list[str]:
    lines = ["MESSAGE", "  " + item["message"]]
    if item["lines"] > 1:
        lines.append(
            f"  {item['lines']} lines of this kind were read. This is the first."
        )
    count = len(item["matches"])
    lines.append(_headline(item["match"], count))
    indent = "     " if count > 1 else "  "
    for number, match in enumerate(item["matches"], start=1):
        prefix = f"  {number}. " if count > 1 else "  "
        lines.append(prefix + "Recorded line: " + match["recorded_line"])
        if item["match"] == "similar":
            lines.append(f"{indent}Score: {match['score']:.2f} of 1")
        for tool in match["tools"]:
            operations = ", ".join(tool["operations"])
            lines.append(f"{indent}Printed by: {tool['version']} ({operations})")
        if match["clean_file"]:
            lines.append(
                indent
                + "Printed for the clean file as well. A line of this kind does not point to a defect."
            )
        else:
            lines.append(indent + "Test files with this message:")
            lines.extend(
                f"{indent}  {row['id']} {row['title']}" for row in match["defects"]
            )
        lines.append(indent + "More: " + match["url"])
    return lines


def render_report(report: ExplainReport) -> str:
    lines = [f"vcf-gauntlet explain, version {report['version']}"]
    if left_out := report["lines_left_out"]:
        unit = "line was" if left_out == 1 else "lines were"
        lines.append(
            f"Only the last {_LINE_LIMIT} lines were read. {left_out} earlier {unit} left out."
        )
    if report["lines"] > 1:
        unit = "kind" if report["kinds"] == 1 else "kinds"
        lines.append(
            f"Lines read: {report['lines']}, of {report['kinds']} {unit}. "
            "Lines of one kind differ only in names and numbers."
        )
    lines.extend(["", _result(report), ""])
    unmatched = []
    for item in report["messages"]:
        if item["matches"]:
            lines.extend(_message_block(item))
            lines.append("")
        else:
            unmatched.append(item["message"])
    if report["kinds"] > 1 and unmatched:
        lines.append(f"NO MATCH ({len(unmatched)})")
        lines.extend("  " + line for line in unmatched[:10])
        if len(unmatched) > 10:
            lines.append(
                f"  and {len(unmatched) - 10} more. The JSON report lists every line. Write it with --json."
            )
        lines.append("")
    if any(
        match["defects"] for item in report["messages"] for match in item["matches"]
    ):
        lines.append(
            "Next step: vcf-gauntlet check YOUR.vcf looks for these defects in your own file."
        )
    if unmatched:
        lines.append("All recorded lines: " + MESSAGE_INDEX_URL)
    lines.extend(["Cite: " + report["citation"]["cite"], _LIMITS])
    return "\n".join(lines) + "\n"
