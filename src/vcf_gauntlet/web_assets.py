"""Build local browser assets from the package and the verified corpus bytes."""

import hashlib
import io
import tomllib
from dataclasses import dataclass
from importlib.metadata import distribution
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile, ZipInfo

from .defects import INJECTORS

_PACKAGE = Path(__file__).resolve().parent
_WEB = _PACKAGE / "web"
_PIN = _WEB / "pyodide.toml"


@dataclass(frozen=True)
class RuntimePin:
    version: str
    url: str
    sha256: str
    files: dict[str, str]


def runtime_pin() -> RuntimePin:
    with _PIN.open("rb") as stream:
        return RuntimePin(**tomllib.load(stream))


def _package_files() -> dict[str, Path]:
    if (_PACKAGE / "_catalogue").is_dir():
        # Installation also creates .pyc files that were not in the wheel.
        records = distribution("vcf-gauntlet").files
        if records is None:
            raise ValueError("The installed package has no file list.")
        return {
            record.as_posix(): _PACKAGE.parent / record.as_posix()
            for record in records
            if record.parts[:1] == ("vcf_gauntlet",)
            and "__pycache__" not in record.parts
            and record.suffix != ".pyc"
        }

    # Wheel sources in a checkout: importable modules, the package's static
    # assets, and the same force-includes that Hatch reads at wheel build time.
    root = _PACKAGE.parents[1]
    modules = [_PACKAGE, *[p.parent for p in _PACKAGE.glob("*/__init__.py")]]
    sources = [p for module in modules for p in module.glob("*.py")]
    sources.extend((_PACKAGE / "site.css", _WEB / "pyodide.toml", *_WEB.glob("*.js")))
    files = {p.relative_to(_PACKAGE.parent).as_posix(): p for p in sources}
    with (root / "pyproject.toml").open("rb") as stream:
        includes = tomllib.load(stream)["tool"]["hatch"]["build"]["targets"]["wheel"][
            "force-include"
        ]
    for source, destination in includes.items():
        path = root / source
        if path.is_dir():
            for child in path.glob("*.toml"):
                files[f"{destination}/{child.name}"] = child
        else:
            files[destination] = path
    return files


def package_zip() -> bytes:
    # Stored members have identical bytes across zlib versions and operating systems.
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_STORED) as archive:
        for name, source in sorted(_package_files().items()):
            member = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            member.create_system = 3
            member.external_attr = 0o644 << 16
            archive.writestr(member, source.read_bytes())
    return buffer.getvalue()


def _demo(base: bytes, fasta: bytes) -> bytes:
    reference = {}
    for block in fasta.decode("ascii").split(">")[1:]:
        name, *sequence = block.splitlines()
        reference[name] = "".join(sequence)
    for defect in ("VG015", "VG013", "VG019", "VG004", "VG008"):
        base = INJECTORS[defect](base, reference)
    return base


def web_assets(
    base: bytes, fasta: bytes, runtime: Path | None = None
) -> dict[str, bytes]:
    files = {
        "app/vcf_gauntlet.zip": package_zip(),
        "app/demo.vcf": _demo(base, fasta),
        "app/check.js": (_WEB / "check.js").read_bytes(),
        "app/worker.js": (_WEB / "worker.js").read_bytes(),
    }
    if runtime is not None:
        pin = runtime_pin()
        for name, expected in pin.files.items():
            try:
                data = (runtime / name).read_bytes()
            except OSError as error:
                raise ValueError(f"Cannot read runtime file {name}.") from error
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError(f"The SHA-256 of {name} differs from the runtime pin.")
            files[f"app/pyodide/{name}"] = data
        files["app/pyodide/NOTICE.txt"] = (
            f"Pyodide {pin.version}. Licence: Mozilla Public License 2.0. "
            "Source: https://github.com/pyodide/pyodide. "
            f"These files are unchanged copies from {pin.url}.\n"
        ).encode("utf-8")
    return files
