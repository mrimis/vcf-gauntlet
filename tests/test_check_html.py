"""Verify the static checker page without starting a browser or downloading assets."""

from dataclasses import replace
from hashlib import sha256

from test_site import CORPUS, RESULTS, page_at

from vcf_gauntlet import web_assets
from vcf_gauntlet.site import write_site

POLICY = (
    "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self' blob:; "
    "connect-src 'self'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'"
)
INTRO = (
    "Choose a VCF and press Check. The page looks for the 20 catalogued defects and prints the same report as the command line. "
    "The fixer then repairs what it can repair without changing a position, an allele or a genotype."
)
PRIVACY = (
    "This page reads the file here and does not upload it. The only requests it makes are downloads of its own program files "
    "from this site, about 7 MB on the first visit, and of the three small demo files. It asks for the program files when the "
    "page opens and again after Stop. It makes no request while it works on a file. The content policy forbids every "
    "request to another site, for the page and for the worker that reads the file. A browser test of the project checks all of this on every change."
)
LIMITS = (
    "The page runs the same Python code as the command line, compiled for the browser, and it is slower. "
    "In the reviewer's test in Chrome a check took about two minutes for each gigabyte of unpacked text. "
    "The fixer keeps its working files in memory here, so the page fixes files of up to 100 MB of unpacked text. "
    "For larger files use the command line. The page stores nothing in the browser."
)


def test_built_checker_elements_policy_and_fallbacks(tmp_path, monkeypatch):
    pin = web_assets.runtime_pin()
    runtime = tmp_path / "runtime"
    runtime.mkdir()
    for name in pin.files:
        (runtime / name).write_bytes(b"stand-in")
    monkeypatch.setattr(
        web_assets,
        "runtime_pin",
        lambda: replace(
            pin, files=dict.fromkeys(pin.files, sha256(b"stand-in").hexdigest())
        ),
    )
    for runtime_dir in (runtime, None):
        site = tmp_path / ("active" if runtime_dir else "static")
        write_site(RESULTS, CORPUS, site, runtime=runtime_dir)
        root = page_at(site, "check.html")
        main = root.find(".//main")
        assert main.get("data-state") == ("loading" if runtime_dir else "error")
        assert (
            root.find(".//head/meta[@http-equiv='Content-Security-Policy']").get(
                "content"
            )
            == POLICY
        )
        assert root.find(".//style") is None
        assert not any(
            "style" in node.attrib or any(key.startswith("on") for key in node.attrib)
            for node in root.iter()
        )
        scripts = root.findall(".//script")
        if runtime_dir:
            (script,) = scripts
            assert (
                script.attrib == {"type": "module", "src": "app/check.js"}
                and not script.text
            )
        else:
            assert not scripts
        assert main.find(".//h1").text == "Check your VCF in the browser"
        assert main.find(".//div[h1]/p").text == INTRO
        assert (
            main.findtext("section[h2='Your file stays on this computer']/p") == PRIVACY
        )
        assert main.findtext("section[h2='Limits']/p") == LIMITS
        assert (
            main.findtext(".//label[@for='vcf-file']")
            == "VCF file (.vcf, .vcf.gz or .vcf.bgz)"
        )
        assert (
            main.findtext(".//label[@for='reference-files']")
            == "Reference FASTA and its .fai index (optional, choose both files)"
        )
        for file_id in ("vcf-file", "reference-files"):
            field = main.find(f".//input[@id='{file_id}']")
            assert field.get("type") == "file"
            assert ("multiple" in field.attrib) == (file_id == "reference-files")
        hint = main.find(".//input[@id='reference-files']").get("aria-describedby")
        assert (
            main.findtext(f".//*[@id='{hint}']")
            == "Seven of the 20 checks need the reference. The index is the file that samtools faidx writes."
        )
        assert {button.get("id"): button.text for button in main.iter("button")} == {
            "check-button": "Check",
            "fix-button": "Fix what can be fixed",
            "stop-button": "Stop",
            "demo-button": "Try the demo file",
        }
        assert all("disabled" in button.attrib for button in main.iter("button"))
        status = main.find(".//*[@id='status']")
        assert status.get("role") == "status"
        assert status.text == (
            "This page needs JavaScript and a web server. If you opened it from a folder, use https://mrimis.github.io/vcf-gauntlet/check.html instead."
            if runtime_dir
            else "This copy of the site was built without the Python runtime, so the page cannot run here. Use https://mrimis.github.io/vcf-gauntlet/check.html or the command line."
        )
        assert "data-exit" in main.find(".//pre[@id='report']").attrib
        for key, label in (
            ("fixed", "Download the fixed file"),
            ("json", "Download the report as JSON"),
        ):
            link = main.find(f".//a[@id='download-{key}']")
            assert link.text == label
            assert "download" in link.attrib and "href" not in link.attrib
        for page in site.rglob("*.html"):
            if page.name != "check.html":
                assert (
                    page_at(site, page.relative_to(site).as_posix()).find(
                        ".//meta[@http-equiv='Content-Security-Policy']"
                    )
                    is None
                )
