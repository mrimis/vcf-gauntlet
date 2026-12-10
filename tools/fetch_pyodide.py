"""Download and verify the pinned runtime used by the static site."""

import argparse
import hashlib
import io
import sys
import tarfile
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit
from urllib.request import urlopen

PIN = Path(__file__).resolve().parents[1] / "src/vcf_gauntlet/web/pyodide.toml"


def verify(name: str, data: bytes, expected: str) -> None:
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"The SHA-256 of {name} differs from the runtime pin.")


def fetch(out: Path, pin_path: Path) -> None:
    with pin_path.open("rb") as source:
        pin = tomllib.load(source)
    with urlopen(pin["url"], timeout=60) as response:
        archive = response.read()
    archive_name = Path(urlsplit(pin["url"]).path).name
    verify(archive_name, archive, pin["sha256"])
    payloads = {}
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as bundle:
        for name, expected in pin["files"].items():
            if Path(name).name != name or name in ("", ".", "..") or "\\" in name:
                raise ValueError(f"Invalid runtime filename: {name}")
            try:
                member = bundle.getmember(f"package/{name}")
            except KeyError:
                raise ValueError(f"The runtime archive is missing {name}.") from None
            if not member.isfile():
                raise ValueError(f"The runtime archive has no regular file {name}.")
            stream = bundle.extractfile(member)
            assert stream is not None
            with stream:
                data = stream.read()
            verify(name, data, expected)
            payloads[name] = data

    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as stage:
        for name, data in payloads.items():
            (Path(stage) / name).write_bytes(data)
        for name in payloads:
            (Path(stage) / name).replace(out / name)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        fetch(args.out, PIN)
    except (ValueError, OSError, tarfile.TarError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
