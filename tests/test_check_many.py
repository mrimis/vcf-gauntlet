import io
import json
import os
import signal
import stat
import sys
from pathlib import Path

import pytest

from vcf_gauntlet import check_many as batch
from vcf_gauntlet.cli import main

CORPUS = Path(__file__).resolve().parents[1] / "corpus"


@pytest.mark.parametrize(
    ("paths", "names"),
    [
        ("a.vcf b.vcf", "a.vcf b.vcf"),
        (
            "s1/variants.vcf.gz s2/variants.vcf.gz other.vcf",
            "s1_variants.vcf.gz s2_variants.vcf.gz other.vcf",
        ),
        ("a/x/t.vcf b/x/t.vcf c/y/t.vcf", "a_x_t.vcf b_x_t.vcf y_t.vcf"),
        ("x_t.vcf a/x/t.vcf b/x/t.vcf", "x_t.vcf a_x_t.vcf b_x_t.vcf"),
        ("d/Sample.vcf e/sample.vcf", "d_Sample.vcf e_sample.vcf"),
        ("A/x.vcf a/x.vcf", "A_x.vcf 2_a_x.vcf"),
        (
            "run1/calls.vcf.gz run2/calls.vcf.gz run1_calls.vcf.gz",
            "run1_calls.vcf.gz run2_calls.vcf.gz 2_run1_calls.vcf.gz",
        ),
        ("only/one/file.vcf", "file.vcf"),
        (
            "deep/a/b/c.vcf deep/a/d/c.vcf deep/e/b/c.vcf",
            "a_b_c.vcf d_c.vcf e_b_c.vcf",
        ),
        ("X.vcf x.vcf x.VCF", "X.vcf 2_x.vcf 3_x.VCF"),
        ("A/n.vcf a/n.vcf 2_a_n.vcf", "A_n.vcf 2_a_n.vcf 2_2_a_n.vcf"),
    ],
)
def test_row_names_with_relative_and_absolute_paths(
    tmp_path, monkeypatch, paths, names
):
    monkeypatch.chdir(tmp_path)
    assert batch.row_names(paths.split()) == names.split()
    absolute = [os.path.abspath(path) for path in paths.split()]
    monkeypatch.chdir(tmp_path.parent)
    assert batch.row_names(absolute) == names.split()


def test_repeated_paths_keep_first_spelling_and_place():
    files = ["a.vcf", "./a.vcf", "b/../a.vcf", "c.vcf", "a.vcf"]
    assert batch.input_files(files, None) == ["a.vcf", "c.vcf"]


@pytest.mark.parametrize("stdin", [False, True])
def test_list_follows_arguments_and_preserves_spelling(
    tmp_path, monkeypatch, capsys, stdin
):
    monkeypatch.chdir(tmp_path)
    for name in ("first.vcf", "next.vcf", "end.vcf"):
        Path(name).write_bytes((CORPUS / "base.vcf").read_bytes())
    payload = b"\xef\xbb\xbf  next.vcf  \r\n\n \t ./first.vcf \xc2\x85 end.vcf \n"
    if stdin:
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(payload)))
        source = "-"
    else:
        source = "list.txt"
        Path(source).write_bytes(payload)
    assert main(["check-many", "./first.vcf", "--list", source, "--out", "table"]) == 0
    summary = json.loads(Path("table/summary.json").read_bytes())
    assert [r["file"] for r in summary["results"]] == [
        "./first.vcf",
        "next.vcf",
        "end.vcf",
    ]
    assert capsys.readouterr().err.splitlines() == [
        "File 1 of 3: first.vcf",
        "File 2 of 3: next.vcf",
        "File 3 of 3: end.vcf",
    ]
    assert not list(Path(".").glob(".vcf-gauntlet-*"))


@pytest.mark.parametrize(
    ("arguments", "reason"),
    [
        (["--list", "missing", "--out", "existing"], "The list could not be read."),
        (
            ["--list", "empty", "--out", "existing"],
            "Give at least one VCF file, as FILE or in a list with --list.",
        ),
        (
            ["--out", "out"],
            "Give at least one VCF file, as FILE or in a list with --list.",
        ),
        (
            ["file", "--out", "existing"],
            "The output folder exists already. Choose a new folder.",
        ),
        (
            ["file", "--out", "empty"],
            "The output folder exists already. Choose a new folder.",
        ),
        (
            ["file", "--out", "missing/out", "--reference", "missing.fa"],
            "The folder that would hold the output folder does not exist.",
        ),
        (
            ["file", "--out", "empty/out"],
            "The folder that would hold the output folder does not exist.",
        ),
        (
            ["file", "--out", "out", "--reference", "missing.fa"],
            "The reference FASTA could not be read.",
        ),
        (
            ["file", "--out", "out", "--reference", "empty"],
            "The reference needs a readable index, which samtools faidx writes.",
        ),
    ],
)
def test_preflight_failure_leaves_folder_untouched(
    tmp_path, monkeypatch, capsys, arguments, reason
):
    monkeypatch.chdir(tmp_path)
    Path("existing").mkdir()
    Path("empty").touch()
    monkeypatch.setattr(batch, "check_file", lambda *a, **kw: pytest.fail("VCF read"))
    assert main(["check-many", *arguments]) == 2
    assert capsys.readouterr() == ("", f"vcf-gauntlet: {reason}\n")
    assert sorted(p.name for p in tmp_path.iterdir()) == ["empty", "existing"]


def test_broken_output_symlink_is_left_in_place(tmp_path, capsys):
    dest = tmp_path / "folder"
    try:
        dest.symlink_to("missing", target_is_directory=True)
    except OSError:
        pytest.skip("symlinks are unavailable")
    assert main(["check-many", "file", "--out", str(dest)]) == 2
    assert capsys.readouterr() == (
        "",
        "vcf-gauntlet: The output folder exists already. Choose a new folder.\n",
    )
    assert dest.is_symlink()


def test_reference_and_index_are_opened_once(tmp_path, monkeypatch):
    reference = CORPUS / "reference.fa"
    index = reference.with_suffix(".fa.fai")
    counts = {reference: 0, index: 0}
    original = Path.open

    def track(path, *args, **kwargs):
        if path in counts:
            counts[path] += 1
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", track)
    dest = tmp_path / "reports"
    files = [CORPUS / "base.vcf", CORPUS / "defects/VG015-positions-zero-based.vcf"]
    assert (
        main(
            [
                "check-many",
                *map(str, files),
                "--reference",
                str(reference),
                "--out",
                str(dest),
            ]
        )
        == 1
    )
    assert counts == {reference: 1, index: 1}
    sibling = tmp_path / "normal"
    sibling.mkdir()
    assert stat.S_IMODE(dest.stat().st_mode) == stat.S_IMODE(sibling.stat().st_mode)
    assert not list(tmp_path.glob(".vcf-gauntlet-*"))


def test_staging_folder_creation_error(tmp_path, monkeypatch, capsys):
    def denied(*args, **kwargs):
        raise PermissionError

    monkeypatch.setattr(Path, "mkdir", denied)
    assert main(["check-many", "file", "--out", str(tmp_path / "out")]) == 2
    assert capsys.readouterr() == (
        "",
        "vcf-gauntlet: The output folder cannot be made.\n",
    )
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("stop", [False, True])
def test_interrupted_batch_removes_partial_tree(tmp_path, monkeypatch, capsys, stop):
    def interrupt(report, destination, inputs):
        assert (destination.parent / "reports/base.vcf.txt").is_file()
        if stop:
            handler = signal.getsignal(signal.SIGTERM)
            assert callable(handler)
            handler(signal.SIGTERM, None)
        raise OSError("write failed")

    monkeypatch.setattr(batch, "write_json", interrupt)
    args = ["check-many", str(CORPUS / "base.vcf"), "--out", str(tmp_path / "out")]
    assert main(args) == (128 + signal.SIGTERM if stop else 2)
    expected = "Stopped before the end." if stop else "write failed."
    assert capsys.readouterr() == (
        "",
        f"File 1 of 1: base.vcf\nvcf-gauntlet: {expected}\n",
    )
    assert not list(tmp_path.iterdir())


def test_competing_output_survives_publication(tmp_path, monkeypatch, capsys):
    dest = tmp_path / "table"
    original = batch.write_json

    def claim_folder(*args):
        original(*args)
        if not dest.exists():
            dest.mkdir()
            (dest / "mine").touch()

    monkeypatch.setattr(batch, "write_json", claim_folder)
    assert main(["check-many", str(CORPUS / "base.vcf"), "--out", str(dest)]) == 2
    assert capsys.readouterr().err.endswith(
        "vcf-gauntlet: The output folder exists already. Choose a new folder.\n"
    )
    assert list(dest.iterdir()) == [dest / "mine"]
    assert list(tmp_path.iterdir()) == [dest]


@pytest.mark.parametrize("stop", [False, True], ids=["stdout-error", "sigterm"])
def test_interrupted_report_keeps_published_folder(tmp_path, monkeypatch, capsys, stop):
    dest = tmp_path / "table"
    files = [
        "summary.tsv",
        "summary.json",
        "vcf-gauntlet_mqc.json",
        "reports/base.vcf.txt",
    ]
    complete = tmp_path / "complete"
    args = ["check-many", str(CORPUS / "base.vcf"), "--out"]
    assert main([*args, str(complete)]) == 0
    capsys.readouterr()

    class InterruptedStream:
        def write(self, text):
            assert (dest / "reports/base.vcf.txt").is_file()
            if stop:
                handler = signal.getsignal(signal.SIGTERM)
                assert callable(handler)
                handler(signal.SIGTERM, None)
            raise OSError("could not write report")

    with monkeypatch.context() as patch:
        patch.setattr(sys, "stdout", InterruptedStream())
        assert main([*args, str(dest)]) == (128 + signal.SIGTERM if stop else 2)
    expected = "Stopped before the end." if stop else "could not write report."
    assert capsys.readouterr().err.endswith(f"vcf-gauntlet: {expected}\n")
    assert set(tmp_path.iterdir()) == {dest, complete}
    for name in files:
        assert (dest / name).read_bytes() == (complete / name).read_bytes()
