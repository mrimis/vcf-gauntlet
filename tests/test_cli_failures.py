"""Check diagnostics, rollback and handler lifetime for interrupted commands."""

import errno
import signal
import sqlite3
from pathlib import Path

import pytest

from vcf_gauntlet import checker, fix_rewrite, fixer
from vcf_gauntlet.cli import main

CORPUS = Path(__file__).resolve().parents[1] / "corpus"
DEFECT = next((CORPUS / "defects").glob("VG004-*.vcf"))
FULL = (
    "vcf-gauntlet: There is not enough free disk space. The fixer needs about three "
    "times the size of the unpacked VCF in the folder of the output file.\n"
)
STOP = "vcf-gauntlet: Stopped before the end.\n"


def fix_args(folder):
    return [
        "fix",
        str(DEFECT),
        "--out",
        str(folder / "out.vcf"),
        "--json",
        str(folder / "result.json"),
    ]


def test_read_only_work_folder(tmp_path, monkeypatch, capsys):
    def read_only(*args, **kwargs):
        raise OSError(errno.EROFS, "read-only filesystem")

    monkeypatch.setattr(fixer, "TemporaryDirectory", read_only)
    assert main(fix_args(tmp_path)) == 2
    assert capsys.readouterr() == (
        "",
        "vcf-gauntlet: The folder of the output file cannot be written.\n",
    )
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    "code",
    [
        errno.ENOSPC,
        *([errno.EDQUOT] if hasattr(errno, "EDQUOT") else []),
    ],
)
def test_full_disk_during_round_write(tmp_path, monkeypatch, capsys, code):
    def fail(plan, target, **kwargs):
        target.write_bytes(b"partial")
        raise OSError(code, "write failed")

    monkeypatch.setattr(fix_rewrite.RewritePlan, "rewrite", fail)
    assert main(fix_args(tmp_path)) == 2
    assert capsys.readouterr() == ("", FULL)
    assert not list(tmp_path.iterdir())


def test_full_sqlite_database_during_check_in_fix(tmp_path, monkeypatch, capsys):
    connect = sqlite3.connect

    def limited_database(*args, **kwargs):
        db = connect(*args, **kwargs)
        db.execute("PRAGMA max_page_count = 1")
        return db

    monkeypatch.setattr(sqlite3, "connect", limited_database)
    assert main(fix_args(tmp_path)) == 2
    assert capsys.readouterr() == ("", FULL)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    "point", ["hard_link", "exclusive_copy", "verify", "json_write"]
)
def test_full_disk_during_publication(tmp_path, monkeypatch, capsys, point):
    out = tmp_path / "out.vcf"
    if point in ("hard_link", "exclusive_copy"):

        def no_link(*args):
            code = errno.ENOSPC if point == "hard_link" else errno.EPERM
            raise OSError(code, "link failed")

        monkeypatch.setattr(fixer.os, "link", no_link)
    if point == "exclusive_copy":
        copy = fixer.shutil.copyfileobj

        def partial(src, dst):
            if Path(dst.name) == out:
                dst.write(b"a few bytes")
                raise OSError(errno.ENOSPC, "copy failed")
            copy(src, dst)

        monkeypatch.setattr(fixer.shutil, "copyfileobj", partial)
    elif point == "verify":
        same = fixer._same_data

        def fail_after_link(src, expected):
            if Path(src.name) == out:
                raise OSError(errno.ENOSPC, "verification failed")
            return same(src, expected)

        monkeypatch.setattr(fixer, "_same_data", fail_after_link)
    elif point == "json_write":

        def separate_volume(*args):
            raise OSError(errno.EXDEV, "another volume")

        copy = fixer.shutil.copyfileobj

        def fail_report(src, dst):
            if Path(dst.name) == tmp_path / "result.json":
                dst.write(b"incomplete")
                raise OSError(errno.ENOSPC, "report write failed")
            copy(src, dst)

        monkeypatch.setattr(Path, "replace", separate_volume)
        monkeypatch.setattr(fixer.shutil, "copyfileobj", fail_report)
    assert main(fix_args(tmp_path)) == 2
    assert capsys.readouterr() == ("", FULL)
    assert not list(tmp_path.iterdir())


def handlers():
    return {
        name: signal.getsignal(getattr(signal, name))
        for name in ("SIGTERM", "SIGHUP", "SIGINT")
        if hasattr(signal, name)
    }


@pytest.mark.parametrize("command", ["check", "fix"])
def test_stop_handlers_installed_and_restored_on_success(
    command, tmp_path, monkeypatch
):
    before = handlers()
    visited = False
    line = checker._Checker.line

    def inspect(self, raw):
        nonlocal visited
        if not visited:
            current = handlers()
            assert all(callable(fn) and fn != before[k] for k, fn in current.items())
            visited = True
        line(self, raw)

    monkeypatch.setattr(checker._Checker, "line", inspect)
    args = [command, str(CORPUS / "base.vcf")]
    if command == "fix":
        args.extend(["--out", str(tmp_path / "fixed.vcf")])
    assert main(args) == 0
    assert visited and handlers() == before


@pytest.mark.parametrize("command", ["check", "fix"])
@pytest.mark.parametrize(
    "name",
    [
        "KeyboardInterrupt",
        "SIGTERM",
        "SIGINT",
        *(["SIGHUP"] if hasattr(signal, "SIGHUP") else []),
    ],
)
def test_stop_during_check_or_fix_cleans_up(
    command, name, tmp_path, monkeypatch, capsys
):
    before = handlers()

    def interrupt(*args, **kwargs):
        if command == "fix":
            assert list(tmp_path.rglob("round-*.vcf")) or list(
                tmp_path.rglob("order.sqlite")
            )
        if name == "KeyboardInterrupt":
            raise KeyboardInterrupt
        sig = getattr(signal, name)
        handler = signal.getsignal(sig)
        assert callable(handler) and handler != before[name]
        handler(sig, None)

    if command == "fix":
        monkeypatch.setattr(fix_rewrite.RewritePlan, "rewrite", interrupt)
        args = fix_args(tmp_path)
    else:
        monkeypatch.setattr(checker._Checker, "line", interrupt)
        args = ["check", str(DEFECT), "--json", str(tmp_path / "result.json")]
    expected = 130 if name == "KeyboardInterrupt" else 128 + getattr(signal, name)
    assert main(args) == expected
    assert capsys.readouterr() == ("", STOP)
    assert handlers() == before
    assert not list(tmp_path.iterdir())


def test_fresh_json_without_hard_links(tmp_path, monkeypatch):
    def unsupported(*args, **kwargs):
        raise OSError(errno.EPERM, "no hard links")

    monkeypatch.setattr(fixer.os, "link", unsupported)
    assert main(fix_args(tmp_path)) == 0
    assert {p.name for p in tmp_path.iterdir()} == {"out.vcf", "result.json"}


@pytest.mark.parametrize("failure", ["write", "flush"])
@pytest.mark.parametrize("existing", [False, True])
@pytest.mark.parametrize("separate_volume", [False, True])
def test_full_disk_writing_stdout(
    tmp_path, monkeypatch, capsys, failure, existing, separate_volume
):
    out = tmp_path / "out.vcf"
    dest = tmp_path / "result.json"
    if existing:
        dest.write_bytes(b"keep old report")
    if separate_volume:

        def separate_filesystems(staged, target):
            assert target == dest
            raise OSError(errno.EXDEV, "different devices")

        monkeypatch.setattr(Path, "replace", separate_filesystems)

    class FullStream:
        def write(self, text):
            assert out.read_bytes() == (CORPUS / "base.vcf").read_bytes()
            assert "vcf-gauntlet fix" in text and b'"rounds": 1' in dest.read_bytes()
            if failure == "write":
                raise OSError(errno.ENOSPC, "stdout write failed")
            return len(text)

        def flush(self):
            raise OSError(errno.ENOSPC, "stdout flush failed")

    with monkeypatch.context() as patch:
        patch.setattr("sys.stdout", FullStream())
        assert main(fix_args(tmp_path)) == 2
    assert capsys.readouterr().err == FULL
    if existing:
        assert list(tmp_path.iterdir()) == [dest]
        assert dest.read_bytes() == b"keep old report"
    else:
        assert not list(tmp_path.iterdir())


def test_stdout_failure_preserves_replaced_outputs(tmp_path, monkeypatch, capsys):
    out, report = tmp_path / "out.vcf", tmp_path / "result.json"
    report.write_bytes(b"old report")

    class FullStream:
        def write(self, text):
            for dest in (out, report):
                other = tmp_path / "other"
                other.write_bytes(b"another writer")
                other.replace(dest)
            raise OSError(errno.ENOSPC, "write failed")

    with monkeypatch.context() as patch:
        patch.setattr("sys.stdout", FullStream())
        assert main(fix_args(tmp_path)) == 2
    assert capsys.readouterr().err == FULL
    assert set(tmp_path.iterdir()) == {out, report}
    assert out.read_bytes() == report.read_bytes() == b"another writer"


@pytest.mark.skipif(not Path("/dev/full").is_char_device(), reason="requires /dev/full")
def test_redirected_stdout_full_at_process_exit(tmp_path):
    import subprocess
    import sys

    with Path("/dev/full").open("wb") as full:
        run = subprocess.run(
            [sys.executable, "-m", "vcf_gauntlet.cli", *fix_args(tmp_path)],
            stdout=full,
            stderr=subprocess.PIPE,
            text=True,
        )
    assert (run.returncode, run.stderr) == (2, FULL)
    assert not list(tmp_path.iterdir())
