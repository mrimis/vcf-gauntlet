"""Verify the browser package, example and offline runtime fetch/install paths."""

import hashlib
import io
import json
import shutil
import stat
import subprocess
import sys
import tarfile
import tomllib
from pathlib import Path
from zipfile import ZipFile

import pytest

from vcf_gauntlet import web_assets
from vcf_gauntlet.check_report import check_file
from vcf_gauntlet.cli import main
from vcf_gauntlet.fixer import fix_file

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "corpus"
DEMOSHA = "f483f8120c9e0315ed13fc629eacd5f5c7d0a76d1b3b643c2b0d987583fd6566"


def assets(runtime=None):
    return web_assets.web_assets(
        (CORPUS / "base.vcf").read_bytes(),
        (CORPUS / "reference.fa").read_bytes(),
        runtime,
    )


def test_demo_matches_the_known_combination(tmp_path):
    demo, out = tmp_path / "demo.vcf", tmp_path / "fixed.vcf"
    payload = assets()["app/demo.vcf"]
    assert len(payload) == 3138 and hashlib.sha256(payload).hexdigest() == DEMOSHA
    demo.write_bytes(payload)
    fasta = CORPUS / "reference.fa"
    before = check_file(demo, fasta)
    findings = {d["id"] for d in before["defects"] if d["status"] == "found"}
    assert findings == {"VG004", "VG008", "VG013", "VG015", "VG019"}
    fixed = fix_file(demo, out, fasta)
    assert fixed["rounds"] == 1
    assert (
        out.read_bytes() == next((CORPUS / "defects").glob("VG015-*.vcf")).read_bytes()
    )
    assert {
        d["id"] for d in check_file(out, fasta)["defects"] if d["status"] == "found"
    } == {"VG015"}


def test_browser_zip_has_package_sources_and_wheel_data():
    data = assets()["app/vcf_gauntlet.zip"]
    assert web_assets.package_zip() == data
    with ZipFile(io.BytesIO(data)) as archive:
        names = archive.namelist()
        assert names == sorted(set(names))
        assert all(n.startswith("vcf_gauntlet/") for n in names)
        assert all("__pycache__" not in n and not n.endswith(".pyc") for n in names)
        for member in archive.infolist():
            assert member.date_time == (1980, 1, 1, 0, 0, 0)
            assert stat.S_IMODE(member.external_attr >> 16) == 0o644
        expected = {}
        src = ROOT / "src"
        for path in src.rglob("*"):
            if path.is_file() and path.suffix in {".py", ".css", ".toml", ".js"}:
                expected[path.relative_to(src).as_posix()] = path
        wheel = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        includes = wheel["tool"]["hatch"]["build"]["targets"]["wheel"]["force-include"]
        for source, destination in includes.items():
            path = ROOT / source
            if path.is_dir():
                for p in path.rglob("*"):
                    if p.is_file() and not any(
                        part.startswith(".") for part in p.relative_to(path).parts
                    ):
                        expected[destination + "/" + p.relative_to(path).as_posix()] = p
            else:
                expected[destination] = path
        assert names == sorted(expected)
        for name, path in expected.items():
            assert archive.read(name) == path.read_bytes(), name


def test_extracted_browser_package_reproduces_checkout_report(tmp_path):
    extracted = tmp_path / "standalone"
    with ZipFile(io.BytesIO(assets()["app/vcf_gauntlet.zip"])) as archive:
        archive.extractall(extracted)
    check = [
        "check",
        str(next((CORPUS / "defects").glob("VG015-*.vcf"))),
        "--reference",
        str(CORPUS / "reference.fa"),
    ]
    # Isolated mode plus -S retains the standard library and skips editable
    # installations, site-packages, the working directory and PYTHONPATH.
    script = (
        "import sys; from pathlib import Path; root=Path(sys.argv.pop(1));"
        "sys.path.insert(0,str(root)); from vcf_gauntlet import cli;"
        "assert Path(cli.__file__).is_relative_to(root); raise SystemExit(cli.main())"
    )

    def invoke(root):
        return subprocess.run(
            [sys.executable, "-I", "-S", "-c", script, str(root), *check],
            cwd=tmp_path,
            capture_output=True,
            check=False,
        )

    checkout, browser_package = invoke(ROOT / "src"), invoke(extracted)
    assert checkout.returncode == browser_package.returncode == 1
    assert checkout.stderr == browser_package.stderr == b""
    assert b"VG015" in checkout.stdout
    assert checkout.stdout == browser_package.stdout


def local_pin(directory, archive_sha, url, hashes):
    contents = [
        'version = "test"',
        f"url = {json.dumps(url)}",
        f'sha256 = "{archive_sha}"',
        "[files]",
        *(f'{json.dumps(name)} = "{digest}"' for name, digest in hashes.items()),
    ]
    directory.mkdir(parents=True, exist_ok=True)
    pin = directory / "pyodide.toml"
    pin.write_text("\n".join(contents) + "\n", encoding="utf-8")
    return pin


@pytest.mark.parametrize("damage", ["none", "archive", "file", "missing"])
def test_offline_fetch_checks_all_digests_before_writing(tmp_path, damage):
    root = tmp_path / "checkout"
    tools = root / "tools"
    tools.mkdir(parents=True)
    script = tools / "fetch_pyodide.py"
    shutil.copyfile(ROOT / "tools" / script.name, script)
    archive = tmp_path / "local-runtime.tgz"
    files = {name: name.encode("ascii") for name in web_assets.runtime_pin().files}
    last = list(files)[-1]
    with tarfile.open(archive, "w:gz") as tar:
        for name, data in files.items():
            if name == last and damage == "missing":
                continue
            item = tarfile.TarInfo("package/" + name)
            item.size = len(data)
            tar.addfile(item, io.BytesIO(data))
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    if damage == "file":
        hashes[last] = "0" * 64
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    local_pin(
        root / "src/vcf_gauntlet/web",
        "0" * 64 if damage == "archive" else digest,
        archive.as_uri(),
        hashes,
    )
    out = tmp_path / "runtime"
    out.mkdir()
    marker = out / next(iter(files))
    marker.write_bytes(b"previous bytes")
    result = subprocess.run(
        [sys.executable, str(script), "--out", str(out)],
        capture_output=True,
        text=True,
        check=False,
    )
    if damage == "none":
        assert result.returncode == 0 and result.stderr == ""
        assert {p.name: p.read_bytes() for p in out.iterdir()} == files
    else:
        assert result.returncode == 1 and len(result.stderr.splitlines()) == 1
        assert (archive.name if damage == "archive" else last) in result.stderr
        assert (
            list(out.iterdir()) == [marker] and marker.read_bytes() == b"previous bytes"
        )


def test_site_runtime_files_and_notice_from_stand_in_pin(tmp_path, monkeypatch, capsys):
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    files = {name: name.encode() for name in web_assets.runtime_pin().files}
    for name, data in files.items():
        (runtime / name).write_bytes(data)
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    pin = local_pin(tmp_path / "pin", "0" * 64, "file:///stand-in.tgz", hashes)
    monkeypatch.setattr(web_assets, "_PIN", pin)
    out = tmp_path / "site"
    command = [
        "site",
        "--results",
        str(ROOT / "results"),
        "--corpus",
        str(CORPUS),
        "--out",
        str(out),
    ]

    def snapshot():
        return {
            p.relative_to(out).as_posix(): p.read_bytes()
            for p in out.rglob("*")
            if p.is_file()
        }

    assert main(command) == 0
    bare = snapshot()
    assert len(bare) == 69
    assert {n for n in bare if n.startswith("app/")} == {
        "app/vcf_gauntlet.zip",
        "app/check.js",
        "app/worker.js",
        "app/demo.vcf",
    }
    with_runtime = command + ["--runtime", str(runtime)]
    assert main(with_runtime) == 0
    full = snapshot()
    assert len(full) == 75
    assert {name: value for name, value in full.items() if name not in bare} == {
        **{"app/pyodide/" + name: data for name, data in files.items()},
        "app/pyodide/NOTICE.txt": b"Pyodide test. Licence: Mozilla Public License 2.0. Source: https://github.com/pyodide/pyodide. These files are unchanged copies from file:///stand-in.tgz.\n",
    }
    capsys.readouterr()
    bad = list(files)[-1]
    for damage in ("wrong bytes", "missing"):
        if damage == "wrong bytes":
            (runtime / bad).write_bytes(b"unexpected")
        else:
            (runtime / bad).unlink()
        assert main(with_runtime) != 0
        stderr = capsys.readouterr().err
        assert len(stderr.splitlines()) == 1 and bad in stderr
        assert snapshot() == full


def test_bundled_operations_match_the_record_and_include_each_script():
    with ZipFile(io.BytesIO(web_assets.package_zip())) as archive:
        tools = "vcf_gauntlet/_tools/"
        data = archive.read(tools + "operations.toml")
        env = json.loads(archive.read("vcf_gauntlet/_results/environment.json"))
        assert hashlib.sha256(data).hexdigest() == env["operations_sha256"]
        versions = {}
        for operation in tomllib.loads(data.decode())["operation"]:
            command = operation["version_command"]
            assert versions.setdefault(operation["tool"], command) == command
            for step in operation["steps"]:
                for arg in step["args"]:
                    if arg.startswith("{tools}/"):
                        path = arg.removeprefix("{tools}/")
                        assert (
                            archive.read(tools + path)
                            == (ROOT / "tools" / path).read_bytes()
                        )
        assert set(versions) == set(env["tool_versions"])
