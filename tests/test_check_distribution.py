import io
import re
import tarfile
import tomllib
import zipfile
from pathlib import Path

from check_distribution import (
    description_problems,
    expected_description,
    main,
    relative_targets,
)

from vcf_gauntlet import __version__

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
README = (ROOT / "README.md").read_text(encoding="utf-8")
CONFIG = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def built_description(readme: str, version: str) -> str:
    """Apply the substitutions of pyproject.toml the way the build does."""
    hook = CONFIG["tool"]["hatch"]["metadata"]["hooks"]["fancy-pypi-readme"]
    for substitution in hook["substitutions"]:
        replacement = substitution["replacement"].replace("$HFPR_VERSION", version)
        readme = re.sub(substitution["pattern"], replacement, readme)
    return readme


def test_relative_links_and_images_in_description():
    pages = "https://github.com/mrimis/vcf-gauntlet/blob/v1.2.3/"
    files = "https://raw.githubusercontent.com/mrimis/vcf-gauntlet/v1.2.3/"
    badge = "![Badge](https://example.org/badge.svg)"
    source = (
        "[Guide](docs/USAGE.md#check) ![Overview](docs/overview.svg) "
        "[Site](https://example.org/) [Local](#limits) "
        f"[{badge}](https://example.org/badge) "
        "[![Overview](docs/overview.svg)](docs/USAGE.md) "
        f"[{badge}](LICENSE) "
        "[![Overview](docs/overview.svg)](https://example.org/) "
        "[Mail](mailto:a@example.org)"
    )
    expected = (
        f"[Guide]({pages}docs/USAGE.md#check) ![Overview]({files}docs/overview.svg) "
        "[Site](https://example.org/) [Local](#limits) "
        f"[{badge}](https://example.org/badge) "
        f"[![Overview]({files}docs/overview.svg)]({pages}docs/USAGE.md) "
        f"[{badge}]({pages}LICENSE) "
        f"[![Overview]({files}docs/overview.svg)](https://example.org/) "
        "[Mail](mailto:a@example.org)"
    )
    assert relative_targets(source) == [
        (False, "docs/USAGE.md#check"),
        (True, "docs/overview.svg"),
        (True, "docs/overview.svg"),
        (False, "docs/USAGE.md"),
        (False, "LICENSE"),
        (True, "docs/overview.svg"),
    ]
    assert expected_description(source, "1.2.3") == expected
    assert built_description(source, "1.2.3") == expected
    assert description_problems(expected, source, "1.2.3") == []
    titled = '[Guide](docs/USAGE.md "The guide")'
    assert built_description(titled, "1.2.3") == titled
    assert description_problems(titled, titled, "1.2.3") == [
        'relative link in the description: docs/USAGE.md "The guide"'
    ]


def test_readme_substitutions_match_expected_description():
    hook = CONFIG["tool"]["hatch"]["metadata"]["hooks"]["fancy-pypi-readme"]
    assert hook["fragments"] == [{"path": "README.md"}]
    assert hook["content-type"] == "text/markdown"
    description = built_description(README, __version__)
    assert description == expected_description(README, __version__)
    assert description_problems(description, README, __version__) == []
    assert "python -m pip install vcf-gauntlet" in description.splitlines()


def test_distribution_metadata():
    project = CONFIG["project"]
    assert project["dynamic"] == ["version", "readme"]
    assert "readme" not in project
    assert project["license"] == "MIT AND CC-BY-4.0"
    assert project["license-files"] == ["LICENSE", "LICENSE-DATA"]
    assert project["dependencies"] == []
    assert project["urls"] == {
        "Homepage": "https://mrimis.github.io/vcf-gauntlet/",
        "Documentation": "https://mrimis.github.io/vcf-gauntlet/use.html",
        "Repository": "https://github.com/mrimis/vcf-gauntlet",
        "Issues": "https://github.com/mrimis/vcf-gauntlet/issues",
        "Changelog": "https://github.com/mrimis/vcf-gauntlet/blob/main/CHANGELOG.md",
        "DOI": "https://doi.org/10.5281/zenodo.25027971",
    }
    assert CONFIG["build-system"]["requires"] == [
        "hatchling>=1.26",
        "hatch-fancy-pypi-readme>=25.1",
    ]


def write_distribution(folder, description, name="vcf-gauntlet"):
    prefix = f"vcf_gauntlet-{__version__}"
    metadata = f"Name: {name}\nVersion: {__version__}\n\n{description}".encode("utf-8")
    with zipfile.ZipFile(folder / f"{prefix}-py3-none-any.whl", "w") as wheel:
        wheel.writestr(f"{prefix}.dist-info/METADATA", metadata)
    with tarfile.open(folder / f"{prefix}.tar.gz", "w:gz") as archive:
        info = tarfile.TarInfo(f"{prefix}/PKG-INFO")
        info.size = len(metadata)
        archive.addfile(info, io.BytesIO(metadata))


def test_check_distribution_accepts_matching_files(tmp_path, capsys):
    write_distribution(tmp_path, expected_description(README, __version__))
    assert main([str(tmp_path), "--tag", f"v{__version__}"]) == 0
    assert capsys.readouterr() == (f"The files in {tmp_path} are ready for PyPI.\n", "")


def test_check_distribution_rejects_another_tag(tmp_path, capsys):
    write_distribution(tmp_path, expected_description(README, __version__))
    assert main([str(tmp_path), "--tag", "v9.9.9"]) == 1
    assert "the tag is v9.9.9" in capsys.readouterr().err


def test_check_distribution_rejects_relative_links(tmp_path, capsys):
    write_distribution(tmp_path, README)
    assert main([str(tmp_path)]) == 1
    assert (
        "relative link in the description: docs/CATALOGUE.md" in capsys.readouterr().err
    )


def test_check_distribution_rejects_another_name(tmp_path, capsys):
    write_distribution(
        tmp_path, expected_description(README, __version__), name="other"
    )
    assert main([str(tmp_path)]) == 1
    assert "unexpected name or version in the wheel" in capsys.readouterr().err


def test_check_distribution_rejects_extra_file(tmp_path, capsys):
    write_distribution(tmp_path, expected_description(README, __version__))
    (tmp_path / "extra.txt").touch()
    assert main([str(tmp_path)]) == 1
    assert "expected one wheel and one source archive" in capsys.readouterr().err


def test_publish_workflow_trigger_and_permissions():
    workflow = (WORKFLOWS / "publish.yml").read_text(encoding="utf-8")
    header, jobs = workflow.split("\njobs:\n")
    assert header.strip().split("\n\n")[1:] == [
        "on:\n  release:\n    types: [published]",
        "permissions:\n  contents: read",
    ]
    build, publish = jobs.split("\n  publish:\n")
    assert build.startswith("  build:\n")
    assert (
        '          python tests/check_distribution.py dist --tag "$GITHUB_REF_NAME"'
        in build.splitlines()
    )
    assert "    needs: build\n" in publish
    assert "    environment:\n      name: pypi\n" in publish
    assert "    permissions:\n      id-token: write\n" in publish
    assert workflow.count("id-token:") == 1
    assert re.findall(r"uses: (pypa/\S+)", workflow) == [
        "pypa/gh-action-pypi-publish@release/v1"
    ]
    for forbidden in ("secrets.", "password", "workflow_dispatch", "pull_request"):
        assert forbidden not in workflow


def test_ci_distribution_build_matches_publish_workflow():
    ci = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    job = ci.split("\n  distribution:\n", 1)[1]
    job = re.split(r"^  [\w-]+:\s*$", job, maxsplit=1, flags=re.MULTILINE)[0]
    build = (
        (WORKFLOWS / "publish.yml")
        .read_text(encoding="utf-8")
        .split("\n  publish:\n")[0]
    )
    commands = [
        'python -m pip install "build==1.6.1" "twine==7.0.0"',
        "python -m build",
        "python -m twine check --strict dist/*",
    ]
    assert re.findall(r"^          ((?:python|cmp) .+)$", job, re.MULTILINE) == [
        *commands,
        "python tests/check_distribution.py dist",
        'python -m pip wheel --no-deps . --wheel-dir "$RUNNER_TEMP/wheels"',
        'cmp dist/*.whl "$RUNNER_TEMP"/wheels/*.whl',
    ]
    assert re.findall(r"^          (python .+)$", build, re.MULTILINE)[:3] == commands
