"""Subprocess used by the harness tests on Linux, macOS and Windows."""

import os
import signal
import sys
import time
from pathlib import Path


def main() -> int:
    mode, *args = sys.argv[1:]
    if mode == "version":
        print("\nFake VCF tool 2.1", file=sys.stderr, flush=True)
        print("additional version details", flush=True)
    elif mode == "copy":
        sys.stdout.buffer.write(Path(args[0]).read_bytes())
    elif mode == "sort":
        lines = Path(args[0]).read_bytes().splitlines(keepends=True)
        headers = [line for line in lines if line.startswith(b"#")]
        rows = [line for line in lines if not line.startswith(b"#")]
        contigs = [
            line.split(b"ID=")[1].split(b",")[0]
            for line in headers
            if line.startswith(b"##contig=")
        ]
        rows.sort(
            key=lambda line: (
                contigs.index(line.split(b"\t")[0]),
                int(line.split(b"\t")[1]),
            )
        )
        sys.stdout.buffer.write(b"".join(headers + rows))
    elif mode == "omit-last":
        rows = Path(args[0]).read_bytes().splitlines(keepends=True)
        sys.stdout.buffer.write(b"".join(rows[:-1]))
    elif mode == "report":
        work = Path.cwd()
        input_file, reference, copied = map(Path, args)
        assert input_file == work / "input.vcf" and reference == work / "reference.fa"
        assert (work / "reference.fa.fai").is_file()
        assert copied.read_bytes() == input_file.read_bytes()
        assert not (work / "used").exists()
        (work / "used").touch()
        print("early diagnostic", file=sys.stderr)
        print("line two", file=sys.stderr)
        print(f"path {work}", file=sys.stderr)
        print("line four", file=sys.stderr)
        print("DROP ignored stderr", file=sys.stderr)
        reports = work / "reports"
        reports.mkdir(exist_ok=True)
        (reports / "a.txt").write_text(
            f"first\nDROP ignored report\n{work}\n", encoding="utf-8"
        )
        (reports / "b.txt").write_text("third\nNOTICE late finding\n", encoding="utf-8")
    elif mode == "drop-warning":
        print("DROP warning", file=sys.stderr)
        Path("one.report").write_text("DROP [W::ignored]\nretained\n", encoding="utf-8")
    elif mode == "warn":
        print("[W::test] kept diagnostic\nsecond\nthird\nfourth", file=sys.stderr)
    elif mode == "fail":
        print("failed", file=sys.stderr)
        return 7
    elif mode == "mark":
        Path(args[0]).touch()
    elif mode == "wait":
        time.sleep(15)
    elif mode == "signal":
        os.kill(os.getpid(), signal.SIGTERM)
    elif mode in ("volatile", "volatile-vcf"):
        counter = Path(args[0])
        current = (
            int(counter.read_text(encoding="utf-8")) + 1 if counter.exists() else 1
        )
        counter.write_text(str(current), encoding="utf-8")
        if mode == "volatile":
            print(f"run number {current}", file=sys.stderr)
        else:
            data = Path(args[1]).read_bytes()
            sys.stdout.buffer.write(
                data.replace(b"\tDP=", f"\tDP={current}".encode("ascii"), 1)
            )
    else:
        raise ValueError(mode)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
