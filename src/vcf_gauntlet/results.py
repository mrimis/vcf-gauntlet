"""Render the observation matrix from a completed harness run."""

import json
from pathlib import Path

_SUCCESS = {
    "equals_input": "same as input",
    "equals_base": "clean base",
    "equals_clean_run": "as clean run",
    "core_input": "input variants",
    "core_base": "clean variants",
    "differs": "differs",
    "none": "ok",
}


def _cell(row: dict[str, object]) -> str:
    status = row["status"]
    if status == "exit0":
        output = str(row["output"])
        if output not in _SUCCESS:
            raise ValueError(f"unknown output class: {output}")
        label = _SUCCESS[output]
    elif status == "timeout":
        label = "timeout"
    elif status in ("nonzero", "signal"):
        code = row["exit_code"]
        if not isinstance(code, int):
            raise ValueError(f"{status} requires an integer exit code")
        label = f"signal {abs(code)}" if status == "signal" else f"exit {code}"
    else:
        raise ValueError(f"unknown observation status: {status}")
    return label + (" (w)" if row["warned"] else "")


def _table_row(values: list[str]) -> str:
    cells = []
    for value in values:
        value = value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        cells.append(value.replace("\\", "\\\\").replace("|", "\\|"))
    return "| " + " | ".join(cells) + " |"


def write_results(directory: Path, out: Path) -> None:
    """Write one column per operation and one row per corpus VCF."""
    cells: dict[tuple[str, str], str] = {}
    files: dict[str, str | None] = {}
    versions: dict[str, str] = {}
    operation_tools: dict[str, str] = {}
    path = directory / "observations.jsonl"
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        file, operation = row["file"], row["operation"]
        if (file, operation) in cells:
            raise ValueError(f"duplicate observation for {file}, {operation}")
        cells[file, operation] = _cell(row)
        if files.setdefault(file, row["defect_id"]) != row["defect_id"]:
            raise ValueError(f"inconsistent defect ID for {file}")
        tool, version = row["tool"], row["tool_version"]
        if operation_tools.setdefault(operation, tool) != tool:
            raise ValueError(f"inconsistent tool for {operation}")
        if versions.setdefault(tool, version) != version:
            raise ValueError(f"inconsistent tool version for {tool}")
    if not cells:
        raise ValueError(f"no observations in {path}")
    lines = ["# Results"]
    ordered_files = sorted(files, key=lambda name: (files[name] is not None, name))
    for tool in sorted(versions):
        columns = sorted(op for op, name in operation_tools.items() if name == tool)
        lines.extend(
            [
                "",
                f"## {tool}",
                "",
                _table_row(["Corpus file", *columns]),
                _table_row(["---"] * (len(columns) + 1)),
            ]
        )
        for file in ordered_files:
            for operation in columns:
                if (file, operation) not in cells:
                    raise ValueError(f"missing observation for {file}, {operation}")
            lines.append(
                _table_row([files[file] or file, *(cells[file, op] for op in columns)])
            )
    lines.extend(
        [
            "",
            "## Legend",
            "",
            "The core fields are CHROM, POS, REF, ALT and each sample’s GT. "
            "Allele order within an unphased genotype is interchangeable.",
            "",
            "* **same as input**: The output records and contig declarations match the input.",
            "* **clean base**: The output matches the clean base.",
            "* **as clean run**: The output matches this operation’s output on the clean base.",
            "* **input variants**: The core fields of each record match the input in order.",
            "* **clean variants**: The core fields of each record match the clean base in order.",
            "* **differs**: The output meets none of the matching criteria.",
            "* **ok**: The operation exited with code 0 and has no VCF output.",
            "* **exit N**: A step exited with the nonzero code N.",
            "* **signal N**: Signal N terminated a step.",
            "* **timeout**: A step exceeded its time limit.",
            "* **(w)**: A kept stderr or report line matched the operation’s warning pattern.",
            "",
            "## Tool versions",
            "",
        ]
    )
    lines.extend(f"* **{tool}**: {versions[tool]}" for tool in sorted(versions))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
