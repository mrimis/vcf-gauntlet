"""Exercise the real fixer against independent expected bytes and checker findings."""

import gzip
import itertools
import socket
import struct
import subprocess
import sys
import tracemalloc
import zlib
from collections import Counter
from pathlib import Path

import pytest

from vcf_gauntlet.cli import main
from vcf_gauntlet.defects import INJECTORS
from vcf_gauntlet.fixer import fix_file
from vcf_gauntlet.reference import build_reference

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "corpus"
REF = CORPUS / "reference.fa"
BASE = CORPUS / "base.vcf"
FILES = [BASE, *sorted((CORPUS / "defects").glob("*.vcf"))]
REPAIRABLE = "VG001 VG002 VG003 VG004 VG008 VG009 VG010 VG012 VG013 VG019 VG020".split()
ALONE = set("VG004 VG008 VG009 VG012 VG013 VG019 VG020".split())
NEED_REF = set("VG001 VG003 VG005 VG006 VG010 VG014 VG015".split())
COLUMNS = b"#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n"
T = b"##contig=<ID=chrT,length=12>\n"
U = b"##contig=<ID=chrU,length=12>\n"
Q = b"##contig=<ID=chrQ,length=12>\n"
HEADER = b"##fileformat=VCFv4.2\n"


def record(pos, chrom="chrT", ref="A", alt="C", id="."):
    return f"{chrom}\t{pos}\t{id}\t{ref}\t{alt}\t.\tPASS\t.\n".encode()


def make_reference(folder):
    p = folder / "genome.fa"
    p.write_bytes(b">chrT\nAAAAAAAAAAAA\n>chrU\nAAAAAAAAAAAA\n")
    (folder / "genome.fa.fai").write_bytes(
        b"chrT\t12\t6\t12\t13\nchrU\t12\t25\t12\t13\n"
    )
    return p


def repair(tmp, data, *, reference=False, suffix=".vcf"):
    path = tmp / "source.data"
    path.write_bytes(data)
    out = tmp / ("out" + suffix)
    report = fix_file(path, out, make_reference(tmp) if reference else None)
    assert path.read_bytes() == data
    return report, out.read_bytes()


def fixed_ids(report):
    return {d["id"] for d in report["fixed"]}


@pytest.mark.parametrize("file", FILES, ids=lambda p: p.stem)
@pytest.mark.parametrize("with_reference", [False, True], ids=["alone", "reference"])
def test_corpus_and_second_run(tmp_path, file, with_reference):
    defect = file.name[:5] if file != BASE else None
    fixable = REPAIRABLE if with_reference else ALONE
    ref = REF if with_reference else None
    out = tmp_path / "one.vcf"
    first = fix_file(file, out, ref)
    expected = defect in fixable
    assert out.read_bytes() == (BASE if expected else file).read_bytes()
    assert fixed_ids(first) == ({defect} if expected else set())
    assert first["rounds"] == int(expected)
    left = {d["id"]: d for d in first["not_fixed"]}
    pending = (
        {defect}
        if defect and not expected and (with_reference or defect not in NEED_REF)
        else set()
    )
    assert set(left) == pending
    if pending:
        orig = next(d for d in first["before"]["defects"] if d["id"] == defect)
        reason = (
            "The fixer needs a reference for this. Run it again with --reference."
            if defect == "VG002"
            else orig["fix"]
        )
        assert left[defect]["reason"] == reason
    second = tmp_path / "two.vcf"
    again = fix_file(out, second, ref)
    assert again["rounds"] == 0
    assert second.read_bytes() == out.read_bytes()


@pytest.mark.parametrize(
    ("data", "expected", "rounds", "fixed", "reference"),
    [
        (
            (T + COLUMNS + record(1))
            .replace(b"chrT", b"T")
            .replace(b"length=12", b"length=80"),
            T + COLUMNS + record(1),
            2,
            {"VG001", "VG010"},
            True,
        ),
        (COLUMNS + record(1), T + U + COLUMNS + record(1), 1, {"VG002"}, True),
        (
            COLUMNS + record(1, "T"),
            T + U + COLUMNS + record(1),
            2,
            {"VG001", "VG002"},
            True,
        ),
        (
            T.replace(b"chrT", b"T") + COLUMNS + record(1, "T") + record(2, "U"),
            T + COLUMNS + record(1) + record(2, "chrU"),
            1,
            {"VG001"},
            True,
        ),
        (
            T + COLUMNS + record(2) + record(1, "T"),
            T + COLUMNS + record(1) + record(2),
            2,
            {"VG009", "VG004"},
            False,
        ),
        (T + COLUMNS + record(2) * 3, T + COLUMNS + record(2), 1, {"VG013"}, False),
        (
            T + COLUMNS + record(2) + record(2, alt="G") + record(2),
            T + COLUMNS + record(2) + record(2, alt="G"),
            1,
            {"VG013"},
            False,
        ),
        (
            T + COLUMNS + record(2, alt="<INS>") * 2,
            T + COLUMNS + record(2, alt="<INS>") * 2,
            0,
            set(),
            False,
        ),
        (
            T
            + COLUMNS
            + record(1, ref="a", alt="c,<DEL>")
            + record(2, alt="<del>")
            + record(3, ref="t", alt="tga"),
            T
            + COLUMNS
            + record(1, ref="A", alt="C,<DEL>")
            + record(2, alt="<del>")
            + record(3, ref="T", alt="TGA"),
            1,
            {"VG019"},
            False,
        ),
        (
            T + COLUMNS + record(3) + record(2, id="first") + record(2, id="second"),
            T + COLUMNS + record(2, id="first") + record(2, id="second") + record(3),
            1,
            {"VG004"},
            False,
        ),
        (
            T
            + U
            + COLUMNS
            + record(3, "chrU")
            + record(2)
            + record(1, "chrU")
            + record(1),
            T
            + U
            + COLUMNS
            + record(1, "chrU")
            + record(3, "chrU")
            + record(1)
            + record(2),
            1,
            {"VG012"},
            False,
        ),
        (
            T
            + U
            + COLUMNS
            + record(3, "chrU")
            + record(2)
            + record(1, "chrU")
            + record(1),
            T
            + U
            + COLUMNS
            + record(1)
            + record(2)
            + record(1, "chrU")
            + record(3, "chrU"),
            1,
            {"VG003", "VG012"},
            True,
        ),
        (
            Q + U + T + COLUMNS + record(1, "chrQ") + record(1, "chrU") + record(1),
            T + U + Q + COLUMNS + record(1) + record(1, "chrU") + record(1, "chrQ"),
            1,
            {"VG003"},
            True,
        ),
        (
            T + COLUMNS + record(1, ref="a") + b"\n" + record(2) + b"\n",
            T + COLUMNS + record(1) + b"\n" + record(2) + b"\n",
            1,
            {"VG019"},
            False,
        ),
        (
            T + COLUMNS + record(2) + b"\n" + record(1) + b"\n",
            T + COLUMNS + record(1) + record(2) + b"\n\n",
            1,
            {"VG004"},
            False,
        ),
        (
            (T + COLUMNS + record(1))[:-1] + b"\r",
            T + COLUMNS + record(1),
            2,
            {"VG008", "VG020"},
            False,
        ),
        (
            (T + COLUMNS + record(1)).replace(b"\n", b"\r\n"),
            T + COLUMNS + record(1),
            1,
            {"VG008"},
            False,
        ),
        (T + COLUMNS, T + COLUMNS, 0, set(), False),
    ],
)
def test_small_rewrites(tmp_path, data, expected, rounds, fixed, reference):
    report, output = repair(tmp_path, HEADER + data, reference=reference)
    assert output == HEADER + expected
    assert report["rounds"] == rounds
    assert fixed_ids(report) == fixed
    if rounds == 2:
        original = {
            d["id"] for d in report["before"]["defects"] if d["status"] == "found"
        }
        assert {d["id"] for d in report["fixed"] if d["new"]} == fixed - original


MISMATCH = "Records of the file differ from this reference, so the fixer took no contig lengths from it."


@pytest.mark.parametrize(
    ("data", "ref", "expected"),
    [
        (
            COLUMNS + record(1),
            False,
            {
                "VG002": "The fixer needs a reference for this. Run it again with --reference."
            },
        ),
        (
            T.replace(b"12", b"9") + COLUMNS + record(2, ref="C", alt="G"),
            True,
            {
                "VG010": MISMATCH,
                "VG006": "The fixer leaves this defect alone. It cannot know the right allele.",
            },
        ),
        (
            T.replace(b"12", b"9") + COLUMNS + record(2, "other"),
            True,
            {
                "VG010": "No record could be compared with this reference, so the fixer took no contig lengths from it."
            },
        ),
        (
            COLUMNS + record(2, ref="C", alt="G"),
            True,
            {
                "VG002": MISMATCH,
                "VG006": "The fixer leaves this defect alone. It cannot know the right allele.",
            },
        ),
        (
            T + COLUMNS + record(1, "T", alt="G]chrU:7]"),
            False,
            {
                "VG009": "The file has breakend alleles. They hold contig names, so the fixer changed no contig name."
            },
        ),
        (
            T.replace(b"chrT", b"T") + T + COLUMNS + record(1, "T") + record(1),
            True,
            {
                "VG001": "A contig name and its twin both occur in the file, so the fixer changed no contig name."
            },
        ),
        (
            T + COLUMNS + record(1, id="a") + record(1, id="b"),
            False,
            {
                "VG013": "The copies differ in another column. The fixer drops exact copies only."
            },
        ),
    ],
)
def test_held_fixes(tmp_path, data, ref, expected):
    report, out = repair(tmp_path, HEADER + data, reference=ref)
    assert {d["id"]: d["reason"] for d in report["not_fixed"]} == expected
    assert report["rounds"] == 0 and out == HEADER + data


@pytest.mark.parametrize(
    ("data", "n", "position"),
    [
        (T + COLUMNS + record(1, ref="a") + b"bad\n", 1, "after"),
        (T + COLUMNS + b"\n#bad\nmore\n" + record(1, ref="a"), 2, "after"),
        (b"stray line\n" + T + COLUMNS + record(1, ref="a"), 1, "before"),
        (b"a\nb\n" + T + COLUMNS + record(1, ref="a"), 2, "before"),
    ],
)
def test_refuse_to_rewrite_unreadable(tmp_path, capsys, data, n, position):
    p = tmp_path / "in.vcf"
    p.write_bytes(HEADER + data)
    assert (
        main(
            [
                "fix",
                str(p),
                "--out",
                str(tmp_path / "out"),
                "--json",
                str(tmp_path / "meta"),
            ]
        )
        == 2
    )
    capture = capsys.readouterr()
    subject = "line" if n == 1 else "lines"
    detail = (
        ("is not a record" if n == 1 else "are not records")
        if position == "after"
        else ("does not start with #" if n == 1 else "do not start with #")
    )
    assert (
        capture.err
        == f"vcf-gauntlet: The file has {n} {subject} {position} the #CHROM line that {detail}. The fixer does not rewrite such a file.\n"
    )
    assert not capture.out and list(tmp_path.iterdir()) == [p]


def test_unreadable_without_a_fix_is_copied(tmp_path):
    data = HEADER + b"stray line\n" + T + COLUMNS + record(1) + b"bad\n"
    report, out = repair(tmp_path, data)
    assert out == data and report["unreadable_lines"] == 1 and not report["rounds"]


def test_all_ordered_pairs(tmp_path):
    reference = build_reference("vcf-gauntlet")
    base = BASE.read_bytes()
    stats = Counter()
    for a, b in itertools.permutations(REPAIRABLE, 2):
        if (a, b) == ("VG020", "VG003"):
            stats["glued"] += 1
            continue
        first = INJECTORS[a](base, reference)
        try:
            variant = INJECTORS[b](first, reference)
        except (ValueError, KeyError, StopIteration) as error:
            stats[type(error).__name__] += 1
            continue
        if first == variant:
            stats["unchanged"] += 1
            continue
        path = tmp_path / "challenge.vcf"
        path.write_bytes(variant)
        out = tmp_path / f"{a}-{b}.vcf"
        result = fix_file(path, out, REF)
        assert out.read_bytes() == base, (a, b)
        stats[result["rounds"]] += 1
    assert stats == {
        1: 86,
        2: 9,
        "glued": 1,
        "unchanged": 1,
        "ValueError": 6,
        "KeyError": 3,
        "StopIteration": 4,
    }


@pytest.mark.parametrize("suffix", [".gz", ".bgz"])
def test_bgzf_members(tmp_path, suffix):
    # Deterministic, high-entropy record IDs also exercise the member size limit.
    import hashlib

    data = (
        HEADER
        + T
        + COLUMNS
        + b"".join(
            record(i, id=hashlib.sha256(str(i).encode()).hexdigest())
            for i in range(1, 5200)
        )
    )
    assert len(data) > 300000
    _, packed = repair(tmp_path, data, suffix=suffix)
    eof = bytes.fromhex("1f8b08040000000000ff0600424302001b0003000000000000000000")
    assert packed.endswith(eof) and gzip.decompress(packed) == data
    at = 0
    blocks = 0
    while at < len(packed) - len(eof):
        assert packed[at : at + 16] == bytes.fromhex("1f8b08040000000000ff060042430200")
        size = 1 + struct.unpack_from("<H", packed, at + 16)[0]
        assert size <= 65536
        plain = zlib.decompress(packed[at + 18 : at + size - 8], -15)
        assert len(plain) <= 65280 and struct.unpack_from(
            "<II", packed, at + size - 8
        ) == (zlib.crc32(plain), len(plain))
        at += size
        blocks += 1
    assert at + len(eof) == len(packed) and blocks >= 5


def test_input_gzip_magic_and_no_network(tmp_path, monkeypatch):
    def offline(*args, **kwargs):
        pytest.fail("fix opened a socket")

    monkeypatch.setattr(socket, "socket", offline)
    data = HEADER + T + COLUMNS + record(1, ref="a")
    _, out = repair(tmp_path, gzip.compress(data))
    assert out == HEADER + T + COLUMNS + record(1)


def test_paths_and_transaction_cleanup(tmp_path, capsys):
    p = tmp_path / "input"
    p.write_bytes(HEADER + T + COLUMNS + record(1))
    ref = make_reference(tmp_path)
    out = tmp_path / "out"
    report = tmp_path / "report.json"
    for dest, msg in [
        (p, "The output file exists already. The fixer does not overwrite a file."),
        (tmp_path / "absent/out", "The folder of the output file does not exist."),
    ]:
        assert main(["fix", str(p), "--out", str(dest)]) == 2
        capture = capsys.readouterr()
        assert capture.err == "vcf-gauntlet: " + msg + "\n" and not capture.out
    for alias in (p, out, ref, Path(str(ref) + ".fai")):
        assert (
            main(
                [
                    "fix",
                    str(p),
                    "--out",
                    str(out),
                    "--reference",
                    str(ref),
                    "--json",
                    str(alias),
                ]
            )
            == 2
        )
        assert not capsys.readouterr().out and not out.exists()
    assert main(["fix", str(p), "--out", str(out), "--json", str(report)]) == 0
    capsys.readouterr()
    assert out.read_bytes() == p.read_bytes()
    assert set(f.name for f in tmp_path.iterdir()) == {
        "input",
        "genome.fa",
        "genome.fa.fai",
        "out",
        "report.json",
    }
    assert main(["fix", str(p), "--out", str(out)]) == 2
    assert (
        "exists already" in capsys.readouterr().err
        and out.read_bytes() == p.read_bytes()
    )


def test_failed_json_publication_removes_output(tmp_path, capsys):
    assert (
        main(
            [
                "fix",
                str(BASE),
                "--out",
                str(tmp_path / "out"),
                "--json",
                str(tmp_path / "missing/report"),
            ]
        )
        == 2
    )
    assert not capsys.readouterr().out and not list(tmp_path.iterdir())


def test_reject_corrupt_compressed_publication(tmp_path, monkeypatch, capsys):
    from vcf_gauntlet import fixer

    monkeypatch.setattr(fixer, "write_bgzf", lambda src, dst: dst.write(b"wrong bytes"))
    assert (
        main(
            [
                "fix",
                str(BASE),
                "--out",
                str(tmp_path / "x.gz"),
                "--json",
                str(tmp_path / "r"),
            ]
        )
        == 2
    )
    capture = capsys.readouterr()
    assert (
        not capture.out
        and capture.err
        == "vcf-gauntlet: The fixer could not verify its output. It wrote nothing.\n"
    )
    assert not list(tmp_path.iterdir())


def test_ascii_console(tmp_path):
    import os

    path = tmp_path / "input"
    path.write_bytes(HEADER + COLUMNS + record(2, "μ") + record(1, "μ"))
    run = subprocess.run(
        [sys.executable, "-m", "vcf_gauntlet.cli", "check", str(path)],
        capture_output=True,
        env={**os.environ, "PYTHONIOENCODING": "ascii"},
    )
    assert run.returncode == 1 and run.stderr == b"" and rb"\u03bc" in run.stdout


def test_external_sort_memory(tmp_path):
    n = 200_000
    p = tmp_path / "in"
    out = tmp_path / "out"
    with p.open("wb") as stream:
        stream.write(HEADER + T + COLUMNS)
        for pos in range(n, 0, -1):
            stream.write(record(pos))
    tracemalloc.start()
    try:
        report = fix_file(p, out)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak < 16_000_000 and report["records_out"] == n and report["rounds"] == 1
    with out.open("rb") as data:
        assert [next(data) for _ in range(3)] == [HEADER, T, COLUMNS]
        for pos in range(1, n + 1):
            assert next(data) == record(pos)
        assert data.read() == b""


@pytest.mark.parametrize("existing", [False, True])
def test_json_on_separate_volume(tmp_path, monkeypatch, existing):
    import errno

    reports = tmp_path / "reports"
    reports.mkdir()
    dest = reports / "report.json"
    if existing:
        dest.write_bytes(b"old report\n")

    def cross_device(source, target):
        assert target == dest
        raise OSError(errno.EXDEV, "different devices")

    monkeypatch.setattr(Path, "replace", cross_device)
    output = tmp_path / "fixed.vcf"
    result = fix_file(BASE, output, REF, dest)
    import json

    assert json.loads(dest.read_bytes()) == result
    assert output.read_bytes() == BASE.read_bytes()


def test_other_process_creates_output_first(tmp_path, monkeypatch, capsys):
    from vcf_gauntlet import fixer

    marker = b"other process's output"

    def claim_first(source, destination):
        destination.write_bytes(marker)
        raise FileExistsError

    monkeypatch.setattr(fixer.os, "link", claim_first)
    target = tmp_path / "fixed.vcf"
    assert main(["fix", str(BASE), "--out", str(target)]) == 2
    assert not capsys.readouterr().out
    assert list(tmp_path.iterdir()) == [target] and target.read_bytes() == marker


@pytest.mark.parametrize(
    "content", [b"BCF\x02\x02", b"##fileformat=VCFv4.2\n", b"\x1f\x8b\x00"]
)
def test_uncheckable_input_matches_checker(tmp_path, capsys, content):
    path = tmp_path / "input"
    path.write_bytes(content)
    assert main(["check", str(path)]) == 2
    prior = capsys.readouterr()
    assert main(["fix", str(path), "--out", str(tmp_path / "fixed")]) == 2
    assert capsys.readouterr() == prior
    assert list(tmp_path.iterdir()) == [path]


def test_gzip_input_is_decompressed_only_once(tmp_path, capsys):
    p = tmp_path / "twice.gz"
    p.write_bytes(gzip.compress(gzip.compress(BASE.read_bytes())))
    assert main(["check", str(p)]) == 2
    error = capsys.readouterr()
    assert main(["fix", str(p), "--out", str(tmp_path / "fixed")]) == 2
    assert capsys.readouterr() == error and list(tmp_path.iterdir()) == [p]
