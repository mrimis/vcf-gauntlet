"""Validate the published inputs and replace a generated site as one directory."""

import json
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from .catalogue import FIXABLE_IDS, Defect
from .manifest import BASE_PATHS, MANIFEST_PATH
from .results import Results
from .web_assets import runtime_pin

GENERATOR = '<meta name="generator" content="vcf-gauntlet">'
_ROOT_FILES = {"base.html", "index.html", "operations.html", "about.html", "style.css"}
_RESULT_FILES = ("observations.jsonl", "environment.json")


def corpus_downloads(
    root: Path, entries: tuple[Defect, ...], results: Results
) -> dict[str, bytes]:
    """Only manifest-listed payloads enter the public download directory."""
    manifest = root / MANIFEST_PATH
    if manifest.is_symlink() or not manifest.is_file():
        raise ValueError(f"Missing regular corpus manifest: {manifest}")
    data = manifest.read_bytes()
    descriptor = json.loads(data)
    if not isinstance(descriptor, dict) or not isinstance(
        descriptor.get("files"), list
    ):
        raise ValueError("Corpus manifest must contain a files list")
    names: dict[str, str | None] = dict.fromkeys(BASE_PATHS)
    names.update((f"defects/{e.id}-{e.slug}.vcf", e.id) for e in entries)
    case_ids = {name: defect for name, defect in names.items() if name.endswith(".vcf")}
    if case_ids != results.files:
        raise ValueError(
            "Observed VCF filenames or defect IDs differ from the catalogue"
        )
    payloads = {"corpus/" + MANIFEST_PATH: data}
    hashes = {}
    for item in descriptor["files"]:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            raise ValueError("Invalid file entry in corpus manifest")
        name = item["path"]
        if name not in names or name in hashes or item.get("defect_id") != names[name]:
            raise ValueError(f"Unexpected or duplicate corpus manifest entry: {name}")
        path = root / name
        if path.resolve() != root.resolve() / name or not path.is_file():
            raise ValueError(f"Missing regular corpus file: {path}")
        raw = path.read_bytes()
        hashes[name] = sha256(raw).hexdigest()
        if hashes[name] != item.get("sha256") or len(raw) != item.get("size"):
            raise ValueError(f"Corpus checksum or size disagrees with manifest: {name}")
        payloads["corpus/" + name] = raw
    if missing := names.keys() - hashes.keys():
        raise ValueError(f"Missing corpus manifest entries: {sorted(missing)}")
    for (file, operation), observation in results.rows.items():
        if hashes[file] != observation.get("input_sha256"):
            raise ValueError(
                f"{operation}: observed input SHA-256 disagrees with corpus file {file}"
            )
    return payloads


def data_downloads(
    directory: Path, entries: tuple[Defect, ...], matrix: Results
) -> dict[str, bytes]:
    """Publish the catalogue alongside byte copies of the harness outputs."""
    paths = {
        defect_id: name
        for name, defect_id in matrix.files.items()
        if defect_id is not None
    }
    records = [
        {**asdict(entry), "fixable": entry.id in FIXABLE_IDS, "path": paths[entry.id]}
        for entry in sorted(entries, key=lambda item: int(item.id[2:]))
    ]
    encoded = json.dumps(records, indent=2, ensure_ascii=False) + "\n"
    payloads = {"data/catalogue.json": encoded.encode("utf-8")}
    for name in (*_RESULT_FILES, "repairs.jsonl"):
        source = directory / name
        if source.is_symlink() or not source.is_file():
            raise ValueError(f"Missing regular results file: {source}")
        payloads[f"data/{name}"] = source.read_bytes()
    return payloads


def _check_destination(out: Path) -> None:
    if out.is_symlink() or (out.exists() and not out.is_dir()):
        raise ValueError(f"Expected a site output directory: {out}")
    if not out.exists() or not any(out.iterdir()):
        return
    # Identify the previous generation from its own manifest. A subsequent
    # build may legitimately have fewer items. Never clear an unrelated tree.
    nodes = list(out.rglob("*"))
    if any(node.is_symlink() for node in nodes):
        raise ValueError(f"Site output contains a symbolic link: {out}")
    index = out / "index.html"
    manifest = out / "corpus" / MANIFEST_PATH
    index_bytes = index.read_bytes() if index.is_file() else b""
    if GENERATOR.encode() not in index_bytes[:512] or not manifest.is_file():
        raise ValueError(
            f"Use an empty directory or a previously generated site: {out}"
        )
    owned = _ROOT_FILES | {"corpus/" + MANIFEST_PATH}
    directories = {"corpus", "corpus/defects", "defects"}
    # An older site did not own use.html or data/. Preserve unrelated entries
    # with those names if someone added them before upgrading the generator.
    if b'<a href="use.html">Use</a>' in index_bytes:
        directories.add("data")
        owned.update(
            {
                "use.html",
                "data/catalogue.json",
                *(f"data/{name}" for name in _RESULT_FILES),
            }
        )
    if b'<a href="messages.html">Find by message</a>' in index_bytes:
        owned.add("messages.html")
    if b'<a href="repairs.html">Repairs with other tools</a>' in index_bytes:
        owned.update(("repairs.html", "data/repairs.jsonl"))
    if b'<a href="check.html">Check</a>' in index_bytes:
        directories.update(("app", "app/pyodide"))
        owned.update(
            (
                "check.html",
                "app/demo.vcf",
                "app/check.js",
                "app/worker.js",
                "app/vcf_gauntlet.zip",
                "app/pyodide/NOTICE.txt",
            )
        )
        owned.update(f"app/pyodide/{name}" for name in runtime_pin().files)
    previous = json.loads(manifest.read_bytes())
    if not isinstance(previous, dict) or not isinstance(previous.get("files"), list):
        raise ValueError(f"Invalid previous site manifest: {manifest}")
    for item in previous["files"]:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            raise ValueError(f"Invalid previous site manifest: {manifest}")
        owned.add("corpus/" + item["path"])
        if isinstance(item.get("defect_id"), str):
            owned.add(f"defects/{item['defect_id']}.html")
    for node in nodes:
        relative = node.relative_to(out).as_posix()
        if relative not in owned and not (node.is_dir() and relative in directories):
            raise ValueError(f"Site output contains an unrelated entry: {relative}")


def publish(out: Path, payloads: dict[str, bytes]) -> None:
    """Render in staging before swapping directories; never write through existing files."""
    _check_destination(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent, prefix=".vcf-gauntlet-site-") as temp:
        staged = Path(temp) / "new"
        for name, data in payloads.items():
            target = staged / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        old = Path(temp) / "old"
        if out.exists():
            out.rename(old)
        try:
            staged.rename(out)
        except OSError:
            if old.exists():
                old.rename(out)
            raise
