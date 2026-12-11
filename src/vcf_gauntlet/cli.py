"""Build the VCF corpus, run tool observations and render their results."""

import argparse
import io
import os
import shutil
import signal
import sys
from collections.abc import Iterator, Sequence
from contextlib import ExitStack, contextmanager, nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import current_thread, main_thread
from types import FrameType

from . import __version__
from .base import build_base, build_psam
from .catalogue import bundled_catalogue, render_catalogue
from .check_many import check_many
from .check_report import check_file, render_report, write_json
from .defects import INJECTORS
from .explain import explain
from .explain import render_report as render_explanation
from .fix_report import FixReport, render_fix_report
from .fixer import fix_file, storage_is_full
from .harness import EnvironmentOptionError, observe
from .manifest import BASE_PATHS, MANIFEST_PATH, file_sha256, read_seed, write_manifest
from .many_report import checked_row, multiqc_table
from .operations import bundled_tools_directory
from .overview import write_overview
from .reference import build_reference, write_reference
from .repair_pages import write_repairs
from .repair_results import bundled_results_directory
from .rerun import exit_status, rerun
from .rerun_report import render_rerun
from .results import load_results, write_results, write_summary
from .site import write_site
from .usage import write_usage

DEFAULT_SEED = "vcf-gauntlet"
MAX_MESSAGE_BYTES = 64 * 1024 * 1024


def _payloads() -> dict[str, str | None]:
    entries = bundled_catalogue()
    ids = {entry.id for entry in entries}
    if ids != INJECTORS.keys():
        raise ValueError(
            f"catalogue and injector IDs differ: missing injectors {sorted(ids - INJECTORS.keys())}, "
            f"missing entries {sorted(INJECTORS.keys() - ids)}"
        )
    paths: dict[str, str | None] = dict.fromkeys(BASE_PATHS)
    paths.update(
        {f"defects/{entry.id}-{entry.slug}.vcf": entry.id for entry in entries}
    )
    return paths


def _generate(directory: Path, seed: str, payloads: dict[str, str | None]) -> None:
    reference = build_reference(seed)
    base = build_base(seed, reference).encode("ascii")
    write_reference(directory, reference)
    (directory / "base.vcf").write_bytes(base)
    (directory / "samples.psam").write_bytes(build_psam().encode("ascii"))
    (directory / "defects").mkdir()
    for name, defect_id in payloads.items():
        if defect_id is not None:
            injected = INJECTORS[defect_id](base, reference)
            if injected == base:
                raise ValueError(f"{defect_id}: injector returned the unchanged base")
            (directory / name).write_bytes(injected)
    write_manifest(directory, seed, payloads)


def _check_entries(
    directory: Path, paths: tuple[str, ...], staging: Path | None = None
) -> None:
    def check(parent: Path) -> None:
        for path in sorted(parent.iterdir()):
            if path == staging:
                continue
            name = path.relative_to(directory).as_posix()
            if name == "defects":
                if path.is_symlink() or not path.is_dir():
                    raise ValueError(f"{path}: expected a directory")
                check(path)
            elif name not in paths:
                raise ValueError(f"unexpected entry: {path}")
            elif path.is_symlink() or not path.is_file():
                raise ValueError(f"{path}: expected a regular file")

    check(directory)


def build_corpus(directory: Path, seed: str = DEFAULT_SEED) -> int:
    payloads = _payloads()
    paths = (*payloads, MANIFEST_PATH)
    if directory.is_symlink():
        raise ValueError(f"{directory}: expected a corpus directory")
    directory.mkdir(parents=True, exist_ok=True)
    staging = directory / ".vcf-gauntlet-build"
    try:
        staging.mkdir()
    except FileExistsError as error:
        raise ValueError(
            f"build staging directory already exists: {staging}"
        ) from error
    try:
        _check_entries(directory, paths, staging)
        _generate(staging, seed, payloads)
        # Stage backups before replacing anything. Publish the manifest last.
        backups = staging / "previous"
        backups.mkdir()
        (backups / "defects").mkdir()
        for name in paths:
            target = directory / name
            if target.exists():
                shutil.copy2(target, backups / name)
        installed: list[str] = []
        defects = directory / "defects"
        new_directory = not defects.exists()
        defects.mkdir(exist_ok=True)
        try:
            for name in paths:
                (staging / name).replace(directory / name)
                installed.append(name)
        except OSError:
            for name in reversed(installed):
                previous = backups / name
                if previous.exists():
                    previous.replace(directory / name)
                else:
                    (directory / name).unlink()
            if new_directory:
                defects.rmdir()
            raise
    finally:
        shutil.rmtree(staging)
    return len(paths)


def verify_corpus(directory: Path) -> int:
    payloads = _payloads()
    paths = (*payloads, MANIFEST_PATH)
    _check_entries(directory, paths)
    seed = read_seed(directory)
    with TemporaryDirectory(prefix="vcf-gauntlet-") as scratch:
        rebuilt = Path(scratch)
        _generate(rebuilt, seed, payloads)
        for name in paths:
            target = directory / name
            if not target.is_file():
                raise ValueError(f"missing file: {target}")
            expected = file_sha256(rebuilt / name)
            actual = file_sha256(target)
            if actual != expected:
                raise ValueError(
                    f"{target}: expected sha256 {expected}, found {actual}"
                )
    return len(paths)


def _write_text(text: str) -> None:
    stdout = sys.stdout
    # Give the terminal report its own buffer. A failed flush on redirected
    # stdout must not be retried by the interpreter when it exits.
    with (
        open(
            stdout.fileno(),
            "w",
            encoding=stdout.encoding,
            errors=stdout.errors,
            closefd=False,
        )
        if stdout is sys.__stdout__ and isinstance(stdout, io.TextIOWrapper)
        else nullcontext(stdout)
    ) as stream:
        stream.write(text)
        stream.flush()


def _write_fix_report(report: FixReport) -> None:
    _write_text(render_fix_report(report))


def _message_text(words: Sequence[str], path: str | None) -> str:
    if path is None:
        if not words:
            raise ValueError("Give a message as words, or a file of lines with --file.")
        return " ".join(words)
    if words:
        raise ValueError("Give the message as words or with --file, not both.")
    try:
        with (
            nullcontext(sys.stdin.buffer) if path == "-" else Path(path).open("rb")
        ) as stream:
            data = stream.read(MAX_MESSAGE_BYTES + 1)
    except OSError as error:
        raise ValueError("The file could not be read.") from error
    if len(data) > MAX_MESSAGE_BYTES:
        raise ValueError("The input is larger than 64 MiB. Give only its last lines.")
    encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    return data.decode(encoding, errors="replace")


class _StopSignal(BaseException):
    def __init__(self, number: int) -> None:
        self.number = number


def _stop(number: int, frame: FrameType | None) -> None:
    raise _StopSignal(number)


@contextmanager
def _stop_handlers() -> Iterator[None]:
    with ExitStack() as restore:
        if current_thread() is main_thread():
            for name in ("SIGINT", "SIGTERM", "SIGHUP"):
                number = getattr(signal, name, None)
                if number is not None:
                    previous = signal.getsignal(number)
                    if previous is not None and previous != signal.SIG_IGN:
                        restore.callback(signal.signal, number, previous)
                        signal.signal(number, _stop)
        yield


def _run_check(
    path: Path, reference: Path | None, report: Path | None, table: Path | None
) -> int:
    if table is not None:
        if not table.name.endswith("_mqc.json"):
            raise ValueError("The name of the MultiQC file must end with _mqc.json.")
        if report is not None and (
            os.path.abspath(report) == os.path.abspath(table)
            or (report.exists() and table.exists() and report.samefile(table))
        ):
            raise ValueError("Choose different files for --json and --multiqc.")

    checked = check_file(path, reference)
    inputs = [path]
    if reference is not None:
        inputs.extend((reference, Path(str(reference) + ".fai")))
    if report is not None:
        write_json(checked, report, inputs)
    if table is not None:
        row = checked_row(checked["file"], str(path), checked)
        write_json(multiqc_table([row]), table, inputs)
    sys.stdout.write(render_report(checked))
    return int(checked["found"] > 0)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="vcf-gauntlet", description=__doc__)
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    commands = parser.add_subparsers(dest="command", required=True)
    for command, description in (
        ("check", "check a VCF for known defects"),
        ("fix", "write a verified, repaired copy of a VCF"),
    ):
        vcf_parser = commands.add_parser(command, help=description)
        vcf_parser.add_argument("file", type=Path, metavar="FILE")
        vcf_parser.add_argument(
            "--reference",
            type=Path,
            metavar="FASTA",
            help="plain FASTA with a matching .fai index",
        )
        vcf_parser.add_argument(
            "--json", type=Path, metavar="REPORT", help="also write the report as JSON"
        )
        if command == "fix":
            vcf_parser.add_argument("--out", required=True, type=Path, metavar="OUT")
        else:
            vcf_parser.add_argument(
                "--multiqc",
                type=Path,
                metavar="TABLE",
                help="also write the result as a table for MultiQC",
            )
    batch_help = "check many VCF files and write one table"
    batch = commands.add_parser("check-many", help=batch_help, description=batch_help)
    batch.add_argument("files", nargs="*", metavar="FILE", help="VCF files to check")
    batch.add_argument(
        "--list",
        metavar="LIST",
        help="text file with one path per line, or - for the standard input",
    )
    batch.add_argument(
        "--reference",
        type=Path,
        metavar="FASTA",
        help="plain FASTA with a matching .fai index",
    )
    batch.add_argument(
        "--out",
        required=True,
        type=Path,
        metavar="DIR",
        help="new folder for the table and the reports",
    )
    explain_help = "look up a message of a tool in the recorded lines"
    lookup = commands.add_parser("explain", help=explain_help, description=explain_help)
    lookup.add_argument(
        "message", metavar="MESSAGE", nargs="*", help="the message, in quotes"
    )
    lookup.add_argument(
        "--file",
        metavar="FILE",
        help="read the lines from FILE, or from the standard input with -",
    )
    lookup.add_argument(
        "--json", metavar="REPORT", type=Path, help="also write the report as JSON"
    )
    rerun_help = (
        "run the recorded commands with your own tools and compare with the record"
    )
    rerun_parser = commands.add_parser("rerun", help=rerun_help, description=rerun_help)
    rerun_parser.add_argument(
        "--tool",
        action="append",
        metavar="NAME",
        help="limit the run to this tool (repeatable)",
    )
    rerun_parser.add_argument(
        "--json", type=Path, metavar="REPORT", help="also write the report as JSON"
    )
    rerun_parser.add_argument(
        "--timeout",
        type=float,
        default=60.0,
        metavar="SECONDS",
        help="time limit per step in seconds (default: 60)",
    )
    rerun_parser.add_argument(
        "--recorded",
        type=Path,
        metavar="DIR",
        help="compare with the record in DIR instead of the bundled record",
    )
    build = commands.add_parser("build", help="generate a corpus directory")
    build.add_argument("--out", required=True, type=Path, metavar="DIR")
    build.add_argument("--seed", default=DEFAULT_SEED)
    verify = commands.add_parser("verify", help="compare every file with a fresh build")
    verify.add_argument("directory", type=Path, metavar="DIR")
    catalogue = commands.add_parser(
        "catalogue", help="render the defect catalogue as Markdown"
    )
    catalogue.add_argument("--out", required=True, type=Path, metavar="FILE")
    observe_command = commands.add_parser(
        "observe", help="run operations on the corpus"
    )
    observe_command.add_argument(
        "--operations", required=True, type=Path, metavar="FILE"
    )
    observe_command.add_argument("--repairs", type=Path, metavar="FILE")
    observe_command.add_argument(
        "--env",
        action="append",
        metavar="NAME=FOLDER",
        default=[],
        help="prepend FOLDER/bin to PATH for commands configured with env NAME (repeatable)",
    )
    observe_command.add_argument("--corpus", required=True, type=Path, metavar="DIR")
    observe_command.add_argument("--out", required=True, type=Path, metavar="DIR")
    observe_command.add_argument("--check", type=Path, metavar="DIR")
    observe_command.add_argument(
        "--require-clean-exit0",
        action="store_true",
        help="fail after saving results if any operation or repair failed on the clean base",
    )
    observe_command.add_argument(
        "--timeout", type=float, metavar="SECONDS", default=60.0
    )
    for name, help_text in (
        ("results", "render per-tool observation tables"),
        ("repairs", "render the recorded repair comparisons"),
        ("summary", "summarise operation outcomes for each defect"),
        ("overview", "draw the observation matrix as an SVG picture"),
    ):
        report = commands.add_parser(name, help=help_text)
        report.add_argument(
            "--in", dest="directory", required=True, type=Path, metavar="DIR"
        )
        report.add_argument("--out", required=True, type=Path, metavar="FILE")
        if name == "overview":
            report.add_argument(
                "--compact", action="store_true", help="draw the phone-sized edition"
            )
    usage = commands.add_parser("usage", help="write the adoption guide as Markdown")
    usage.add_argument("--out", required=True, type=Path, metavar="FILE")
    site = commands.add_parser("site", help="build the offline HTML site")
    site.add_argument("--runtime", type=Path, metavar="DIR")
    site.add_argument("--results", required=True, type=Path, metavar="DIR")
    site.add_argument("--corpus", required=True, type=Path, metavar="DIR")
    site.add_argument("--out", required=True, type=Path, metavar="DIR")
    args = parser.parse_args(argv)
    if args.command in ("check", "check-many", "fix", "rerun", "explain"):
        try:
            with _stop_handlers():
                if isinstance(sys.stdout, io.TextIOWrapper):
                    sys.stdout.reconfigure(errors="backslashreplace")
                if args.command == "check-many":
                    summary = check_many(
                        args.files,
                        args.list,
                        args.reference,
                        args.out,
                        write_report=_write_text,
                    )
                    return (
                        2 if summary["not_read"] else int(bool(summary["with_defects"]))
                    )
                if args.command == "explain":
                    text = _message_text(args.message, args.file)
                    explained = explain(
                        text,
                        load_results(bundled_results_directory()),
                        bundled_catalogue(),
                    )
                    if args.json is not None:
                        inputs = (
                            [Path(args.file)] if args.file not in (None, "-") else []
                        )
                        write_json(explained, args.json, inputs)
                    sys.stdout.write(render_explanation(explained))
                    return 0 if explained["matched"] else 1
                if args.command == "rerun":
                    operations_file = bundled_tools_directory() / "operations.toml"
                    recorded = args.recorded or bundled_results_directory()
                    with TemporaryDirectory(prefix="vcf-gauntlet-") as scratch:
                        corpus = Path(scratch)
                        build_corpus(corpus)
                        reran = rerun(
                            operations_file,
                            recorded,
                            corpus,
                            tools=args.tool,
                            timeout=args.timeout,
                        )
                    if args.json is not None:
                        write_json(
                            reran,
                            args.json,
                            [
                                operations_file,
                                recorded / "environment.json",
                                recorded / "observations.jsonl",
                            ],
                        )
                    sys.stdout.write(render_rerun(reran))
                    return exit_status(reran)
                if args.command == "fix":
                    repaired = fix_file(
                        args.file,
                        args.out,
                        args.reference,
                        args.json,
                        write_report=_write_fix_report,
                    )
                    return int(bool(repaired["not_fixed"]))
                return _run_check(args.file, args.reference, args.json, args.multiqc)
        except (_StopSignal, KeyboardInterrupt) as stop:
            print("vcf-gauntlet: Stopped before the end.", file=sys.stderr)
            return 128 + (
                stop.number if isinstance(stop, _StopSignal) else signal.SIGINT
            )
        except (ValueError, OSError, EOFError) as error:
            if args.command == "rerun":
                print(f"vcf-gauntlet: {error}", file=sys.stderr)
                return 2
            if args.command == "fix" and storage_is_full(error):
                message = (
                    "There is not enough free disk space. The fixer needs about three times "
                    "the size of the unpacked VCF in the folder of the output file"
                )
            else:
                message = " ".join(str(error).splitlines()).rstrip(".")
            print(f"vcf-gauntlet: {message}.", file=sys.stderr)
            return 2
    try:
        if args.command == "build":
            count = build_corpus(args.out, args.seed)
            print(f"Built {count} files in {args.out}")
        elif args.command == "verify":
            count = verify_corpus(args.directory)
            print(f"Verified {count} files in {args.directory}")
        elif args.command == "catalogue":
            rendered = render_catalogue(bundled_catalogue())
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(rendered, encoding="utf-8", newline="\n")
            print(f"Wrote catalogue to {args.out}")
        elif args.command == "observe":
            observe(
                args.operations,
                args.corpus,
                args.out,
                args.check,
                args.timeout,
                require_clean_exit0=args.require_clean_exit0,
                repairs_file=args.repairs,
                env_options=args.env,
            )
            print(f"Wrote observations to {args.out}")
        elif args.command == "usage":
            write_usage(args.out)
            print(f"Wrote usage guide to {args.out}")
        elif args.command == "site":
            write_site(args.results, args.corpus, args.out, runtime=args.runtime)
            print(f"Wrote site to {args.out}")
        elif args.command == "overview":
            write_overview(args.directory, args.out, compact=args.compact)
            print(f"Wrote overview to {args.out}")
        elif args.command == "repairs":
            write_repairs(args.directory, args.out)
            print(f"Wrote repairs to {args.out}")
        elif args.command == "summary":
            write_summary(args.directory, args.out)
            print(f"Wrote summary to {args.out}")
        else:
            write_results(args.directory, args.out)
            print(f"Wrote results to {args.out}")
    except EnvironmentOptionError as error:
        print(f"vcf-gauntlet: {error}", file=sys.stderr)
        return 2
    except (ValueError, OSError) as error:
        print(f"vcf-gauntlet: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
