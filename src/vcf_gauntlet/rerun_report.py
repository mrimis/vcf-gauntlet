"""Describe how runs with local tools compare with the published observations."""

from typing import Any

from . import CITATION_URL, __version__
from .check_report import cite_text
from .results import GROUP_COUNT_LABELS, GROUP_TITLES, SUCCESS_LABELS, summary_group

_GROUP_DESCRIPTIONS = dict(zip(GROUP_TITLES, GROUP_COUNT_LABELS, strict=True))
_LIMITS = (
    "Limits: each command ran once, on the small test files of the corpus. "
    "Another result does not say which of the two results is right. "
    "The record was made on Linux. Your own files may behave differently."
)


def rerun_citation(
    versions: list[str], test_files: int, runs: int, other_result: int
) -> dict[str, str | None]:
    methods = None
    if runs:
        names = (
            ", ".join(versions[:-1]) + " and " + versions[-1]
            if len(versions) > 1
            else versions[0]
        )
        methods = (
            f"The recorded commands of vcf-gauntlet {__version__} ({CITATION_URL}) "
            f"were run again with {names} on its {test_files} test files. "
            f"{runs - other_result} of {runs} runs gave the recorded result."
        )
    return {"cite": cite_text(), "methods": methods}


def _outcome(row: dict[str, Any], input_records: int, steps: int) -> str:
    status = row["status"]
    if status == "exit0":
        group = summary_group(row)
        text = _GROUP_DESCRIPTIONS[group]
        if group == "other":
            text += f" ({SUCCESS_LABELS[row['output']]})"
        detail = row["output_detail"]
        if detail is not None and detail.get("record_count") is not None:
            text += f". Records: {input_records} in the input, {detail['record_count']} in the output"
        return text

    step = f", step {row['failed_step']} of {steps}" if steps > 1 else ""
    if status == "nonzero":
        return f"Stopped with an error (exit code {row['exit_code']}{step})"
    if status == "signal":
        return f"Stopped by signal {abs(row['exit_code'])}{step}"
    if status == "timeout":
        return "Did not finish within the time limit" + step
    raise ValueError(f"unknown observation status: {status}")


def _different_run(run: dict[str, Any]) -> list[str]:
    file = (
        f"{run['defect_id']} {run['title']}" if run["defect_id"] else "the clean file"
    )
    steps = len(run["commands"])
    records = run["input_records"]
    lines = [
        f"{run['operation']} on {file}",
        *("  Command: " + command for command in run["commands"]),
        "  Recorded: " + _outcome(run["recorded"], records, steps),
        "  Yours: " + _outcome(run["yours"], records, steps),
    ]
    if tail := run["yours"]["stderr_tail"]:
        lines.append("  Last lines of your run:")
        lines.extend("    " + line for line in tail)
    lines.append("  More: " + run["url"])
    return lines


def _tool_lines(tool: dict[str, Any]) -> list[str]:
    lines = [tool["tool"], "  Yours: " + tool["version"]]
    if tool["version"] == tool["recorded_version"]:
        lines[-1] += " (the recorded version)"
    else:
        lines.append("  Recorded: " + tool["recorded_version"])
    n = tool["runs"]
    same = tool["recorded_result"]
    unit = "run" if n == 1 else "runs"
    lines.append(
        f"  {n} {unit}: {same} with the recorded result, {tool['other_result']} with another result."
    )
    if tool["other_output"] or tool["other_messages"]:
        lines.append(
            f"  Of the {same}: {tool['other_output']} wrote other output, "
            f"{tool['other_messages']} printed other messages."
        )
    return lines


def render_rerun(report: dict[str, Any]) -> str:
    runs = report["runs"]
    different = report["other_result"]
    defects = report["test_files"] - 1
    tools = report["tools"]
    asked = report["asked"]
    scope = (
        str(report["table_tools"])
        if asked is None
        else f"{len(asked)} named with --tool"
    )
    if different:
        result = f"{different} of {runs} runs gave another result than the record."
    elif runs:
        result = f"all {runs} runs gave the recorded result."
    else:
        result = "no command was run."
    lines = [
        f"vcf-gauntlet rerun, version {report['version']}",
        f"Test files: {report['test_files']} (the clean file and {defects} defect {'file' if defects == 1 else 'files'})",
        f"Tools found: {len(tools)} of {scope}",
        "",
        "RESULT: " + result,
        "",
    ]
    if tools:
        lines.append("TOOLS")
        for tool in tools:
            lines.extend(_tool_lines(tool))
        lines.append("")

    if different:
        lines.append(f"ANOTHER RESULT ({different})")
        for run in report["results"]:
            if not run["same_result"]:
                lines.extend(_different_run(run))
        lines.append("")

    outputs: dict[str, list[str]] = {}
    for run in report["results"]:
        if run["same_result"] and not run["same_output"]:
            outputs.setdefault(run["operation"], []).append(
                run["defect_id"] or "the clean file"
            )
    if outputs:
        lines.extend(
            [
                f"SAME RESULT, OTHER OUTPUT ({sum(map(len, outputs.values()))})",
                "  The records or the ##contig lines of these outputs differ from the recorded outputs.",
                *(f"  {op}: {', '.join(files)}" for op, files in outputs.items()),
                "",
            ]
        )
    if messages := sum(tool["other_messages"] for tool in tools):
        lines.extend(
            [
                f"SAME RESULT, OTHER MESSAGES ({messages})",
                "  The JSON report lists the recorded lines and your lines for every run. Write it with --json.",
                "",
            ]
        )
    if missing := report["not_run"]:
        lines.extend(
            [
                f"NOT RUN ({len(missing)})",
                *(f"  {tool['tool']}: {tool['reason']}" for tool in missing),
                "",
            ]
        )
    lines.append("Cite: " + report["citation"]["cite"])
    if report["citation"]["methods"] is not None:
        lines.append("For a methods section: " + report["citation"]["methods"])
    lines.append(_LIMITS)
    return "\n".join(lines) + "\n"
