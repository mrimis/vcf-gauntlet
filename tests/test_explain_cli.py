import codecs
import io
import json
import signal

import pytest

from vcf_gauntlet import cli

KNOWN = "tbx_index_build failed: my.vcf.gz"
UNKNOWN = "Segmentation fault (core dumped)"


def run(capsys, *args):
    status = cli.main(["explain", *map(str, args)])
    out, err = capsys.readouterr()
    return status, out, err


@pytest.mark.parametrize(
    ("words", "error"),
    [
        ([], "Give a message as words, or a file of lines with --file."),
        (["one", "--file", "-"], "Give the message as words or with --file, not both."),
        ([" 12345 "], "The input holds no line with a word."),
    ],
)
def test_input_errors_write_no_report(words, error, capsys, tmp_path):
    target = tmp_path / "report.json"
    assert run(capsys, *words, "--json", target) == (2, "", f"vcf-gauntlet: {error}\n")
    assert not target.exists()


def test_words_join_and_keep_line_breaks(capsys, tmp_path):
    assert run(capsys, *KNOWN.split()) == run(capsys, KNOWN)
    assert run(capsys, KNOWN)[0] == 0
    assert run(capsys, UNKNOWN)[0] == 1
    target = tmp_path / "report.json"
    assert run(capsys, f"{KNOWN}\n{UNKNOWN}", "--json", target)[0] == 0
    report = json.loads(target.read_bytes())
    assert [row["message"] for row in report["messages"]] == [KNOWN, UNKNOWN]


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16-le", "utf-16-be"])
def test_file_and_stdin_match_words(encoding, tmp_path, capsys, monkeypatch):
    source = tmp_path / "error.log"
    bom = {"utf-16-le": codecs.BOM_UTF16_LE, "utf-16-be": codecs.BOM_UTF16_BE}.get(
        encoding, b""
    )
    data = bom + (KNOWN + "\n").encode(encoding)
    source.write_bytes(data)
    expected = run(capsys, KNOWN)
    assert run(capsys, "--file", source) == expected
    monkeypatch.setattr(cli.sys, "stdin", io.TextIOWrapper(io.BytesIO(data)))
    assert run(capsys, "--file", "-") == expected


def test_relative_path_to_file_named_dash(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "-").write_bytes(KNOWN.encode())
    assert run(capsys, "--file", "./-") == run(capsys, KNOWN)


def test_invalid_utf8_is_replaced(tmp_path, capsys):
    source = tmp_path / "error.log"
    source.write_bytes(b"tbx_index_build failed: my.vcf.gz\xff")
    assert run(capsys, "--file", source) == run(capsys, KNOWN + "\ufffd")


@pytest.mark.parametrize("directory", [False, True])
def test_unreadable_file(tmp_path, capsys, directory):
    source = tmp_path / "log"
    if directory:
        source.mkdir()
    assert run(capsys, "--file", source) == (
        2,
        "",
        "vcf-gauntlet: The file could not be read.\n",
    )


def test_json_refuses_input_file(tmp_path, capsys):
    source = tmp_path / "error.log"
    data = KNOWN.encode()
    source.write_bytes(data)
    assert run(capsys, "--file", source, "--json", source) == (
        2,
        "",
        "vcf-gauntlet: Choose a JSON output file separate from the input files.\n",
    )
    assert source.read_bytes() == data


def test_last_ten_thousand_lines(tmp_path, capsys):
    source = tmp_path / "error.log"
    source.write_text((KNOWN + "\n") * 3 + (UNKNOWN + "\n") * 10_000, encoding="utf-8")
    target = tmp_path / "report.json"
    status, out, err = run(capsys, "--file", source, "--json", target)
    assert status == 1 and not err
    assert "Only the last 10000 lines were read. 3 earlier lines were left out." in out
    report = json.loads(target.read_bytes())
    assert (report["lines"], report["lines_left_out"], report["kinds"]) == (10000, 3, 1)
    assert report["messages"][0]["message"] == UNKNOWN


@pytest.mark.parametrize("stdin", [True, False])
def test_byte_limit_inclusive(tmp_path, capsys, monkeypatch, stdin):
    data = KNOWN.encode()
    monkeypatch.setattr(cli, "MAX_MESSAGE_BYTES", len(data))
    for extra in [b"", b"x"]:
        source = tmp_path / "log"
        source.write_bytes(data + extra)
        monkeypatch.setattr(
            cli.sys, "stdin", io.TextIOWrapper(io.BytesIO(data + extra))
        )
        result = run(capsys, "--file", "-" if stdin else source)
        if extra:
            assert result == (
                2,
                "",
                "vcf-gauntlet: The input is larger than 64 MiB. Give only its last lines.\n",
            )
        else:
            assert result == run(capsys, KNOWN)


def test_long_message_is_cut_in_json_and_text(capsys, tmp_path):
    target = tmp_path / "report.json"
    line = "a" * 3000
    status, text, _ = run(capsys, line + "\n" + KNOWN, "--json", target)
    assert status == 0
    assert json.loads(target.read_bytes())["messages"][0]["message"] == "a" * 2000
    assert "  " + "a" * 2000 in text.splitlines()


def test_stop_while_waiting_for_stdin(capsys, monkeypatch):
    class Interrupted(io.BytesIO):
        def read(self, limit):
            handler = signal.getsignal(signal.SIGTERM)
            assert callable(handler)
            handler(signal.SIGTERM, None)
            pytest.fail("the stop handler returned")

    monkeypatch.setattr(cli.sys, "stdin", io.TextIOWrapper(Interrupted()))
    assert run(capsys, "--file", "-") == (
        128 + signal.SIGTERM,
        "",
        "vcf-gauntlet: Stopped before the end.\n",
    )
