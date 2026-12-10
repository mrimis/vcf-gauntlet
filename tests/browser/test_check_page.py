"""Compare the browser output to separate command-line runs on the same inputs."""

import gzip
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / "corpus"
REFS = [CORPUS / "reference.fa", CORPUS / "reference.fa.fai"]
DEMO_PATHS = ["/app/demo.vcf", "/corpus/reference.fa", "/corpus/reference.fa.fai"]


def cli(action, vcf, refs, folder, *, fixed_name=None):
    folder.mkdir()
    report = folder / "report.json"
    cmd = [
        sys.executable,
        "-m",
        "vcf_gauntlet.cli",
        action,
        str(vcf),
        "--json",
        str(report),
    ]
    if refs:
        cmd.extend(["--reference", str(refs[0])])
    fixed = folder / (fixed_name or vcf.name.replace(".vcf", ".fixed.vcf", 1))
    if action == "fix":
        cmd.extend(["--out", str(fixed)])
    process = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    return process, report, fixed


def compare(site, action, vcf, refs, folder, group, *, fixed_name=None):
    expected, json_file, output = cli(action, vcf, refs, folder, fixed_name=fixed_name)
    assert expected.returncode in (0, 1) and not expected.stderr, expected.stderr
    site.run(action, f"{group} {action}")
    report = site.page.locator("#report")
    assert int(report.get_attribute("data-exit")) == expected.returncode, vcf.name
    assert report.text_content() == expected.stdout, vcf.name
    data = json.loads(site.download("json")[1])
    assert data == json.loads(json_file.read_bytes()), vcf.name
    if action == "fix":
        name, content = site.download("fixed")
        assert name == output.name, vcf.name
        expected_bytes = output.read_bytes()
        if output.suffix in {".gz", ".bgz"}:
            assert gzip.decompress(content) == gzip.decompress(expected_bytes), vcf.name
        else:
            assert content == expected_bytes, vcf.name
    return data


def narrow_screen(page):
    page.set_viewport_size({"width": 320, "height": 750})
    sizes = page.locator("html").evaluate("""root => ({
        width: root.clientWidth, content: root.scrollWidth,
        overflow: [...root.querySelectorAll('body *')].filter(el =>
            el.id !== 'report' && el.clientWidth && el.scrollWidth > el.clientWidth + 1
            && el.getBoundingClientRect().width
        ).map(el => [el.tagName, el.id, el.clientWidth, el.scrollWidth]),
        wrapping: getComputedStyle(document.querySelector('#report')).whiteSpace
    })""")
    assert sizes["width"] == 320 and sizes["content"] == 320, sizes
    assert not sizes["overflow"], sizes
    assert sizes["wrapping"] in ("pre-wrap", "break-spaces", "normal"), sizes


def test_corpus_demo_and_network(engine, session, tmp_path):
    manifest = json.loads((CORPUS / "manifest.json").read_bytes())
    vcfs = [
        CORPUS / entry["path"]
        for entry in manifest["files"]
        if entry["path"].endswith(".vcf")
    ]
    assert len(vcfs) == 21
    with session() as site:
        before = site.network()
        for reference in (False, True):
            refs = REFS if reference else []
            for vcf in vcfs:
                site.select(vcf, refs)
                trial = tmp_path / f"{vcf.stem}-{reference}"
                trial.mkdir()
                data = compare(site, "check", vcf, refs, trial / "check", "corpus")
                can_fix = any(
                    row["status"] == "found" and row["fixable"]
                    for row in data["defects"]
                )
                assert site.page.locator("#fix-button").is_enabled() == can_fix, (
                    vcf.name
                )
                if can_fix:
                    compare(site, "fix", vcf, refs, trial / "fix", "corpus")
                assert site.network() == before, vcf.name

        prior_runs = site.page.evaluate("() => window.browserTestIntervals.length")
        demo_start = len(site.trace)
        site.run("demo", "demo check")
        assert (
            site.page.evaluate("() => window.browserTestIntervals.length")
            == prior_runs + 1
        )
        demo_requests = site.trace[demo_start:]
        assert Counter(path for _, _, _, path in demo_requests) == Counter(DEMO_PATHS)
        assert all(
            state != "working" and runs == prior_runs
            for state, runs, _, _ in demo_requests
        ), demo_requests
        demo_report = json.loads(site.download("json")[1])
        assert [d["id"] for d in demo_report["defects"] if d["status"] == "found"] == [
            "VG004",
            "VG008",
            "VG013",
            "VG015",
            "VG019",
        ]
        site.run("fix", "demo fix")
        assert (
            site.download("fixed")[1]
            == next((CORPUS / "defects").glob("VG015-*.vcf")).read_bytes()
        )
        after_demo = site.network()
        for start, end in zip(before, after_demo, strict=True):
            assert Counter(end[len(start) :]) == Counter(DEMO_PATHS), end[len(start) :]
        if engine == "chromium":
            narrow_screen(site.page)
        large_file_and_stop(site, engine, tmp_path, after_demo)
        assert site.page.context.cookies() == []
        assert site.page.locator("html").evaluate(
            "async () => [localStorage.length, sessionStorage.length, (await caches.keys()).length]"
        ) == [0, 0, 0]
        site.print_trace(engine)


@pytest.fixture
def chromium(engine):
    if engine != "chromium":
        pytest.skip("Chromium-specific regression")


def test_invalid_file_and_compressed_download(chromium, session, tmp_path):
    broken = tmp_path / "bad.vcf"
    broken.write_bytes(b"This is not a VCF.\n")
    expected, _, _ = cli("check", broken, [], tmp_path / "expected")
    assert expected.returncode == 2
    with session() as site:
        before = site.network()
        site.select(broken)
        site.run("check", "invalid check", state="error")
        assert site.page.locator("#status").text_content() == expected.stderr.rstrip(
            "\n"
        )
        assert site.page.locator("#report").get_attribute("data-exit") == "2"

        plain = next((CORPUS / "defects").glob("VG008-*.vcf"))
        compressed = tmp_path / "compressed.vcf.gz"
        compressed.write_bytes(gzip.compress(plain.read_bytes(), mtime=0))
        site.select(compressed, REFS[:1])
        if (
            site.page.locator("#status").text_content()
            != "Choose the FASTA and its .fai index together."
        ):
            site.click("#check-button")
        site.wait("error")
        site.counts["incomplete reference"] += 1
        assert (
            site.page.locator("#status").text_content()
            == "Choose the FASTA and its .fai index together."
        )
        for name, expected in (
            ("compressed.vcf.gz", "compressed.fixed.vcf.gz"),
            ("calls.gz", "calls.fixed.vcf.gz"),
            ("calls.bgz", "calls.fixed.vcf.bgz"),
            ("calls.VCF.GZ", "calls.fixed.vcf.gz"),
        ):
            source = tmp_path / name
            if source != compressed:
                source.write_bytes(compressed.read_bytes())
            site.select(source, REFS)
            compare(site, "check", source, REFS, tmp_path / (name + "-check"), "gzip")
            compare(
                site,
                "fix",
                source,
                REFS,
                tmp_path / (name + "-fix"),
                "gzip",
                fixed_name=expected,
            )
            filename, data = site.download("fixed")
            assert filename == expected and data[12:14] == b"BC"
            assert gzip.decompress(data) == (CORPUS / "base.vcf").read_bytes()
        assert site.network() == before


def make_large(path, size):
    first, rest = (
        next((CORPUS / "defects").glob("VG008-*.vcf")).read_bytes().split(b"\n", 1)
    )
    # Keep the 60 records and enlarge their header to the requested decimal byte size.
    line = b"##comment=" + b"x" * 100 + b"\n"
    budget = size - (len(first) + 1 + len(rest))
    blocks, tail = divmod(budget, len(line) * 1000)
    lines, extra = divmod(tail, len(line))
    with path.open("wb") as stream:
        stream.write(first + b"\n")
        block = line * 1000
        for _ in range(blocks):
            stream.write(block)
        stream.write(line * lines)
        if extra:
            stream.write(b"#" * (extra - 1) + b"\n")
        stream.write(rest)
    assert path.stat().st_size == size


def large_file_and_stop(site, engine, tmp_path, before):
    large = tmp_path / "large.vcf"
    make_large(large, 101_000_000 if engine == "chromium" else 24_000_000)
    site.select(large)
    site.run("check", "large check")
    if engine == "chromium":
        site.run("fix", "large limit", state="error")
        assert site.page.locator("#status").text_content() == (
            "This file has more than 100 MB of unpacked text. Use the command line for it: "
            "vcf-gauntlet fix large.vcf --out large.fixed.vcf"
        )
    assert site.network() == before
    site.click("#check-button")
    site.wait("working")
    assert site.page.locator("#status").text_content() == "Checking large.vcf."
    for button in ("check", "fix", "demo"):
        assert site.page.locator(f"#{button}-button").is_disabled()
    assert site.network() == before
    original_workers = tuple(site.page.workers)
    site.click("#stop-button")
    site.wait("stopped")
    assert site.page.locator("#status").text_content() == "Stopped."
    site.counts["stopped check"] += 1
    site.wait("ready")
    assert site.page.locator("#stop-button").is_disabled()
    assert original_workers and all(
        w not in site.page.workers for w in original_workers
    )
    site.after_stop(before)
    restarted = site.network()
    site.select(CORPUS / "base.vcf")
    compare(site, "check", CORPUS / "base.vcf", [], tmp_path / "recovery", "recovery")
    assert site.network() == restarted


def test_site_without_runtime(chromium, session):
    with session(runtime=False) as site:
        assert site.page.locator("#status").text_content() == (
            "This copy of the site was built without the Python runtime, so the page cannot run here. "
            "Use https://mrimis.github.io/vcf-gauntlet/check.html or the command line."
        )
        assert site.page.locator("script").count() == 0
        for paths in site.network():
            assert all(
                not p.endswith((".js", ".mjs", ".wasm", ".zip")) for p in paths
            ), paths


def test_earlier_download_urls_revoked(chromium, session):
    watch_urls = """
    window.browserTestUrls = {created: [], revoked: []};
    const create = URL.createObjectURL.bind(URL);
    const revoke = URL.revokeObjectURL.bind(URL);
    URL.createObjectURL = blob => {
        const url = create(blob);
        window.browserTestUrls.created.push(url);
        return url;
    };
    URL.revokeObjectURL = url => {
        window.browserTestUrls.revoked.push(url);
        revoke(url);
    };
    """
    with session(init_script=watch_urls) as site:
        bootstrap = site.page.workers[0].url
        at_ready = site.page.evaluate("() => window.browserTestUrls")
        assert at_ready == {"created": [bootstrap], "revoked": [bootstrap]}
        site.select(next((CORPUS / "defects").glob("VG008-*.vcf")))
        site.run("check", "download lifetime check")
        check_url = site.page.locator("#download-json").get_attribute("href")
        site.run("fix", "download lifetime fix")
        prior = site.page.evaluate("() => window.browserTestUrls")
        fixed_urls = {
            site.page.locator("#download-" + link).get_attribute("href")
            for link in ("fixed", "json")
        }
        assert len(fixed_urls) == 2 and fixed_urls == set(prior["created"]) - {
            check_url,
            bootstrap,
        }
        assert check_url in prior["revoked"] and fixed_urls.isdisjoint(prior["revoked"])
        site.run("check", "download lifetime check")
        current = site.page.evaluate("() => window.browserTestUrls")
        assert set(prior["created"]) <= set(current["revoked"])
        assert (
            site.page.locator("#download-json").get_attribute("href")
            not in current["revoked"]
        )
