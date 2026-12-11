"""Read shell-free tool invocations from an operations TOML document."""

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from .catalogue import bundled_catalogue

ENV_NAME = re.compile(r"[a-z0-9-]+")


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
    version_pattern: re.Pattern[str] | None
    steps: tuple[Step, ...]
    output: str
    output_file: str | None
    report_glob: str | None
    keep_lines: tuple[re.Pattern[str], ...] | None
    drop_lines: tuple[re.Pattern[str], ...]
    substitutions: tuple[tuple[re.Pattern[str], str], ...]
    warning_pattern: re.Pattern[str]
    env: str | None = None


@dataclass(frozen=True)
class Repair:
    operation: Operation
    title: str
    defects: tuple[str, ...]

    @property
    def id(self) -> str:
        return self.operation.id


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


def _patterns(value: object, key: str) -> tuple[re.Pattern[str], ...]:
    if not isinstance(value, list):
        raise ValueError(f"{key} must be a list of regular expressions")
    return tuple(re.compile(_string(pattern, key)) for pattern in value)


def _substitutions(value: object) -> tuple[tuple[re.Pattern[str], str], ...]:
    if not isinstance(value, list):
        raise ValueError(
            "substitutions must be a list of pattern and replacement pairs"
        )
    pairs: list[tuple[re.Pattern[str], str]] = []
    for pair in value:
        if not isinstance(pair, list) or len(pair) != 2 or not isinstance(pair[1], str):
            raise ValueError(
                "each substitution needs a pattern and a replacement string"
            )
        pattern = re.compile(_string(pair[0], "substitutions"))
        pattern.sub(pair[1], "")  # Validate backreferences before running any tools.
        pairs.append((pattern, pair[1]))
    return tuple(pairs)


def _operation(fields: dict[str, object]) -> Operation:
    known = {
        "id",
        "tool",
        "env",
        "version_command",
        "version_pattern",
        "steps",
        "output",
        "output_file",
        "report_glob",
        "drop_lines",
        "keep_lines",
        "substitutions",
        "warning_pattern",
    }
    unknown = fields.keys() - known
    if unknown:
        raise ValueError(f"unknown operation fields: {sorted(unknown)}")
    env = fields.get("env")
    if env is not None and (not isinstance(env, str) or not ENV_NAME.fullmatch(env)):
        raise ValueError(
            "env must be a name made of lower-case letters, digits and hyphens"
        )
    steps = fields.get("steps")
    if not isinstance(steps, list) or not steps:
        raise ValueError("steps must be a nonempty list")
    parsed_steps = tuple(_step(step) for step in steps)
    output = _string(fields.get("output"), "output")
    if output not in ("stdout", "file", "none"):
        raise ValueError("output must be stdout, file or none")
    if (output == "file") != ("output_file" in fields):
        raise ValueError("output_file is required exactly when output is file")
    if output == "stdout" and parsed_steps[-1].stdout is not None:
        raise ValueError("last step cannot redirect stdout when output is stdout")
    return Operation(
        id=_string(fields.get("id"), "id"),
        tool=_string(fields.get("tool"), "tool"),
        env=env,
        version_command=_args(fields.get("version_command"), "version_command"),
        version_pattern=re.compile(
            _string(fields["version_pattern"], "version_pattern")
        )
        if "version_pattern" in fields
        else None,
        steps=parsed_steps,
        output=output,
        output_file=_string(fields["output_file"], "output_file")
        if output == "file"
        else None,
        report_glob=_string(fields["report_glob"], "report_glob")
        if "report_glob" in fields
        else None,
        keep_lines=_patterns(fields["keep_lines"], "keep_lines")
        if "keep_lines" in fields
        else None,
        drop_lines=_patterns(fields.get("drop_lines", []), "drop_lines"),
        substitutions=_substitutions(fields.get("substitutions", [])),
        warning_pattern=re.compile(
            _string(
                fields.get("warning_pattern", r"(?i)warning|\[W::"), "warning_pattern"
            )
        ),
    )


def _tables(data: bytes, name: str) -> list[dict[str, object]]:
    document = tomllib.loads(data.decode("utf-8"))
    entries = document.get(name)
    if set(document) != {name} or not isinstance(entries, list) or not entries:
        raise ValueError(f"expected one or more [[{name}]] tables")
    if not all(isinstance(entry, dict) for entry in entries):
        raise ValueError(f"expected a {name} table")
    return entries


def parse_operations(data: bytes) -> tuple[Operation, ...]:
    by_id: dict[str, Operation] = {}
    for entry in _tables(data, "operation"):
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


def parse_repairs(data: bytes) -> tuple[Repair, ...]:
    """Read repair definitions in declaration order for execution and publication."""
    repairability = {entry.id: entry.repairable for entry in bundled_catalogue()}
    by_id: dict[str, Repair] = {}
    for entry in _tables(data, "repair"):
        try:
            title = _string(entry.pop("title", None), "title")
            if title.splitlines() != [title]:
                raise ValueError("title must be one line")
            ids = entry.pop("defects", None)
            if not isinstance(ids, list) or not ids:
                raise ValueError("defects must be a nonempty list of defect IDs")
            for defect in ids:
                if not isinstance(defect, str) or defect not in repairability:
                    raise ValueError(f"unknown defect ID: {defect}")
                if repairability[defect] == "no":
                    raise ValueError(f"{defect} is not repairable")
            operation = _operation(entry)
        except (ValueError, re.error) as error:
            raise ValueError(
                f"repair {entry.get('id', '(unnamed)')}: {error}"
            ) from error
        if operation.id in by_id:
            raise ValueError(f"duplicate repair id: {operation.id}")
        by_id[operation.id] = Repair(operation, title, tuple(ids))
    return tuple(by_id.values())


def bundled_tools_directory() -> Path:
    module = Path(__file__).resolve()
    packaged = module.with_name("_tools")
    return packaged if packaged.is_dir() else module.parents[2] / "tools"


def shell_argument(value: str) -> str:
    if re.fullmatch(r"[a-zA-Z0-9_@%+=:,./{}-]+", value):
        return value
    return "'" + value.replace("'", r"'\''") + "'"


def command_lines(steps: list[dict[str, object]]) -> list[str]:
    """Format the recorded steps as POSIX shell command lines."""
    commands = []
    for step in steps:
        args = step["args"]
        if not isinstance(args, list) or not all(isinstance(arg, str) for arg in args):
            raise ValueError("Operation command arguments must be strings")
        line = " ".join(shell_argument(arg) for arg in args)
        if isinstance(target := step.get("stdout"), str):
            line += " > " + shell_argument(target)
        commands.append(line)
    return commands
