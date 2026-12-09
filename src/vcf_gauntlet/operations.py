"""Read shell-free tool invocations from an operations TOML document."""

import re
import tomllib
from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    args: tuple[str, ...]
    stdout: str | None

    def template(self) -> dict[str, object]:
        step: dict[str, object] = {"args": list(self.args)}
        if self.stdout is not None:
            step["stdout"] = self.stdout
        return step


@dataclass(frozen=True)
class Operation:
    id: str
    tool: str
    version_command: tuple[str, ...]
    steps: tuple[Step, ...]
    output: str
    report_glob: str | None
    drop_lines: tuple[re.Pattern[str], ...]
    warning_pattern: re.Pattern[str]


def _string(value: object, key: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} must be a nonempty string")
    return value


def _args(value: object, key: str) -> tuple[str, ...]:
    if (
        not isinstance(value, list)
        or not value
        or not all(isinstance(arg, str) for arg in value)
        or not value[0]
    ):
        raise ValueError(f"{key} must be a nonempty argument list")
    return tuple(value)


def _step(value: object) -> Step:
    if not isinstance(value, dict) or value.keys() - {"args", "stdout"}:
        raise ValueError("a step must contain args and may set stdout")
    stdout = _string(value["stdout"], "stdout") if "stdout" in value else None
    return Step(_args(value.get("args"), "args"), stdout)


def _operation(fields: dict[str, object]) -> Operation:
    known = {
        "id",
        "tool",
        "version_command",
        "steps",
        "output",
        "report_glob",
        "drop_lines",
        "warning_pattern",
    }
    unknown = fields.keys() - known
    if unknown:
        raise ValueError(f"unknown operation fields: {sorted(unknown)}")
    steps = fields.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ValueError("steps must be a nonempty list")
    parsed_steps = tuple(_step(step) for step in steps)
    output = _string(fields.get("output"), "output")
    if output not in ("stdout", "none"):
        raise ValueError("output must be stdout or none")
    if output == "stdout" and parsed_steps[-1].stdout is not None:
        raise ValueError("last step cannot redirect stdout when output is stdout")
    drop = fields.get("drop_lines", [])
    if not isinstance(drop, list):
        raise ValueError("drop_lines must be a list of regular expressions")
    return Operation(
        id=_string(fields.get("id"), "id"),
        tool=_string(fields.get("tool"), "tool"),
        version_command=_args(fields.get("version_command"), "version_command"),
        steps=parsed_steps,
        output=output,
        report_glob=_string(fields["report_glob"], "report_glob")
        if "report_glob" in fields
        else None,
        drop_lines=tuple(
            re.compile(_string(pattern, "drop_lines")) for pattern in drop
        ),
        warning_pattern=re.compile(
            _string(
                fields.get("warning_pattern", r"(?i)warning|\[W::"), "warning_pattern"
            )
        ),
    )


def parse_operations(data: bytes) -> tuple[Operation, ...]:
    document = tomllib.loads(data.decode("utf-8"))
    entries = document.get("operation")
    if set(document) != {"operation"} or not isinstance(entries, list) or not entries:
        raise ValueError("expected one or more [[operation]] tables")
    by_id: dict[str, Operation] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("expected an operation table")
        try:
            operation = _operation(entry)
        except (ValueError, re.error) as error:
            raise ValueError(
                f"operation {entry.get('id', '(unnamed)')}: {error}"
            ) from error
        if operation.id in by_id:
            raise ValueError(f"duplicate operation id: {operation.id}")
        by_id[operation.id] = operation
    return tuple(by_id[key] for key in sorted(by_id))
