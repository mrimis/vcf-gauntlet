"""Run the bundled operations with available tools and compare with a recorded run."""

import hashlib
import json
import shutil
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from . import __version__, harness
from .catalogue import bundled_catalogue
from .compare import input_record_count
from .operations import Operation, command_lines, parse_operations
from .rerun_report import rerun_citation
from .results import load_results

_RESULT = ("status", "exit_code", "failed_step", "output")
_MESSAGES = ("warned", "stderr_tail", "report_head")
_FIELDS = (*_RESULT, "output_detail", *_MESSAGES)
_SITE = "https://mrimis.github.io/vcf-gauntlet/"


def _find_tool(
    operations: list[Operation], directory: Path, executables: dict[str, str]
) -> tuple[str | None, str]:
    """Return the selected version or the reason the version cannot be used."""
    first = operations[0]
    name = first.version_command[0].replace("{tools}", str(directory))
    programs = [name]
    for operation in operations:
        programs.extend(
            step.args[0].replace("{tools}", str(directory)) for step in operation.steps
        )
    for program in dict.fromkeys(programs):
        path = shutil.which(program)
        if path is None:
            return None, f"The program {program} is not on PATH."
        # Steps run from a fresh work directory. Preserve the original meaning
        # of a relative program name or a relative directory supplied on PATH.
        executables[program] = str(Path(path).absolute())
    try:
        code, version = harness.read_version_command(
            first, directory, None, executable=executables[name]
        )
    except OSError:
        return None, f"The program {name} could not be started."
    except subprocess.TimeoutExpired:
        reason = "did not finish in 60 seconds"
    else:
        if code:
            reason = f"ended with status {code}"
        elif version is None:
            reason = "printed no version"
        else:
            return version, ""
    return None, f"The program {name} is on PATH, but the version command {reason}."


def _same_output(recorded: object, yours: object) -> bool:
    if recorded is None or yours is None:
        return recorded is yours
    if not isinstance(recorded, dict) or not isinstance(yours, dict):
        return False
    if recorded.get("missing_output") and yours.get("missing_output"):
        return True
    digest = recorded.get("comparison_sha256")
    return isinstance(digest, str) and digest == yours.get("comparison_sha256")


def _result(
    operation: Operation,
    commands: list[str],
    case: harness.CorpusVCF,
    title: str | None,
    records: int,
    recorded: Mapping[str, object],
    yours: Mapping[str, object],
) -> dict[str, Any]:
    page = (
        f"defects/{case.defect_id}.html" if case.defect_id is not None else "base.html"
    )
    return {
        "operation": operation.id,
        "tool": operation.tool,
        "file": case.name,
        "defect_id": case.defect_id,
        "title": title,
        "commands": commands,
        "input_records": records,
        "same_result": all(recorded[k] == yours[k] for k in _RESULT),
        "same_output": _same_output(recorded["output_detail"], yours["output_detail"]),
        "same_messages": all(recorded[k] == yours[k] for k in _MESSAGES),
        "recorded": {k: recorded[k] for k in _FIELDS},
        "yours": {k: yours[k] for k in _FIELDS},
        "url": f"{_SITE}{page}#{operation.id}",
    }


def rerun(
    operations: Path,
    recorded: Path,
    corpus: Path,
    *,
    tools: Sequence[str] | None = None,
    timeout: float = 60.0,
) -> dict[str, Any]:
    """Compare one fresh execution of each selected operation and corpus file."""
    harness.validate_timeout(timeout)
    source = operations.read_bytes()
    environment = json.loads((recorded / "environment.json").read_bytes())
    if hashlib.sha256(source).hexdigest() != environment.get("operations_sha256"):
        raise ValueError("The record was not made with the commands of this version.")
    plan = parse_operations(source)
    matrix = load_results(recorded)
    groups: dict[str, list[Operation]] = {}
    for operation in plan:
        groups.setdefault(operation.tool, []).append(operation)
    if matrix.operation_tools != {op.id: op.tool for op in plan}:
        raise ValueError("The record was not made with the commands of this version.")
    names = sorted(groups)
    asked = list(dict.fromkeys(tools)) if tools is not None else None
    for name in asked or ():
        if name not in groups:
            raise ValueError(
                f"Unknown tool: {name}. The tools of the table are: {', '.join(names)}."
            )

    inputs = harness.read_corpus(corpus)
    cases = (inputs.base, *inputs.others)
    if matrix.files != {case.name: case.defect_id for case in cases}:
        raise ValueError("The record was not made with the test files of this version.")
    hashes = {case.name: hashlib.sha256(case.data).hexdigest() for case in cases}
    counts = {case.name: input_record_count(case.data) for case in cases}
    titles = {entry.id: entry.title for entry in bundled_catalogue()}
    directory = operations.parent.resolve()
    found: dict[str, dict[str, Any]] = {}
    not_run = []
    executables: dict[str, str] = {}
    for name in names:
        if asked is not None and name not in asked:
            continue
        version, reason = _find_tool(groups[name], directory, executables)
        if version is None:
            not_run.append({"tool": name, "reason": reason})
        else:
            found[name] = {
                "tool": name,
                "version": version,
                "recorded_version": matrix.versions[name],
                "runs": 0,
                "recorded_result": 0,
                "other_result": 0,
                "other_output": 0,
                "other_messages": 0,
            }

    results = []
    for operation in plan:
        if operation.tool not in found:
            continue
        summary = found[operation.tool]
        version = summary["version"]
        print(f"{operation.id}: {len(cases)} runs with {version}", file=sys.stderr)
        clean = None
        commands = command_lines([step.template() for step in operation.steps])
        for case in cases:
            baseline = matrix.rows[case.name, operation.id]
            if hashes[case.name] != baseline["input_sha256"]:
                raise ValueError(
                    "The record was not made with the test files of this version."
                )
            with TemporaryDirectory(prefix="vcf-gauntlet-") as scratch:
                row, output = harness.run_once(
                    operation,
                    version,
                    case,
                    inputs,
                    clean,
                    Path(scratch).resolve(),
                    directory,
                    timeout,
                    executables=executables,
                )
            if case is inputs.base:
                clean = output
            result = _result(
                operation,
                commands,
                case,
                titles.get(case.defect_id) if case.defect_id else None,
                counts[case.name],
                baseline,
                row,
            )
            results.append(result)
            summary["runs"] += 1
            if result["same_result"]:
                summary["recorded_result"] += 1
                summary["other_output"] += not result["same_output"]
                summary["other_messages"] += not result["same_messages"]
            else:
                summary["other_result"] += 1
    other = sum(tool["other_result"] for tool in found.values())
    return {
        "tool": "vcf-gauntlet",
        "version": __version__,
        "command": "rerun",
        "test_files": len(cases),
        "asked": asked,
        "table_tools": len(groups),
        "runs": len(results),
        "other_result": other,
        "tools": list(found.values()),
        "not_run": not_run,
        "results": results,
        "citation": rerun_citation(
            [tool["version"] for tool in found.values()],
            len(cases),
            len(results),
            other,
        ),
    }


def exit_status(report: dict[str, Any]) -> int:
    if not report["runs"]:
        return 2
    return int(report["other_result"] != 0)
