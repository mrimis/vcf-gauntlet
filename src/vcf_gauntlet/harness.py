"""Run each configured operation twice on independent copies of each corpus VCF."""

import hashlib
import json
import math
import shutil
import subprocess
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from . import __version__
from .compare import compare_output
from .operations import Operation, parse_operations


@dataclass(frozen=True)
class CorpusVCF:
    name: str
    defect_id: str | None
    data: bytes


def _inputs(corpus: Path) -> list[CorpusVCF]:
    manifest = json.loads((corpus / "manifest.json").read_bytes())
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), list):
        raise ValueError("manifest.json must contain a files list")
    files: dict[str, CorpusVCF] = {}
    for entry in manifest["files"]:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            raise ValueError("invalid file entry in manifest.json")
        name = entry["path"]
        if not name.endswith(".vcf"):
            continue
        path = Path(name)
        if (
            path.is_absolute()
            or ".." in path.parts
            or path.as_posix() != name
            or name in files
        ):
            raise ValueError(f"invalid or duplicate corpus VCF path: {name}")
        defect_id = entry.get("defect_id")
        if defect_id is not None and not isinstance(defect_id, str):
            raise ValueError(f"{name}: invalid defect ID")
        files[name] = CorpusVCF(name, defect_id, (corpus / path).read_bytes())
    if "base.vcf" not in files:
        raise ValueError("manifest.json must list base.vcf")
    return [files[name] for name in sorted(files)]


def _version(operation: Operation) -> str:
    try:
        completed = subprocess.run(
            operation.version_command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError(f"{operation.id}: version command failed: {error}") from error
    for line in completed.stdout.decode("utf-8", errors="replace").splitlines():
        if line.strip():
            return line.strip()
    raise ValueError(
        f"{operation.id}: version command produced no version line (exit {completed.returncode})"
    )


def _expand(template: str, workdir: Path) -> str:
    return (
        template.replace("{input}", str(workdir / "input.vcf"))
        .replace("{reference}", str(workdir / "reference.fa"))
        .replace("{workdir}", str(workdir))
    )


def _within_workdir(template: str, workdir: Path) -> Path:
    path = workdir / _expand(template, workdir)
    if not path.resolve().is_relative_to(workdir):
        raise ValueError(
            f"path must lie inside the operation work directory: {template}"
        )
    return path


def _kept_lines(text: str, operation: Operation, workdir: Path) -> list[str]:
    normalized = text.replace(str(workdir), "{workdir}").replace(
        workdir.as_posix(), "{workdir}"
    )
    return [
        line
        for line in normalized.splitlines()
        if not any(pattern.search(line) for pattern in operation.drop_lines)
    ]


def _report_lines(operation: Operation, workdir: Path) -> list[str]:
    if operation.report_glob is None:
        return []
    pattern = Path(_expand(operation.report_glob, workdir))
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
            _kept_lines(data.decode("utf-8", errors="replace"), operation, workdir)
        )
    return lines


def _run(
    operation: Operation,
    version: str,
    case: CorpusVCF,
    corpus: Path,
    base: bytes,
    workdir: Path,
    timeout: float,
) -> dict[str, object]:
    (workdir / "input.vcf").write_bytes(case.data)
    for name in ("reference.fa", "reference.fa.fai"):
        shutil.copyfile(corpus / name, workdir / name)
    (workdir / "report").mkdir()
    stderr: list[str] = []
    status = "exit0"
    exit_code: int | None = 0
    failed_step: int | None = None
    stdout = b""
    for number, step in enumerate(operation.steps, 1):
        args = [_expand(arg, workdir) for arg in step.args]
        with ExitStack() as stack:
            destination = None
            if step.stdout is not None:
                path = _within_workdir(step.stdout, workdir)
                path.parent.mkdir(parents=True, exist_ok=True)
                destination = stack.enter_context(path.open("wb"))
            try:
                completed = subprocess.run(
                    args,
                    cwd=workdir,
                    stdin=subprocess.DEVNULL,
                    stdout=destination if destination is not None else subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=timeout,
                    check=False,
                )
            except subprocess.TimeoutExpired as error:
                status, exit_code = "timeout", None
                diagnostic = error.stderr or b""
            except OSError as error:
                raise ValueError(f"{operation.id} step {number}: {error}") from error
            else:
                exit_code = completed.returncode
                if exit_code != 0:
                    status = "signal" if exit_code < 0 else "nonzero"
                stdout, diagnostic = completed.stdout or b"", completed.stderr
        stderr.extend(
            _kept_lines(
                diagnostic.decode("utf-8", errors="replace"), operation, workdir
            )
        )
        if status != "exit0":
            failed_step = number
            break

    report = _report_lines(operation, workdir)
    output = "none"
    detail = None
    if status == "exit0" and operation.output == "stdout":
        output, detail = compare_output(stdout, case.data, base)
    return {
        "operation": operation.id,
        "tool": operation.tool,
        "tool_version": version,
        "file": case.name,
        "defect_id": case.defect_id,
        "input_sha256": hashlib.sha256(case.data).hexdigest(),
        "steps": [step.template() for step in operation.steps],
        "status": status,
        "exit_code": exit_code,
        "failed_step": failed_step,
        "output": output,
        "output_detail": detail,
        "warned": any(
            operation.warning_pattern.search(line) for line in stderr + report
        ),
        "stderr_tail": stderr[-3:],
        "report_head": report[:3],
    }


def observe(
    operations: Path,
    corpus: Path,
    out: Path,
    check: Path | None = None,
    timeout: float = 60.0,
) -> None:
    """Write sorted observations after both runs agree, then check any supplied baseline."""
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout must be a finite positive number of seconds")
    if check is not None and check.resolve() == out.resolve():
        raise ValueError("--out and --check must be different directories")
    source = operations.read_bytes()
    plan = parse_operations(source)
    cases = _inputs(corpus)
    base = next(case.data for case in cases if case.name == "base.vcf")
    versions: dict[str, str] = {}
    rows: list[dict[str, object]] = []
    for operation in plan:
        first_version, second_version = _version(operation), _version(operation)
        if first_version != second_version:
            raise ValueError(
                f"{operation.id}: self-check failed for tool_version: {first_version!r} vs {second_version!r}"
            )
        if versions.setdefault(operation.tool, first_version) != first_version:
            raise ValueError(
                f"{operation.id}: conflicting versions for {operation.tool}"
            )
        for case in cases:
            pair: list[dict[str, object]] = []
            for _ in range(2):
                with TemporaryDirectory(prefix="vcf-gauntlet-") as scratch:
                    pair.append(
                        _run(
                            operation,
                            first_version,
                            case,
                            corpus,
                            base,
                            Path(scratch).resolve(),
                            timeout,
                        )
                    )
            first, second = pair
            for key in first:
                if first[key] != second[key]:
                    raise ValueError(
                        f"{operation.id} on {case.name}: self-check failed for {key}: {first[key]!r} vs {second[key]!r}"
                    )
            rows.append(first)

    environment = {
        "harness_version": __version__,
        "operations_sha256": hashlib.sha256(source).hexdigest(),
        "tool_versions": versions,
    }
    outputs = {
        "observations.jsonl": "".join(
            json.dumps(row, ensure_ascii=True) + "\n" for row in rows
        ),
        "environment.json": json.dumps(environment, indent=2, sort_keys=True) + "\n",
    }
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as staging:
        for name, content in outputs.items():
            (Path(staging) / name).write_bytes(content.encode("utf-8"))
        for name in outputs:
            (Path(staging) / name).replace(out / name)
    if check is not None:
        for name in outputs:
            baseline = check / name
            if not baseline.is_file():
                raise ValueError(f"missing baseline file: {baseline}")
            if baseline.read_bytes() != (out / name).read_bytes():
                raise ValueError(f"{name} differs from baseline {baseline}")
