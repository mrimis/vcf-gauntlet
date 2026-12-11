"""Run each configured operation twice on independent copies of each corpus VCF."""

import hashlib
import json
import math
import os
import shutil
import subprocess
from collections.abc import Sequence
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory

from . import __version__
from .compare import compare_output
from .operations import ENV_NAME, Operation, Repair, parse_operations, parse_repairs


class EnvironmentOptionError(ValueError):
    """A named tool environment is missing or misconfigured."""


def _tool_environments(
    options: Sequence[str], operations: tuple[Operation, ...]
) -> dict[str, dict[str, str]]:
    required = {op.env for op in operations if op.env is not None}
    environments: dict[str, dict[str, str]] = {}
    for value in options:
        name, _, folder = value.partition("=")
        if not name or not folder:
            raise EnvironmentOptionError(
                "--env requires NAME=FOLDER with both parts nonempty"
            )
        if not ENV_NAME.fullmatch(name):
            raise EnvironmentOptionError(f"invalid --env name {name!r}")
        if name in environments:
            raise EnvironmentOptionError(f"duplicate --env name {name!r}")
        if name not in required:
            raise EnvironmentOptionError(
                f"--env {name!r} is unused by the operations and repairs"
            )
        bin_dir = (Path(folder) / "bin").absolute()
        if not bin_dir.is_dir():
            raise EnvironmentOptionError(
                f"--env {name!r} requires a bin directory at {str(bin_dir)!r}"
            )
        path = os.pathsep.join([str(bin_dir), *os.get_exec_path()])
        environments[name] = {**os.environ, "PATH": path}
    missing = sorted(required.difference(environments))
    if missing:
        raise EnvironmentOptionError(f"missing --env for: {', '.join(missing)}")
    return environments


def _executable(command: str, env: dict[str, str] | None) -> str | None:
    # Windows searches the parent's PATH when launching a child, even with env set.
    if os.name == "nt" and env is not None and not os.path.dirname(command):
        return shutil.which(command, path=env["PATH"])
    return None


@dataclass(frozen=True)
class CorpusVCF:
    name: str
    defect_id: str | None
    data: bytes


@dataclass(frozen=True)
class Corpus:
    base: CorpusVCF
    others: tuple[CorpusVCF, ...]
    support: dict[Path, bytes]


def read_corpus(corpus: Path) -> Corpus:
    manifest = json.loads((corpus / "manifest.json").read_bytes())
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), list):
        raise ValueError("manifest.json must contain a files list")
    files: dict[str, CorpusVCF] = {}
    support: dict[Path, bytes] = {}
    seen: set[Path] = set()
    root = corpus.resolve()
    for entry in manifest["files"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            raise ValueError("invalid file entry in manifest.json")
        name = entry["path"]
        path = Path(name)
        if (
            not path.parts
            or PureWindowsPath(name).anchor
            or "\\" in name
            or ".." in path.parts
            or path.as_posix() != name
            or path in seen
            or not (root / path).resolve().is_relative_to(root)
        ):
            raise ValueError(f"invalid or duplicate corpus path: {name}")
        seen.add(path)
        defect_id = entry.get("defect_id")
        if defect_id is not None and not isinstance(defect_id, str):
            raise ValueError(f"{name}: invalid defect ID")
        if name.endswith(".vcf"):
            files[name] = CorpusVCF(name, defect_id, (root / path).read_bytes())
        elif defect_id is None:
            support[path] = (root / path).read_bytes()
    if "base.vcf" not in files:
        raise ValueError("manifest.json must list base.vcf")
    base = files.pop("base.vcf")
    return Corpus(base, tuple(files[name] for name in sorted(files)), support)


def read_version_command(
    operation: Operation,
    tools: Path,
    env: dict[str, str] | None,
    *,
    executable: str | None = None,
) -> tuple[int, str | None]:
    """Return the exit status and the first matching line of the version command."""
    args = [arg.replace("{tools}", str(tools)) for arg in operation.version_command]
    completed = subprocess.run(
        args,
        env=env,
        executable=executable if executable is not None else _executable(args[0], env),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=60,
        check=False,
    )
    for line in completed.stdout.decode("utf-8", errors="replace").splitlines():
        if line.strip() and (
            operation.version_pattern is None or operation.version_pattern.search(line)
        ):
            return completed.returncode, line.strip()
    return completed.returncode, None


def _version(operation: Operation, tools: Path, env: dict[str, str] | None) -> str:
    try:
        code, version = read_version_command(operation, tools, env)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError(f"{operation.id}: version command failed: {error}") from error
    if version is not None:
        return version
    raise ValueError(
        f"{operation.id}: version command produced no matching version line (exit {code})"
    )


def _expand(template: str, workdir: Path, tools: Path) -> str:
    return (
        template.replace("{input}", str(workdir / "input.vcf"))
        .replace("{reference}", str(workdir / "reference.fa"))
        .replace("{workdir}", str(workdir))
        .replace("{tools}", str(tools))
    )


def _within_workdir(template: str, workdir: Path, tools: Path) -> Path:
    path = workdir / _expand(template, workdir, tools)
    if not path.resolve().is_relative_to(workdir):
        raise ValueError(
            f"path must lie inside the operation work directory: {template}"
        )
    return path


def _kept_lines(
    text: str, operation: Operation, workdir: Path, *, stderr: bool
) -> list[str]:
    normalized = text.replace(str(workdir), "{workdir}").replace(
        workdir.as_posix(), "{workdir}"
    )
    lines = normalized.splitlines()
    if stderr and operation.keep_lines is not None:
        lines = [
            line
            for line in lines
            if any(pattern.search(line) for pattern in operation.keep_lines)
        ]
    return [
        line
        for line in lines
        if not any(pattern.search(line) for pattern in operation.drop_lines)
    ]


def _substitute(line: str, operation: Operation) -> str:
    for pattern, replacement in operation.substitutions:
        line = pattern.sub(replacement, line)
    return line


def _report_lines(operation: Operation, workdir: Path, tools: Path) -> list[str]:
    if operation.report_glob is None:
        return []
    pattern = Path(_expand(operation.report_glob, workdir, tools))
    if pattern.is_absolute():
        pattern = pattern.relative_to(workdir)
    if ".." in pattern.parts:
        raise ValueError(f"report_glob must stay inside the work directory: {pattern}")
    lines: list[str] = []
    for path in sorted(workdir.glob(pattern.as_posix()), key=Path.as_posix):
        if not path.is_file() or not path.resolve().is_relative_to(workdir):
            continue
        data = path.read_bytes()
        if b"\x00" in data:
            continue
        lines.extend(
            _kept_lines(
                data.decode("utf-8", errors="replace"), operation, workdir, stderr=False
            )
        )
    return lines


def run_once(
    operation: Operation,
    version: str,
    case: CorpusVCF,
    corpus: Corpus,
    clean_run: bytes | None,
    workdir: Path,
    tools: Path,
    timeout: float,
    repair: Repair | None = None,
    env: dict[str, str] | None = None,
    *,
    executables: dict[str, str] | None = None,
) -> tuple[dict[str, object], bytes | None]:
    (workdir / "input.vcf").write_bytes(case.data)
    for name, data in corpus.support.items():
        target = workdir / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    (workdir / "report").mkdir(exist_ok=True)
    stderr: list[str] = []
    status = "exit0"
    exit_code: int | None = 0
    failed_step: int | None = None
    stdout = b""
    for number, step in enumerate(operation.steps, 1):
        args = [_expand(arg, workdir, tools) for arg in step.args]
        with ExitStack() as stack:
            destination = None
            if step.stdout is not None:
                path = _within_workdir(step.stdout, workdir, tools)
                path.parent.mkdir(parents=True, exist_ok=True)
                destination = stack.enter_context(path.open("wb"))
            try:
                completed = subprocess.run(
                    args,
                    env=env,
                    executable=executables[args[0]]
                    if executables is not None
                    else _executable(args[0], env),
                    cwd=workdir,
                    stdin=subprocess.DEVNULL,
                    stdout=destination if destination is not None else subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=timeout,
                    check=False,
                )
            except subprocess.TimeoutExpired as error:
                status, exit_code = "timeout", None
                stdout, diagnostic = error.stdout or b"", error.stderr or b""
            except OSError as error:
                raise ValueError(f"{operation.id} step {number}: {error}") from error
            else:
                exit_code = completed.returncode
                if exit_code != 0:
                    status = "signal" if exit_code < 0 else "nonzero"
                stdout, diagnostic = completed.stdout or b"", completed.stderr
        stderr.extend(
            _kept_lines(
                diagnostic.decode("utf-8", errors="replace"),
                operation,
                workdir,
                stderr=True,
            )
        )
        if status != "exit0":
            failed_step = number
            break

    report = _report_lines(operation, workdir, tools)
    output = "none"
    detail: dict[str, object] | None = None
    produced: bytes | None = None
    if status == "exit0" or repair is not None:
        if operation.output == "stdout" and (
            failed_step is None or failed_step == len(operation.steps)
        ):
            produced = stdout
        elif operation.output_file is not None:
            path = _within_workdir(operation.output_file, workdir, tools)
            if path.is_file():
                produced = path.read_bytes()
            else:
                output, detail = "differs", {"missing_output": True}
    if produced is not None:
        output, detail = compare_output(
            produced, case.data, corpus.base.data, clean_run
        )

    row: dict[str, object] = (
        {"repair": repair.id, "title": repair.title}
        if repair is not None
        else {"operation": operation.id}
    )
    row.update(
        {
            "tool": operation.tool,
            "tool_version": version,
            "file": case.name,
            "defect_id": case.defect_id,
            "input_sha256": hashlib.sha256(case.data).hexdigest(),
            "steps": [step.template() for step in operation.steps],
            "status": status,
            "exit_code": exit_code,
            "failed_step": failed_step,
        }
    )
    tail = [_substitute(line, operation) for line in stderr][-3:]
    if repair is None:
        row.update(
            {
                "output": output,
                "output_detail": detail,
                "warned": any(
                    operation.warning_pattern.search(line) for line in stderr + report
                ),
                "stderr_tail": tail,
                "report_head": [_substitute(line, operation) for line in report][:3],
            }
        )
    else:
        repair_detail = None
        equals_base = False
        if produced and detail is not None:
            records = detail["records_vs_base"]
            full_match = records in ("identical", "equivalent")
            newline = produced.endswith(b"\n")
            repair_detail = {
                "record_count": detail["record_count"],
                "records_vs_base": records if full_match else "different",
                "contigs_vs_base": detail["contigs_vs_base"],
                "final_newline": newline,
                "identical_to_base": produced == corpus.base.data,
            }
            equals_base = (
                status == "exit0"
                and full_match
                and bool(detail["contigs_vs_base"])
                and newline
            )
        row.update(
            {
                "output_detail": repair_detail,
                "equals_base": equals_base,
                "stderr_tail": tail,
            }
        )
    return row, produced


def _collect(
    plan: tuple[Operation | Repair, ...],
    inputs: Corpus,
    tools: Path,
    timeout: float,
    require_clean_exit0: bool,
    environments: dict[str, dict[str, str]],
) -> tuple[list[dict[str, object]], dict[str, str]]:
    versions: dict[str, str] = {}
    rows: list[dict[str, object]] = []
    for definition in plan:
        if isinstance(definition, Repair):
            repair = definition
            operation = repair.operation
            cases = tuple(
                case for case in inputs.others if case.defect_id in repair.defects
            )
            missing = set(repair.defects).difference(
                case.defect_id for case in cases if case.defect_id is not None
            )
            if missing:
                raise ValueError(
                    f"{repair.id}: missing corpus files for {sorted(missing)}"
                )
        else:
            repair = None
            operation = definition
            cases = inputs.others
        env = environments[operation.env] if operation.env is not None else None
        first_version, second_version = (
            _version(operation, tools, env),
            _version(operation, tools, env),
        )
        if first_version != second_version:
            raise ValueError(
                f"{operation.id}: self-check failed for tool_version: {first_version!r} vs {second_version!r}"
            )
        if versions.setdefault(operation.tool, first_version) != first_version:
            raise ValueError(
                f"{operation.id}: conflicting versions for {operation.tool}"
            )
        clean_outputs: list[bytes | None] = [None, None]
        for case in (inputs.base, *cases):
            pair: list[dict[str, object]] = []
            for run in range(2):
                with TemporaryDirectory(prefix="vcf-gauntlet-") as scratch:
                    row, produced = run_once(
                        operation,
                        first_version,
                        case,
                        inputs,
                        clean_outputs[run] if case.defect_id is not None else None,
                        Path(scratch).resolve(),
                        tools,
                        timeout,
                        repair,
                        env,
                    )
                    pair.append(row)
                    if case is inputs.base and repair is None:
                        clean_outputs[run] = produced
            first, second = pair
            for key in first:
                if first[key] != second[key]:
                    raise ValueError(
                        f"{operation.id} on {case.name}: self-check failed for {key}: {first[key]!r} vs {second[key]!r}"
                    )
            if (
                require_clean_exit0
                and repair is None
                and case is inputs.base
                and clean_outputs[0] is not None
            ):
                chromosomes = dict.fromkeys(
                    line.partition(b"\t")[0].decode("utf-8", errors="replace")
                    for line in clean_outputs[0].split(b"\n")
                    if line and not line.startswith(b"#")
                )
                print(
                    f"{operation.id} clean output CHROM = {json.dumps(list(chromosomes))}"
                )
            rows.append(first)

    return rows, versions


def _json_lines(rows: list[dict[str, object]], key: str) -> str:
    ordered = sorted(rows, key=lambda row: (str(row[key]), str(row["file"])))
    return "".join(json.dumps(row, ensure_ascii=True) + "\n" for row in ordered)


def validate_timeout(timeout: float) -> None:
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout must be a finite positive number of seconds")


def observe(
    operations: Path,
    corpus: Path,
    out: Path,
    check: Path | None = None,
    timeout: float = 60.0,
    require_clean_exit0: bool = False,
    *,
    repairs_file: Path | None = None,
    env_options: Sequence[str] = (),
) -> None:
    """Write sorted observations after both runs agree, then check any supplied baseline."""
    validate_timeout(timeout)
    if check is not None and check.resolve() == out.resolve():
        raise ValueError("--out and --check must be different directories")
    source = operations.read_bytes()
    plan = parse_operations(source)
    tools = operations.parent.resolve()
    repair_source = repairs_file.read_bytes() if repairs_file is not None else None
    repairs = parse_repairs(repair_source) if repair_source is not None else ()
    environments = _tool_environments(
        env_options, plan + tuple(r.operation for r in repairs)
    )
    inputs = read_corpus(corpus)
    rows, versions = _collect(
        plan, inputs, tools, timeout, require_clean_exit0, environments
    )
    environment: dict[str, object] = {
        "harness_version": __version__,
        "operations_sha256": hashlib.sha256(source).hexdigest(),
        "tool_versions": versions,
    }
    outputs = {"observations.jsonl": _json_lines(rows, "operation")}
    repair_rows: list[dict[str, object]] = []
    if repairs_file is not None and repair_source is not None:
        repair_rows, repair_versions = _collect(
            repairs,
            inputs,
            repairs_file.parent.resolve(),
            timeout,
            require_clean_exit0,
            environments,
        )
        outputs["repairs.jsonl"] = _json_lines(repair_rows, "repair")
        environment["repairs_sha256"] = hashlib.sha256(repair_source).hexdigest()
        environment["repair_tool_versions"] = repair_versions
    outputs["environment.json"] = (
        json.dumps(environment, indent=2, sort_keys=True) + "\n"
    )
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as staging:
        for name, content in outputs.items():
            (Path(staging) / name).write_bytes(content.encode("utf-8"))
        for name in outputs:
            (Path(staging) / name).replace(out / name)
    if require_clean_exit0:
        failures = [
            f"{row['operation']}: {row['status']} (exit code {row['exit_code']}), "
            f"stderr_tail={row['stderr_tail']!r}, report_head={row['report_head']!r}"
            for row in rows
            if row["file"] == inputs.base.name and row["status"] != "exit0"
        ]
        failures.extend(
            f"{row['repair']}: {row['status']} (exit code {row['exit_code']}), stderr_tail={row['stderr_tail']!r}"
            for row in repair_rows
            if row["file"] == inputs.base.name and row["status"] != "exit0"
        )
        if failures:
            raise ValueError("clean base did not exit 0:\n" + "\n".join(failures))
    if check is not None:
        for name in outputs:
            baseline = check / name
            if not baseline.is_file():
                raise ValueError(f"missing baseline file: {baseline}")
            if baseline.read_bytes() != (out / name).read_bytes():
                raise ValueError(f"{name} differs from baseline {baseline}")
