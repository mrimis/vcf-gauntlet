from hashlib import md5
from pathlib import Path

import pytest

from vcf_gauntlet.prng import keyed, pick, randint
from vcf_gauntlet.reference import (
    REPEATS,
    build_reference,
    validate_reference,
    write_reference,
)


@pytest.mark.parametrize(
    ("seed", "label", "counter", "digest"),
    [
        ("", "", 0, "0a88111852095cae045340ea1f0b279944b2a756a213d9b50107d7489771e159"),
        (
            "seed",
            "chr1",
            258,
            "25359de869906aa214f9cbe200abb56e513e0cf82bdd0639a5ac1be9b427ec1a",
        ),
        (
            "é",
            "α/1",
            17,
            "8449f4c9a88706ac476c194c3686f7942a7c913c107bc1c8a495e7d999ee9475",
        ),
    ],
)
def test_keyed_vectors(seed: str, label: str, counter: int, digest: str) -> None:
    assert f"{keyed(seed, label, counter):064x}" == digest


def test_draw_addresses_are_independent() -> None:
    assert keyed("ab", "c", 0) != keyed("a", "bc", 0)
    assert keyed("seed", "chr1", 1) != keyed("seed", "chr2", 1)
    assert keyed("seed", "chr1", 1) != keyed("seed", "chr1", 2)
    forward = [randint("seed", "pos", i, -17, 17) for i in range(8)]
    assert forward == [7, -5, -12, -5, -9, 10, 9, -13]
    assert [randint("seed", "pos", i, -17, 17) for i in reversed(range(8))] == forward[
        ::-1
    ]
    assert "".join(pick("seed", "DNA", i, "ACGT") for i in range(8)) == "CATACATT"


def test_range_edges() -> None:
    assert randint("s", "x", 0, 4, 4) == 4
    assert {randint("s", "x", i, 0, 1) for i in range(32)} == {0, 1}
    assert 0 <= randint("s", "x", 0, 0, 2**300) <= 2**300
    with pytest.raises(ValueError, match="empty"):
        pick("s", "x", 0, [])
    with pytest.raises(ValueError, match="low"):
        randint("s", "x", 0, 20, 1)
    with pytest.raises(ValueError, match="counter"):
        keyed("s", "x", -1)
    with pytest.raises(ValueError, match="counter"):
        randint("s", "x", -1, 0, 1)


@pytest.mark.parametrize("seed", ["", "other seed"])
def test_reference_lengths_and_repeats(seed: str) -> None:
    reference = build_reference(seed)
    assert list(reference) == ["chr1", "chr2", "chr3", "chrX", "chrM"]
    assert list(map(len, reference.values())) == [6000, 5000, 4000, 3000, 1000]
    assert all(set(sequence) <= set("ACGT") for sequence in reference.values())
    assert [(r.contig, r.start, r.end, r.motif, r.units) for r in REPEATS] == [
        ("chr1", 1001, 1012, "A", 12),
        ("chr1", 2501, 2516, "CA", 8),
        ("chr1", 4001, 4015, "GTC", 5),
    ]
    for repeat in REPEATS:
        sequence = reference[repeat.contig]
        assert sequence[repeat.start - 1 : repeat.end] == repeat.motif * repeat.units
        assert sequence[repeat.start - 2] != repeat.motif[-1]
        assert sequence[repeat.end] != repeat.motif[0]


def test_reference_validation_catches_broken_flank() -> None:
    reference = build_reference("s")
    position = REPEATS[0].start - 2
    sequence = reference["chr1"]
    reference["chr1"] = sequence[:position] + "A" + sequence[position + 1 :]
    with pytest.raises(ValueError, match="flanking base"):
        validate_reference(reference)


def test_every_fai_offset(tmp_path: Path) -> None:
    reference = build_reference("s")
    write_reference(tmp_path, reference)
    fasta = (tmp_path / "reference.fa").read_bytes()
    index = (tmp_path / "reference.fa.fai").read_bytes()
    assert len(fasta) < 20_000
    assert b"\r" not in fasta + index
    headers = [
        line[1:].decode("ascii") for line in fasta.splitlines() if line.startswith(b">")
    ]
    assert headers == list(reference)
    indexed = []
    for row in index.decode("ascii").splitlines():
        name, *numbers = row.split("\t")
        length, offset, bases_per_line, bytes_per_line = map(int, numbers)
        indexed.append(name)
        assert (bases_per_line, bytes_per_line) == (60, 61)
        assert length == len(reference[name])
        for pos, expected in enumerate(reference[name]):
            line, column = divmod(pos, bases_per_line)
            assert fasta[offset + line * bytes_per_line + column] == ord(expected)
    assert indexed == list(reference)


def test_dictionary_matches_written_fasta(tmp_path: Path) -> None:
    write_reference(tmp_path, build_reference("dictionary seed"))
    fasta = (tmp_path / "reference.fa").read_bytes()
    expected = [b"@HD\tVN:1.6"]
    for contig in fasta.split(b">")[1:]:
        name, *lines = contig.splitlines()
        sequence = b"".join(lines).upper()
        expected.append(
            b"\t".join(
                (
                    b"@SQ",
                    b"SN:" + name,
                    f"LN:{len(sequence)}".encode(),
                    b"M5:" + md5(sequence, usedforsecurity=False).hexdigest().encode(),
                )
            )
        )
    assert (tmp_path / "reference.dict").read_bytes() == b"\n".join(expected) + b"\n"
