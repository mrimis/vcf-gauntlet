"""Subprocess used by the harness tests on Linux, macOS and Windows."""

import hashlib
import json
import os
import signal
import sys
import time
from pathlib import Path


def chr2_in_order(data: bytes) -> bool:
    positions = [
        int(row.split(b"\t")[1])
        for row in data.split(b"\n")
        if row.startswith(b"chr2\t")
    ]
    return positions == sorted(positions)


def main() -> int:
    mode, *args = sys.argv[1:]
    if mode in ("rerun-version", "rerun-step"):
        label = args.pop(0)
        if mode == "rerun-version":
            key = f"version:{label}"
        else:
            data = Path(args[0]).read_bytes()
            case = "base" if chr2_in_order(data) else "VG004"
            if b"##INFO=<ID=DP," not in data:
                case = "VG011"
            key = f"{label}:{case}"
        settings = json.loads(Path(os.environ["FAKE_VCF_SETTINGS"]).read_bytes())
        config = settings.get(key, {})
        with Path(os.environ["FAKE_VCF_CALLS"]).open("a", encoding="utf-8") as calls:
            print(key, file=calls)
        if mode == "rerun-version":
            print(config.get("version", f"{label} version 1"))
            return config.get("exit", 0)
        if "stderr" in config:
            print(config["stderr"], file=sys.stderr)
        if "report" in config:
            Path("kept.report").write_text(config["report"], encoding="utf-8")
        if "exit" in config:
            return config["exit"]
        mode = config.get("mode", "copy")
    if mode == "version":
        print("\nFake VCF tool 2.1", file=sys.stderr, flush=True)
        print("additional version details", flush=True)
    elif mode == "version-with-wrapper":
        print("launcher version 1", file=sys.stderr, flush=True)
        print("test suite release 2", file=sys.stderr, flush=True)
        print("test suite release 3", flush=True)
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
    elif mode == "omit-first":
        rows = Path(args[0]).read_bytes().splitlines(keepends=True)
        first = next(i for i, row in enumerate(rows) if not row.startswith(b"#"))
        del rows[first]
        sys.stdout.buffer.write(b"".join(rows))
    elif mode == "omit-last":
        rows = Path(args[0]).read_bytes().splitlines(keepends=True)
        sys.stdout.buffer.write(b"".join(rows[:-1]))
    elif mode in ("write-file", "clean-file-only", "write-file-then-fail"):
        data = Path(args[0]).read_bytes()
        if mode != "clean-file-only" or chr2_in_order(data):
            Path(args[1]).write_bytes(data)
        print("Ordinary stdout chatter")
        if mode == "write-file-then-fail":
            return 7
    elif mode in ("annotate", "sort-and-annotate", "sort-and-tag-origin"):
        data = Path(args[0]).read_bytes()
        lines = data.splitlines(keepends=True)
        headers = [
            line
            for line in lines
            if line.startswith(b"#") and not line.startswith(b"##contig=")
        ]
        rows = [line for line in lines if not line.startswith(b"#")]
        in_order = chr2_in_order(data)
        if mode != "annotate" and not in_order:
            # The test defect exchanges only the first two chr2 sites.
            i = next(i for i, row in enumerate(rows) if row.startswith(b"chr2\t"))
            rows[i], rows[i + 1] = rows[i + 1], rows[i]
        tag = b"processed"
        if mode == "sort-and-tag-origin" and not in_order:
            tag = b"reordered"
        for i, row in enumerate(rows):
            fields = row.rstrip(b"\n").split(b"\t")
            fields[2] = tag
            fields[8] = b"DP:GT"
            fields[9:] = [
                b"9:" + b"/".join(reversed(gt.split(b"/"))) for gt in fields[9:]
            ]
            rows[i] = b"\t".join(fields) + b"\n"
        sys.stdout.buffer.write(b"".join(headers + rows))
    elif mode == "filtered-diagnostics":
        for line in [
            "12:34:56.001 INFO not kept",
            "12:34:56.002 WARN remove-before-rewrite",
            "12:34:56.003 WARN TOKEN",
            "12:34:56.004 USER ERROR details",
        ]:
            print(line, file=sys.stderr)
        Path("fake.report").write_text(
            "12:34:56.005 INFO report TOKEN\nremove-before-rewrite\n", encoding="utf-8"
        )
    elif mode == "probe-support":
        for name, digest in zip(args[::2], args[1::2], strict=True):
            assert hashlib.sha256(Path(name).read_bytes()).hexdigest() == digest
    elif mode == "fail-on-unsorted":
        if not chr2_in_order(Path(args[0]).read_bytes()):
            return 7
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
