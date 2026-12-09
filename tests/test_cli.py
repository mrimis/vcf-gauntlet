import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from vcf_gauntlet import __version__
from vcf_gauntlet.catalogue import bundled_catalogue
from vcf_gauntlet.cli import DEFAULT_SEED, build_corpus, main
from vcf_gauntlet.defects import INJECTORS

CRLF_PATH = "defects/VG008-crlf-line-endings.vcf"
NO_FINAL_LF_PATH = "defects/VG020-no-final-newline.vcf"


def snapshot(directory: Path) -> dict[str, bytes]:
    return {
        path.relative_to(directory).as_posix(): path.read_bytes()
        for path in directory.rglob("*")
        if path.is_file()
    }


def test_builds_are_identical_and_manifest_matches(tmp_path: Path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    assert main(["build", "--out", str(first)]) == 0
    assert main(["build", "--out", str(second)]) == 0
    files = snapshot(first)
    assert snapshot(second) == files
    assert snapshot(Path(__file__).resolve().parents[1] / "corpus") == files
    defect_ids = {
        f"defects/{entry.id}-{entry.slug}.vcf": entry.id
        for entry in bundled_catalogue()
    }
    assert set(files) == {
        "base.vcf",
        "reference.dict",
        "reference.fa",
        "reference.fa.fai",
        "samples.psam",
        "manifest.json",
        *defect_ids,
    }
    assert all(
        b"\r" not in content for name, content in files.items() if name != CRLF_PATH
    )
    assert files[CRLF_PATH] == files["base.vcf"].replace(b"\n", b"\r\n")
    assert {name for name, content in files.items() if not content.endswith(b"\n")} == {
        NO_FINAL_LF_PATH
    }
    assert files["samples.psam"] == b"#IID\tSEX\nS1\t2\nS2\t2\nS3\t2\n"
    manifest = json.loads(files["manifest.json"])
    assert manifest["generator_version"] == __version__
    assert manifest["seed"] == DEFAULT_SEED
    assert [entry["path"] for entry in manifest["files"]] == sorted(
        files.keys() - {"manifest.json"}
    )
    for entry in manifest["files"]:
        content = files[entry["path"]]
        assert entry["defect_id"] == defect_ids.get(entry["path"])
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
            cwd=tmp_path,
        )

    assert invoke("--version").stdout.strip() == f"vcf-gauntlet {__version__}"
    invoke("build", "--out", str(tmp_path), "--seed", "second seed")
    assert (
        json.loads((tmp_path / "manifest.json").read_bytes())["seed"] == "second seed"
    )
    assert "Verified 26 files" in invoke("verify", str(tmp_path)).stdout
    invoke("catalogue", "--out", "catalogue.md")
    rendered = (tmp_path / "catalogue.md").read_bytes()
    assert b"VG001" in rendered and b"VG020" in rendered
    assert b"\r" not in rendered


@pytest.mark.parametrize(
    "filename",
    [
        "base.vcf",
        "reference.dict",
        "reference.fa",
        "reference.fa.fai",
        "samples.psam",
        "manifest.json",
        CRLF_PATH,
    ],
)
def test_verify_rejects_changed_bytes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], filename: str
) -> None:
    build_corpus(tmp_path)
    with (tmp_path / filename).open("ab") as stream:
        stream.write(b"\n")
    assert main(["verify", str(tmp_path)]) != 0
    error = capsys.readouterr().err
    assert str(Path(filename)) in error
    assert "sha256" in error


@pytest.mark.parametrize("extra_path", ["other.txt", "defects/other.txt"])
def test_verify_missing_and_additional_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], extra_path: str
) -> None:
    build_corpus(tmp_path)
    extra = tmp_path / extra_path
    extra.write_bytes(b"keep this")
    assert main(["verify", str(tmp_path)]) != 0
    assert "other.txt" in capsys.readouterr().err
    assert main(["build", "--out", str(tmp_path)]) != 0
    assert extra.read_bytes() == b"keep this"
    extra.unlink()
    (tmp_path / CRLF_PATH).unlink()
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


@pytest.mark.parametrize(
    "legacy", [True, False], ids=["foundation-corpus", "defect-corpus"]
)
def test_failed_publish_restores_previous_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, legacy: bool
) -> None:
    build_corpus(tmp_path)
    if legacy:
        for path in (tmp_path / "defects").iterdir():
            path.unlink()
        (tmp_path / "defects").rmdir()
        manifest_path = tmp_path / "manifest.json"
        manifest = json.loads(manifest_path.read_bytes())
        manifest["files"] = [
            entry for entry in manifest["files"] if entry["defect_id"] is None
        ]
        manifest_path.write_bytes(
            (json.dumps(manifest, indent=2) + "\n").encode("ascii")
        )
    original = snapshot(tmp_path)
    replace = Path.replace

    def interrupted(path: Path, target: Path) -> Path:
        if (
            path.name == Path(CRLF_PATH).name
            and path.parent.parent.name == ".vcf-gauntlet-build"
        ):
            raise OSError("simulated failure publishing the CRLF file")
        return replace(path, target)

    monkeypatch.setattr(Path, "replace", interrupted)
    assert main(["build", "--out", str(tmp_path), "--seed", "new seed"]) == 1
    assert snapshot(tmp_path) == original
    assert (tmp_path / "defects").exists() != legacy
    monkeypatch.undo()
    assert main(["build", "--out", str(tmp_path)]) == 0
    assert main(["verify", str(tmp_path)]) == 0


def test_build_rejects_missing_injector_before_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delitem(INJECTORS, "VG008")
    target = tmp_path / "corpus"
    assert main(["build", "--out", str(target)]) != 0
    assert "missing injectors ['VG008']" in capsys.readouterr().err
    assert not target.exists()
