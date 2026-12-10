"""Compare the browser adapter with the installed native CLI."""

import gzip
import json
import os
import signal
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from vcf_gauntlet import browser, cli, fixer
from vcf_gauntlet.cli import main

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "corpus"
VCFS = [CORPUS / "base.vcf", *sorted((CORPUS / "defects").glob("*.vcf"))]


@pytest.mark.parametrize("case", VCFS, ids=lambda path: path.stem)
@pytest.mark.parametrize("command", ["check", "fix"])
def test_browser_adapter_matches_cli(case, command, tmp_path):
    output = tmp_path / "fixed.vcf"
    args = [command, str(case), "--reference", str(CORPUS / "reference.fa")]
    if command == "fix":
        args.extend(["--out", str(output)])
    native = subprocess.run(
        [sys.executable, "-m", "vcf_gauntlet.cli", *args],
        capture_output=True,
        text=True,
    )
    assert native.returncode in (0, 1)
    if output.exists():
        output.unlink()
    assert browser.run(args) == (native.returncode, native.stdout, native.stderr)


def test_run_captures_argparse_exits():
    code, stdout, stderr = browser.run(["--help"])
    assert code == 0 and "usage:" in stdout and not stderr
    code, stdout, stderr = browser.run(["check"])
    assert code == 2 and not stdout and "required" in stderr


@pytest.mark.parametrize("gzip_input", [False, True])
def test_unpacked_size_counts_bytes_not_suffixes(tmp_path, gzip_input):
    data = b"a\r\n" + b"C" * 150_000
    path = tmp_path / ("no-extension" if gzip_input else "looks-compressed.vcf.gz")
    path.write_bytes(gzip.compress(data) if gzip_input else data)
    assert browser.unpacked_size_exceeds(path, len(data) - 1)
    assert not browser.unpacked_size_exceeds(path, len(data))
    assert not browser.unpacked_size_exceeds(path, len(data) + 1)


@pytest.mark.parametrize("name", ["SIGHUP", "SIGINT"])
@pytest.mark.parametrize("command", ["check", "fix"])
def test_ignored_signals_stay_ignored(name, command, monkeypatch, tmp_path):
    if not hasattr(signal, name):
        pytest.skip(f"{name} is unavailable")
    number = getattr(signal, name)
    previous = signal.signal(number, signal.SIG_IGN)
    seen = []
    fn = cli.check_file if command == "check" else fixer.check_file

    def inspect(*args, **kwargs):
        seen.append(signal.getsignal(number))
        return fn(*args, **kwargs)

    monkeypatch.setattr(cli if command == "check" else fixer, "check_file", inspect)
    args = [command, str(CORPUS / "base.vcf")]
    if command == "fix":
        args.extend(["--out", str(tmp_path / "fixed.vcf")])
    try:
        assert main(args) == 0
        assert seen and all(value == signal.SIG_IGN for value in seen)
        assert signal.getsignal(number) == signal.SIG_IGN
    finally:
        signal.signal(number, previous)


def test_fix_without_os_link_is_verified(tmp_path, monkeypatch):
    fixed = tmp_path / "fixed.vcf"
    original_verify = fixer._verified_copy
    verified = []

    def inspect(path, plain, bgzf):
        original_verify(path, plain, bgzf)
        verified.append(path)

    monkeypatch.delattr(os, "link")
    monkeypatch.setattr(fixer, "_verified_copy", inspect)
    report = tmp_path / "report.json"
    report.write_text("previous report", encoding="utf-8")
    source = next((CORPUS / "defects").glob("VG004-*.vcf"))
    assert main(["fix", str(source), "--out", str(fixed), "--json", str(report)]) == 0
    assert fixed in verified
    assert fixed.read_bytes() == (CORPUS / "base.vcf").read_bytes()
    assert json.loads(report.read_bytes())["rounds"] == 1


def test_documented_runtime_digests_and_browser_link():
    import vcf_gauntlet

    data = tomllib.loads(
        (Path(vcf_gauntlet.__file__).parent / "web/pyodide.toml").read_text(
            encoding="utf-8"
        )
    )
    method = (
        (ROOT / "docs/METHOD.md")
        .read_text(encoding="utf-8")
        .split("## The page in the browser\n", 1)[1]
    )
    for value in [
        data["version"],
        data["url"],
        data["sha256"],
        *data["files"].values(),
    ]:
        assert value in method
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    intro = readme.split("A Variant Call Format", 1)[1].split("\n\n", 2)
    assert (
        intro[1]
        == "Try it in the browser, with nothing to install: [Check your VCF](https://mrimis.github.io/vcf-gauntlet/check.html). The file stays on your computer."
    )
