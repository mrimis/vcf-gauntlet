"""Check the built source archive and wheel before they are published.

Usage: python tests/check_distribution.py DIST [--tag TAG]

DIST holds the two files that the command python -m build wrote. The
description that PyPI shows must be the README with every relative link
pointed at the tag of the release. With --tag, the version of the files
must be that tag.
"""

import argparse
import re
import sys
import tarfile
import zipfile
from email.parser import Parser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "mrimis/vcf-gauntlet"
ABSOLUTE = ("https://", "http://", "#", "mailto:")
TARGET = re.compile(r"\]\(([^)\s]+)\)")


def targets(markdown: str) -> list[tuple[bool, int, int]]:
    """Return (is_image, start, end) for the target of every link and picture.

    A picture may stand inside a link. So the opening bracket of a target is
    found by counting brackets backwards from the bracket that closes its label.
    """
    found = []
    for match in TARGET.finditer(markdown):
        depth = 0
        opening = match.start()
        while opening > 0:
            opening -= 1
            if markdown[opening] == "]":
                depth += 1
            elif markdown[opening] == "[":
                if depth == 0:
                    image = opening > 0 and markdown[opening - 1] == "!"
                    found.append((image, match.start(1), match.end(1)))
                    break
                depth -= 1
    return found


def relative_targets(markdown: str) -> list[tuple[bool, str]]:
    """Return (is_image, target) for every link that is not absolute."""
    return [
        (image, markdown[start:end])
        for image, start, end in targets(markdown)
        if not markdown[start:end].startswith(ABSOLUTE)
    ]


def expected_description(readme: str, version: str) -> str:
    """Rewrite the relative links of the README as PyPI must show them."""
    pages = f"https://github.com/{REPOSITORY}/blob/v{version}/"
    files = f"https://raw.githubusercontent.com/{REPOSITORY}/v{version}/"
    parts = []
    position = 0
    for image, start, end in targets(readme):
        if not readme[start:end].startswith(ABSOLUTE):
            parts += [readme[position:start], files if image else pages]
            position = start
    return "".join([*parts, readme[position:]])


def description_problems(description: str, readme: str, version: str) -> list[str]:
    problems = [
        f"relative link in the description: {target}"
        for target in re.findall(r"\]\(([^)]*)\)?", description)
        if not target.startswith(ABSOLUTE)
    ]
    if description != expected_description(readme, version):
        problems.append("the description is not the README with links at the tag")
    for _, target in relative_targets(readme):
        if not (ROOT / target.split("#", 1)[0]).is_file():
            problems.append(f"the README links to a missing file: {target}")
    return problems


def metadata(text: str) -> tuple[dict[str, str], str]:
    message = Parser().parsestr(text)
    return {key: message[key] for key in ("Name", "Version")}, message.get_payload()


def check(dist: Path, tag: str | None) -> list[str]:
    names = sorted(path.name for path in dist.iterdir())
    found = re.fullmatch(r"vcf_gauntlet-(.+)-py3-none-any\.whl", names[0])
    if len(names) != 2 or not found:
        return [f"expected one wheel and one source archive, found {names}"]
    version = found[1]
    if names[1] != f"vcf_gauntlet-{version}.tar.gz":
        return [f"expected vcf_gauntlet-{version}.tar.gz, found {names[1]}"]
    problems = []
    if tag is not None and tag != f"v{version}":
        problems.append(f"the files have version {version}, the tag is {tag}")
    with zipfile.ZipFile(dist / names[0]) as wheel:
        wheel_text = wheel.read(f"vcf_gauntlet-{version}.dist-info/METADATA").decode(
            "utf-8"
        )
    with tarfile.open(dist / names[1]) as archive:
        member = archive.extractfile(f"vcf_gauntlet-{version}/PKG-INFO")
        assert member is not None
        archive_text = member.read().decode("utf-8")
    fields, description = metadata(wheel_text)
    if fields != {"Name": "vcf-gauntlet", "Version": version}:
        problems.append(f"unexpected name or version in the wheel: {fields}")
    if metadata(archive_text) != (fields, description):
        problems.append(
            "the wheel and the source archive describe themselves differently"
        )
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    return problems + description_problems(description, readme, version)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dist", type=Path)
    parser.add_argument("--tag")
    args = parser.parse_args(argv)
    problems = check(args.dist, args.tag)
    for problem in problems:
        print(problem, file=sys.stderr)
    if not problems:
        print(f"The files in {args.dist} are ready for PyPI.")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
