"""Apply verified rounds of safe repairs and publish a new output file."""

import errno
import gzip
import json
import os
import shutil
import zlib
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import BinaryIO

from .bgzf import write_bgzf
from .check_report import check_file
from .checker import vcf_lines
from .fix_report import FixReport, build_fix_report, render_fix_report
from .fix_rewrite import prepare_round
from .manifest import file_sha256

_EXISTS = "The output file exists already. The fixer does not overwrite a file."
_VERIFY = "The fixer could not verify its output. It wrote nothing."


def _same_data(first: BinaryIO | gzip.GzipFile, second: BinaryIO) -> bool:
    while True:
        a = first.read(128 * 1024)
        if a != second.read(128 * 1024):
            return False
        if not a:
            return True


def _verified_copy(candidate: Path, plain: Path, bgzf: bool) -> None:
    try:
        read = gzip.open(candidate, "rb") if bgzf else candidate.open("rb")
        with read as actual, plain.open("rb") as expected:
            if _same_data(actual, expected):
                return
    except (OSError, EOFError, zlib.error) as error:
        raise ValueError(_VERIFY) from error
    raise ValueError(_VERIFY)


def _remove_owned(out: Path, owned: os.stat_result) -> None:
    try:
        if os.path.samestat(out.stat(), owned):
            out.unlink()
    except FileNotFoundError:
        pass


def _publish_output(stage: Path, out: Path) -> os.stat_result:
    owned = stage.stat()
    try:
        os.link(stage, out)
        return owned
    except FileExistsError as error:
        raise ValueError(_EXISTS) from error
    except OSError:
        # Exclusive creation also protects an output claimed during the run.
        pass
    try:
        target = out.open("xb")
    except FileExistsError as error:
        raise ValueError(_EXISTS) from error
    owned = os.fstat(target.fileno())
    try:
        with target, stage.open("rb") as payload:
            shutil.copyfileobj(payload, target)
    except BaseException:
        _remove_owned(out, owned)
        raise
    return owned


def _validate_report_path(dest: Path, protected: list[Path]) -> None:
    if any(
        dest.resolve() == p.resolve()
        or (dest.exists() and p.exists() and dest.samefile(p))
        for p in protected
    ):
        raise ValueError(
            "Choose a JSON output file separate from the input and output files."
        )


def _publish_json(staged: Path, dest: Path, protected: list[Path]) -> None:
    try:
        staged.replace(dest)
        return
    except OSError as error:
        if error.errno != errno.EXDEV:
            raise
    # The report can be on a different filesystem. Keep its rollback copy
    # beside OUT as well, and check the opened file before modifying any bytes.
    try:
        target = dest.open("xb")
    except FileExistsError:
        with dest.open("r+b") as existing:
            if any(
                os.path.samestat(os.fstat(existing.fileno()), p.stat())
                for p in protected
            ):
                raise ValueError(
                    "Choose a JSON output file separate from the input and output files."
                )
            backup = staged.with_name("previous-report")
            with backup.open("wb") as saved:
                shutil.copyfileobj(existing, saved)
            existing.seek(0)
            try:
                with staged.open("rb") as payload:
                    shutil.copyfileobj(payload, existing)
                existing.truncate()
                existing.flush()
            except OSError:
                existing.seek(0)
                with backup.open("rb") as saved:
                    shutil.copyfileobj(saved, existing)
                existing.truncate()
                raise
    else:
        try:
            with target, staged.open("rb") as payload:
                shutil.copyfileobj(payload, target)
        except OSError:
            dest.unlink()
            raise


def _run_rounds(
    source: Path, path: Path, out: Path, reference: Path | None, work: Path
) -> tuple[FixReport, Path]:
    checked = check_file(source, reference, scratch=work, decompressed=True)
    checked["file"] = path.name
    before = checked
    first_counts: dict[str, int] = {}
    applied: Counter[str] = Counter()
    rounds = 0
    current = source
    while rounds < 3:
        for finding in checked["defects"]:
            if finding["status"] == "found":
                first_counts.setdefault(finding["id"], finding["count"])
        with prepare_round(current, checked, reference, work) as plan:
            if not plan.allowed:
                break
            candidate = work / f"round-{rounds + 1}.vcf"
            prior_hash = file_sha256(current)
            edits = plan.rewrite(candidate, discard_source=True)
        current = candidate
        if file_sha256(current) == prior_hash:
            break
        rounds += 1
        applied.update(edits)
        if rounds < 3:
            checked = check_file(current, reference, scratch=work, decompressed=True)
    after = check_file(current, reference, scratch=work, decompressed=True)
    after["file"] = out.name
    held: Mapping[str, str] = {}
    if any(d["fixable"] and d["status"] == "found" for d in after["defects"]):
        with prepare_round(current, after, reference, work) as last:
            held = dict(last.held)
    report = build_fix_report(
        path,
        out,
        reference,
        before=before,
        after=after,
        rounds=rounds,
        first_counts=first_counts,
        applied=applied,
        held=held,
    )
    return report, current


def fix_file(
    path: Path, out: Path, reference: Path | None = None, json_out: Path | None = None
) -> FixReport:
    if os.path.lexists(out):
        raise ValueError(_EXISTS)
    if not out.parent.is_dir():
        raise ValueError("The folder of the output file does not exist.")
    protected = [path, out]
    if reference is not None:
        protected.extend((reference, Path(str(reference) + ".fai")))
    if json_out is not None:
        _validate_report_path(json_out, protected)
    try:
        scratch = TemporaryDirectory(prefix=".vcf-gauntlet-", dir=out.parent)
    except PermissionError as error:
        raise ValueError("The folder of the output file cannot be written.") from error
    with scratch as directory:
        work = Path(directory)
        source = work / "input.vcf"
        with source.open("wb") as stream:
            stream.writelines(vcf_lines(path))
        report, current = _run_rounds(source, path, out, reference, work)
        stage = work / "output"
        bgzf = report["format"] == "BGZF"
        with current.open("rb") as plain, stage.open("wb") as target:
            if bgzf:
                write_bgzf(plain, target)
            else:
                shutil.copyfileobj(plain, target)
        _verified_copy(stage, current, bgzf)
        json_stage = work / "report.json"
        if json_out is not None:
            json_stage.write_bytes(
                (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode(
                    "utf-8"
                )
            )
        owned = _publish_output(stage, out)
        try:
            _verified_copy(out, current, bgzf)
            if json_out is not None:
                _publish_json(json_stage, json_out, protected)
        except BaseException:
            _remove_owned(out, owned)
            raise
    return report


def example_fix_report() -> str:
    from .cli import build_corpus

    with TemporaryDirectory() as temp:
        work = Path(temp)
        root = Path(__file__).resolve().parents[2] / "corpus"
        if Path(__file__).with_name("_results").is_dir():
            root = work / "corpus"
            build_corpus(root)
        report = fix_file(
            root / "defects/VG009-chrom-unprefixed-in-records.vcf",
            work / "fixed.vcf.gz",
            root / "reference.fa",
        )
        return render_fix_report(report)
