import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from vcf_gauntlet import __version__
from vcf_gauntlet.cli import DEFAULT_SEED, build_corpus, main


def snapshot(directory: Path) -> dict[str, bytes]:
    return {path.name: path.read_bytes() for path in directory.iterdir()}


def test_builds_are_identical_and_manifest_matches(tmp_path: Path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    assert main(["build", "--out", str(first)]) == 0
    assert main(["build", "--out", str(second)]) == 0
    files = snapshot(first)
    assert snapshot(second) == files
    assert snapshot(Path(__file__).resolve().parents[1] / "corpus") == files
    assert set(files) == {
        "base.vcf",
        "reference.fa",
        "reference.fa.fai",
        "manifest.json",
    }
    assert all(b"\r" not in content for content in files.values())
    manifest = json.loads(files["manifest.json"])
    assert manifest["generator_version"] == __version__
    assert manifest["seed"] == DEFAULT_SEED
    assert [entry["path"] for entry in manifest["files"]] == sorted(
        files.keys() - {"manifest.json"}
    )
    for entry in manifest["files"]:
        content = files[entry["path"]]
        assert entry["defect_id"] is None
        assert entry["size"] == len(content)
        assert entry["sha256"] == hashlib.sha256(content).hexdigest()
    assert main(["verify", str(first)]) == 0
    (first / "base.vcf").write_bytes(b"corrupted\n")
    assert main(["build", "--out", str(first)]) == 0
    assert snapshot(first) == files


def test_cli_seed_and_version(tmp_path: Path) -> None:
    def invoke(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "vcf_gauntlet.cli", *args],
            capture_output=True,
            text=True,
            check=True,
        )

    assert invoke("--version").stdout.strip() == f"vcf-gauntlet {__version__}"
    invoke("build", "--out", str(tmp_path), "--seed", "second seed")
    assert (
        json.loads((tmp_path / "manifest.json").read_bytes())["seed"] == "second seed"
    )
    assert "Verified 4 files" in invoke("verify", str(tmp_path)).stdout


@pytest.mark.parametrize(
    "filename", ["base.vcf", "reference.fa", "reference.fa.fai", "manifest.json"]
)
def test_verify_rejects_changed_bytes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], filename: str
) -> None:
    build_corpus(tmp_path)
    with (tmp_path / filename).open("ab") as stream:
        stream.write(b"\n")
    assert main(["verify", str(tmp_path)]) != 0
    error = capsys.readouterr().err
    assert filename in error
    assert "sha256" in error


def test_verify_missing_and_additional_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    build_corpus(tmp_path)
    extra = tmp_path / "other.txt"
    extra.write_bytes(b"keep this")
    assert main(["verify", str(tmp_path)]) != 0
    assert "other.txt" in capsys.readouterr().err
    assert main(["build", "--out", str(tmp_path)]) != 0
    assert extra.read_bytes() == b"keep this"
    extra.unlink()
    (tmp_path / "reference.fa.fai").unlink()
    assert main(["verify", str(tmp_path)]) != 0
    assert "missing file" in capsys.readouterr().err


def test_verify_detects_invalid_seed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    build_corpus(tmp_path)
    manifest = tmp_path / "manifest.json"
    manifest.write_text('{"seed": false}', encoding="utf-8")
    assert main(["verify", str(tmp_path)]) != 0
    assert "expected a string seed" in capsys.readouterr().err


def test_failed_publish_restores_previous_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    build_corpus(tmp_path)
    original = snapshot(tmp_path)
    replace = Path.replace

    def interrupted(path: Path, target: Path) -> Path:
        if (
            path.name == "reference.fa.fai"
            and path.parent.name == ".vcf-gauntlet-build"
        ):
            raise OSError("simulated failure publishing the index")
        return replace(path, target)

    monkeypatch.setattr(Path, "replace", interrupted)
    assert main(["build", "--out", str(tmp_path), "--seed", "new seed"]) == 1
    assert snapshot(tmp_path) == original
