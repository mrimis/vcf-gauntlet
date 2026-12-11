"""Run an opted-in browser against a freshly served copy of the built site."""

import os
from collections import Counter
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from time import time_ns

import pytest
from wire_arrivals import Arrival, during_runs, judged_by_time

# Match paths including their query component; only these exact targets are allowed.
RUNTIME_FILES = {
    "/app/pyodide/" + name
    for name in (
        "pyodide.mjs",
        "pyodide.asm.mjs",
        "pyodide.asm.wasm",
        "python_stdlib.zip",
        "pyodide-lock.json",
    )
}
AFTER_STOP = RUNTIME_FILES | {"/app/worker.js", "/app/vcf_gauntlet.zip"}
ALLOWED = AFTER_STOP | {
    "/check.html",
    "/style.css",
    "/app/check.js",
    "/favicon.ico",
    "/app/demo.vcf",
    "/corpus/reference.fa",
    "/corpus/reference.fa.fai",
}

# The page and both servers run on the same machine. Store epoch milliseconds
# for comparison with arrival times recorded independently by the site server.
WATCH_RUNS = """
window.browserTestIntervals = [];
new MutationObserver(records => {
    const now = performance.timeOrigin + performance.now();
    const changes = records.filter(record => record.target.matches("main"));
    for (const [i, change] of changes.entries()) {
        const state = changes[i + 1]?.oldValue ?? change.target.dataset.state;
        if (state === change.oldValue) continue;
        if (state === "working") window.browserTestIntervals.push([now, null]);
        if (change.oldValue === "working") window.browserTestIntervals.at(-1)[1] = now;
    }
}).observe(document, {attributes: true, attributeOldValue: true,
    attributeFilter: ["data-state"], subtree: true});
"""


def body_size(handler):
    if handler.headers.get("Transfer-Encoding", "").lower().endswith("chunked"):
        total = 0
        while True:
            line = handler.rfile.readline()
            length = int(line.partition(b";")[0].strip(), 16)
            if length == 0:
                while handler.rfile.readline() not in (b"\r\n", b""):
                    pass  # Consume trailers after the last chunk.
                return total
            total += len(handler.rfile.read(length))
            if handler.rfile.read(2) != b"\r\n":
                raise ValueError("Incomplete HTTP request chunk")
    return len(handler.rfile.read(int(handler.headers.get("Content-Length", "0"))))


@pytest.fixture(scope="session")
def engine():
    selected = os.getenv("VCF_GAUNTLET_BROWSER")
    if not selected:
        pytest.skip("set VCF_GAUNTLET_BROWSER to run the Playwright tests")
    assert selected in ("chromium", "firefox", "webkit"), selected
    return selected


@pytest.fixture(scope="session")
def browser(engine):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        with getattr(playwright, engine).launch() as instance:
            print(f"Browser: {engine} {instance.version}", flush=True)
            yield instance


@pytest.fixture(scope="session")
def counts(engine):
    completed = Counter()
    yield completed
    print(f"Browser runs ({engine}): {dict(sorted(completed.items()))}", flush=True)
    validation = {"large limit", "incomplete reference", "stopped check"}
    python_runs = sum(n for case, n in completed.items() if case not in validation)
    print(f"Completed Python command runs ({engine}): {python_runs}", flush=True)
    print(f"Total browser actions ({engine}): {sum(completed.values())}", flush=True)


@contextmanager
def serve(directory):
    requests = []

    class Handler(SimpleHTTPRequestHandler):
        extensions_map = {
            **SimpleHTTPRequestHandler.extensions_map,
            ".mjs": "text/javascript",
            ".wasm": "application/wasm",
        }

        def parse_request(self):
            arrived = time_ns() / 1_000_000
            if not super().parse_request():
                return False
            requests.append(Arrival(self.command, self.path, body_size(self), arrived))
            return True

        def log_message(self, *args):
            pass

    handler = partial(Handler, directory=str(directory))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", requests
        finally:
            server.shutdown()
            thread.join()


class Session:
    def __init__(self, page, origin, received, counts):
        self.page = page
        self.origin = origin
        self.received = received
        self.counts = counts
        self.requests = []
        self.blob_events = 0
        self.expected_runs = 0
        self.trace = []
        self.failed_site_paths = []
        self.errors = []
        self.messages = []
        context = page.context
        context.add_init_script(WATCH_RUNS)
        context.on("request", self.request)
        # Pause before sending each request and read the actual page state.
        # Routing disables the browser HTTP cache, exposing replacement loads.
        context.route("**/*", self.inspect_route)
        context.on(
            "console", lambda msg: self.messages.append(f"{msg.type}: {msg.text}")
        )
        context.on("weberror", lambda error: self.errors.append(str(error.error)))
        context.on("requestfailed", self.request_failed)
        page.on("crash", lambda _: self.errors.append("The page crashed."))
        page.on("websocket", lambda sock: self.errors.append(f"WebSocket: {sock.url}"))

    def request(self, req):
        if req.url.startswith("blob:" + self.origin + "/"):
            self.blob_events += 1  # Includes local reads of a chosen file.
            if req.method != "GET" or req.post_data_buffer is not None:
                self.errors.append("Own-origin blob event was not a bodyless GET")
            return
        self.requests.append((req.method, req.url, req.post_data_buffer))

    def request_failed(self, req):
        self.messages.append(f"request failed: {req.url}: {req.failure}")
        if req.url.startswith(self.origin + "/"):
            self.failed_site_paths.append(req.url.removeprefix(self.origin))

    def paused_paths(self):
        return [path for _, _, _, path in self.trace]

    def inspect_route(self, route):
        req = route.request
        if req.url.startswith("blob:" + self.origin + "/"):
            route.continue_()
            return
        if req.is_navigation_request():
            state, runs = "before document", 0
        else:
            state, runs = self.page.evaluate("""() => [
                document.querySelector('main')?.dataset.state ?? 'before main',
                window.browserTestIntervals?.length ?? 0]""")
        path = req.url.removeprefix(self.origin)
        self.trace.append((state, runs, req.method, path))
        if (
            req.method != "GET"
            or path not in ALLOWED
            or req.post_data_buffer is not None
        ):
            self.errors.append(
                f"Forbidden request: {req.method} {path} in state {state}"
            )
            route.abort()
        else:
            route.continue_()

    def after_stop(self, before):
        for start, end in zip(before, self.network(), strict=True):
            new = end[len(start) :]
            assert all(path in AFTER_STOP for path in new), new

    def print_trace(self, engine):
        print("Whole-session requests (state | method | path)", flush=True)
        for state, _, method, path in self.trace:
            print(f"{state} | {method} | {path}", flush=True)
        by_time = judged_by_time(
            self.received, self.paused_paths(), self.failed_site_paths
        )
        print(
            f"Whole-session requests ({engine}): site server={len(self.received)}, "
            f"judged by arrival time={len(by_time)}, during runs={len(self.wire_during_runs())}, "
            f"Playwright blob events={self.blob_events}",
            flush=True,
        )

    def wire_during_runs(self):
        intervals = self.page.evaluate("() => window.browserTestIntervals")
        assert len(intervals) == self.expected_runs, intervals
        assert all(end is not None and end >= start for start, end in intervals), (
            intervals
        )
        return during_runs(
            self.received, self.paused_paths(), self.failed_site_paths, intervals
        )

    def wait(self, state):
        selectors = [f'main[data-state="{state}"]']
        if state != "error":
            selectors.append('main[data-state="error"]')
        self.page.locator(", ".join(selectors)).wait_for(state="attached")
        assert self.page.locator("main").get_attribute("data-state") == state, (
            self.diagnostics()
        )

    def diagnostics(self):
        status = self.page.locator("#status").text_content(timeout=5000)
        return f"Status: {status}\nConsole: {self.messages}\nPage errors: {self.errors}"

    def private(self):
        for method, url, body in self.requests:
            assert (
                method == "GET"
                and url.removeprefix(self.origin) in ALLOWED
                and body is None
            ), (method, url, "body present" if body is not None else "no body")
        for request in self.received:
            assert (
                request.method == "GET"
                and request.path in ALLOWED
                and request.body_size == 0
            ), request
        during = self.wire_during_runs()
        assert not during, (
            during,
            self.page.evaluate("() => window.browserTestIntervals"),
        )
        assert all(state != "working" for state, *_ in self.trace), self.trace
        assert Counter(self.paused_paths()) == Counter(self.network()[0])
        assert not self.errors, self.diagnostics()

    def network(self):
        return (
            [url.removeprefix(self.origin) for _, url, _ in self.requests],
            [request.path for request in self.received],
        )

    def select(self, vcf, refs=()):
        self.page.locator("#vcf-file").set_input_files(vcf)
        self.page.locator("#reference-files").set_input_files(list(refs))
        assert self.page.locator("#fix-button").is_disabled()

    def click(self, selector):
        if selector == "#stop-button":
            self.expected_runs += 1  # This run ends at Stop, before replacement loads.
        control = self.page.locator(selector)
        assert control.is_visible() and control.is_enabled(), selector
        # Dispatch a real pointer click without Playwright's animation-frame
        # stability wait, which stalls with this page's content policy.
        control.click(force=True, timeout=10_000)

    def run(self, action, count, state="done"):
        self.click(f"#{action}-button")
        self.wait(state)
        self.expected_runs += 1
        self.counts[count] += 1
        if state == "done":
            label = "Fix" if action == "fix" else "Check"
            assert self.page.locator("#status").text_content() == f"{label} finished."

    def download(self, name):
        with self.page.expect_download() as result:
            self.click(f"#download-{name}")
        download = result.value
        assert download.failure() is None
        return download.suggested_filename, download.path().read_bytes()


@pytest.fixture
def session(browser, counts):
    @contextmanager
    def open_site(*, runtime=True, init_script=None):
        variable = (
            "VCF_GAUNTLET_BROWSER_SITE" if runtime else "VCF_GAUNTLET_STATIC_SITE"
        )
        directory = Path(os.environ[variable]).resolve()
        assert (directory / "check.html").is_file(), directory
        with (
            serve(directory) as (origin, received),
            browser.new_context(
                service_workers="block",
                accept_downloads=True,
            ) as context,
        ):
            if init_script is not None:
                context.add_init_script(init_script)
            page = context.new_page()
            page.set_default_timeout(120_000)
            site = Session(page, origin, received, counts)
            try:
                page.goto(origin + "/check.html")
                if runtime:
                    site.wait("ready")
                    assert page.locator("#status").text_content() == "Ready."
                yield site
                site.private()
            except BaseException:
                print(
                    "Browser console:",
                    site.messages,
                    "Page errors:",
                    site.errors,
                    flush=True,
                )
                print("Request paths:", site.network(), flush=True)
                raise

    return open_site


@pytest.fixture
def site_origin():
    directory = Path(os.environ["VCF_GAUNTLET_BROWSER_SITE"]).resolve()
    with serve(directory) as (origin, _):
        yield origin
