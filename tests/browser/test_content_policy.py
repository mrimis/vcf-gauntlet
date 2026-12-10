"""Exercise the browser's policy in the ready page and its actual blob worker."""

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


# The four probes send only a fixed marker to the second loopback port.
PROBE = """
async ({origin, context}) => {
    const prefix = new URL('/' + context + '/', origin);
    if (prefix.hostname !== '127.0.0.1' || prefix.origin === location.origin)
        throw new Error('Expected the second loopback origin');
    // Exercise the native Web API, independently of the runtime's fetch
    // wrapper for the two resources it reads from memory.
    const nativeFetch = context === 'worker'
        ? WorkerGlobalScope.prototype.fetch
        : (Window.prototype.fetch ?? window.fetch);
    if (typeof nativeFetch !== 'function' ||
        !Function.prototype.toString.call(nativeFetch).includes('[native code]'))
        throw new Error('The browser fetch function is unavailable');

    if (typeof XMLHttpRequest !== 'function' || typeof WebSocket !== 'function')
        throw new Error('The browser must supply XMLHttpRequest and WebSocket');

    const marker = 'vcf-gauntlet policy test';
    const checks = {
        xhr: () => new Promise((resolve, reject) => {
            const xhr = new XMLHttpRequest();
            xhr.open('POST', new URL('xhr', prefix));
            xhr.onload = resolve;
            xhr.onerror = () => reject(new Error('XMLHttpRequest error'));
            xhr.send(marker);
        }),
        fetch: () => nativeFetch.call(self, new URL('fetch', prefix), {method: 'POST', body: marker}),
        import: () => import(new URL('empty.mjs', prefix).href),
        websocket: () => new Promise((resolve, reject) => {
            const url = new URL('websocket', prefix);
            url.protocol = 'ws:';
            const socket = new WebSocket(url);
            socket.onopen = () => { socket.close(); resolve(); };
            socket.onerror = () => reject(new Error('WebSocket error'));
        })
    };
    const results = [];
    for (const [name, attempt] of Object.entries(checks)) {
        let timer;
        try {
            const result = await Promise.race([
                Promise.resolve().then(attempt).then(() => 'completed'),
                new Promise(resolve => { timer = setTimeout(() => resolve('timed out'), 10000); })
            ]);
            results.push([name, result, '']);
        } catch (error) {
            results.push([name, 'failed', String(error)]);
        } finally {
            clearTimeout(timer);
        }
    }
    return results;
}
"""


def test_page_and_worker_block_other_origin(browser, engine, site_origin):
    # A fresh context has no route handler. If the browser sends any of the
    # probes, the second server can receive it, including a WebSocket handshake.
    with loopback_receiver() as (receiver, received), browser.new_context() as context:
        messages = []
        context.on("console", lambda msg: messages.append(f"{msg.type}: {msg.text}"))
        context.on("weberror", lambda err: messages.append(str(err.error)))
        page = context.new_page()
        try:
            page.goto(site_origin + "/check.html")
            page.locator('main[data-state="ready"]').wait_for(timeout=120_000)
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
            outcomes = []
            for name, target in (("worker", worker), ("page", page)):
                rows = target.evaluate(PROBE, {"origin": receiver, "context": name})
                for operation, result, detail in rows:
                    print(
                        f"{engine} {name} {operation}: {result} ({detail})", flush=True
                    )
                    outcomes.append((name, operation, result))
            assert len(outcomes) == 8 and all(row[2] == "failed" for row in outcomes)
            assert received == [], received
        finally:
            print(
                f"{engine} second-server requests: {len(received)} {received}",
                flush=True,
            )
            print(f"{engine} policy console: {messages}", flush=True)
