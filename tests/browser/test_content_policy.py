"""Exercise the browser's policy in the ready page and its actual blob worker."""

import json
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread


@contextmanager
def loopback_receiver():
    received = []

    class Handler(BaseHTTPRequestHandler):
        def parse_request(self):
            if not super().parse_request():
                return False
            received.append((self.command, self.path))
            return True

        def respond(self):
            # An empty JavaScript module is valid for a cross-origin import.
            self.send_response(200)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Content-Type", "text/javascript")
            self.send_header("Content-Length", "0")
            self.end_headers()

        do_GET = do_POST = do_OPTIONS = respond

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}", received
        finally:
            server.shutdown()
            thread.join()


# The host page and worker use their real APIs. All POST bodies are fixed
# markers and the server address comes from the loopback fixture above.
SETUP = """
const prefix = new URL(receiver);
if (prefix.hostname !== '127.0.0.1' || prefix.origin === location.origin)
    throw new Error('Expected the second loopback origin');
const nativeFetch = typeof window === 'undefined'
    ? WorkerGlobalScope.prototype.fetch
    : (Window.prototype.fetch ?? window.fetch);
if (typeof nativeFetch !== 'function' ||
    !Function.prototype.toString.call(nativeFetch).includes('[native code]'))
    throw new Error('The browser fetch function is unavailable');
if (typeof XMLHttpRequest !== 'function' || typeof WebSocket !== 'function')
    throw new Error('The browser must supply XMLHttpRequest and WebSocket');
const marker = 'vcf-gauntlet policy test';

async function observe(attempt) {
    let timer;
    try {
        return await Promise.race([
            Promise.resolve().then(attempt).then(() => ['completed', '']),
            new Promise(resolve => {
                timer = setTimeout(() => resolve(['timed out', 'No browser response']), 10000);
            })
        ]);
    } catch (error) {
        return ['failed', String(error)];
    } finally {
        clearTimeout(timer);
    }
}
"""

ATTEMPTS = {
    "xhr": """() => new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open('POST', new URL('xhr', prefix));
        xhr.onload = resolve;
        xhr.onerror = () => reject(new Error('XMLHttpRequest error'));
        xhr.send(marker);
    })""",
    "fetch": """() => nativeFetch.call(self, new URL('fetch', prefix),
                                       {method: 'POST', body: marker})""",
    "websocket": """() => new Promise((resolve, reject) => {
        const url = new URL('websocket', prefix);
        url.protocol = 'ws:';
        const socket = new WebSocket(url);
        socket.onopen = () => { socket.close(); resolve(); };
        socket.onerror = () => reject(new Error('WebSocket error'));
    })""",
    "import other": "() => import(new URL('empty.mjs', prefix).href)",
    "import own": "() => import(ownModule)",
}


def evaluated_attempts(target, label, operations, receiver):
    for operation in operations:
        # In particular, none of the evaluations sent to the application's
        # worker contains a dynamic import expression.
        expression = (
            "async receiver => {\n"
            + SETUP
            + "\nreturn observe("
            + ATTEMPTS[operation]
            + ");\n}"
        )
        try:
            result = target.evaluate(expression, f"{receiver}/{label}/")
        except Exception as error:
            raise AssertionError(
                f"Could not evaluate {operation} in {label}: {error}"
            ) from error
        yield label, operation, result


# This expression is evaluated in the page. Each new worker boots from an
# ordinary module source in a same-origin blob, exactly as the checker does.
RUN_MODULE = """
async source => {
    const blob = URL.createObjectURL(new Blob([source], {type: 'text/javascript'}));
    let worker, timer;
    try {
        worker = new Worker(blob, {type: 'module'});
        return await new Promise((resolve, reject) => {
            timer = setTimeout(() => reject(new Error('No response from test worker')), 60000);
            worker.onmessage = event => resolve({status: 'message', value: event.data});
            worker.onerror = event => resolve({status: 'worker error', value: event.message || 'Worker error'});
        });
    } finally {
        clearTimeout(timer);
        worker?.terminate();
        URL.revokeObjectURL(blob);
    }
}
"""


def module_attempts(page, receiver, own_module):
    operations = ("import own", "import other", "xhr", "fetch", "websocket")
    source = [
        f"const receiver = {json.dumps(receiver + '/module/')};",
        f"const ownModule = {json.dumps(own_module)};",
        SETUP,
        "const results = [];",
    ]
    for name in operations:
        source.append(f"results.push(await observe({ATTEMPTS[name]}));")
    source.append("self.postMessage(results);")
    # No debugger evaluation is sent to this worker. Its module performs its
    # own imports and reports its own results.
    message = page.evaluate(RUN_MODULE, "\n".join(source))
    assert message["status"] == "message", message
    for name, result in zip(operations, message["value"], strict=True):
        yield "test worker", name, result

    for name, url in (
        ("static other", receiver + "/static/empty.mjs"),
        ("static own", own_module),
    ):
        source = f'import {json.dumps(url)};\nself.postMessage("started");'
        message = page.evaluate(RUN_MODULE, source)
        if message["status"] == "worker error":
            result = ["failed to start", message["value"]]
        else:
            assert message == {"status": "message", "value": "started"}, message
            result = ["started", ""]
        yield "static worker", name, result


def test_page_and_worker_block_other_origin(browser, engine, site_origin):
    # No route handler can block the probes on behalf of the browser.
    with loopback_receiver() as (receiver, received), browser.new_context() as context:
        messages = []
        context.on("console", lambda msg: messages.append(f"{msg.type}: {msg.text}"))
        context.on("weberror", lambda err: messages.append(str(err.error)))
        page = context.new_page()
        try:
            page.goto(site_origin + "/check.html")
            ready = page.locator('main[data-state="ready"]')
            ready.wait_for(timeout=120_000)
            assert page.locator('input[type="file"]').evaluate_all(
                "items => items.every(input => !input.files.length)"
            )
            policy = page.locator(
                'meta[http-equiv="Content-Security-Policy"]'
            ).get_attribute("content")
            assert (
                "worker-src 'self' blob:" in policy and "connect-src 'self'" in policy
            )
            (worker,) = page.workers
            assert worker.url.startswith("blob:" + site_origin + "/")
            network = ("xhr", "fetch", "websocket")
            expected_positive = {
                "import own": "completed",
                "static own": "started",
                "static other": "failed to start",
            }
            mismatches = []
            for attempts in (
                evaluated_attempts(worker, "worker", network, receiver),
                evaluated_attempts(page, "page", (*network, "import other"), receiver),
                module_attempts(
                    page, receiver, site_origin + "/app/pyodide/pyodide.mjs"
                ),
            ):
                for scope, name, (status, detail) in attempts:
                    print(f"{engine} {scope} {name}: {status} ({detail})", flush=True)
                    if status != expected_positive.get(name, "failed"):
                        mismatches.append((scope, name, status, detail))
            assert not mismatches, mismatches
            assert not received, received
            assert ready.count() == 1 and worker in page.workers
        finally:
            print(
                f"{engine} second-server requests: {len(received)} {received}",
                flush=True,
            )
            print(f"{engine} policy console: {messages}", flush=True)
