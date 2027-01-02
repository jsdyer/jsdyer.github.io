"""Reproduce the older reporting request shape on two loopback origins only."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

# Pin the old source before extracting executable JS. Only the post function
# runs, with a synthetic visit and recommendation and a local destination.
PIN = '0d24885ad240454fb8dc676b80ecd1e0142345988ad8ba9c302d49479e182ead'


@contextmanager
def local_site(handler):
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}'
        finally:
            server.shutdown()
            thread.join()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('module', type=Path)
    parser.add_argument('--chromium')
    args = parser.parse_args()
    raw = args.module.read_bytes()
    if sha256(raw).hexdigest() != PIN:
        raise SystemExit('Supply the pinned bridge module described in the edge history README.')
    source = raw.decode()
    post = source[source.index('function post(data)'):source.index('// Only committed control')]
    calls = []
    loads = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            script = self.path == '/sender.js'
            if script:
                loads.append(1)
                content = (f'const SERVICE={json.dumps(api)}, excludedTools=new Set(), '
                           'visitSignals=()=>{};\n' + post)
            else:
                content = '<!doctype html><script src="/sender.js"></script>'
            self.send_response(200)
            self.send_header('Content-Type', 'text/javascript' if script else 'text/html')
            self.send_header('Cache-Control', 'max-age=600' if script else 'no-store')
            self.end_headers()
            self.wfile.write(content.encode())

        def finish_call(self):
            self.send_response(204)
            self.send_header('Access-Control-Allow-Origin', origin)
            self.send_header('Access-Control-Allow-Methods', 'POST, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
            self.end_headers()

        def do_POST(self):
            item = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            calls.append(('POST', item['type'], self.headers['Content-Type']))
            self.finish_call()

        def do_OPTIONS(self):
            calls.append(('OPTIONS', self.headers.get('Access-Control-Request-Headers')))
            self.finish_call()

    with local_site(Handler) as origin, local_site(Handler) as api, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium, args=[
            '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        print('Chromium', browser.version)
        page = browser.new_page()
        for step in ('fresh', 'cached'):
            calls.clear()
            page.goto(origin + '/' + step)
            statuses = page.evaluate("""async () => {
                const a=await post({type:'pageview',tool:'example',nav:'navigate'});
                const b=await post({type:'suggestion',tool:'example',target:'fixture',kind:'show',nav:'navigate'});
                return [a?.status,b?.status];
            }""")
            print(step, 'script loads so far', len(loads), calls)
            assert len(loads) == 1 and statuses == [204, 204]
            assert calls == [('POST', 'pageview', 'text/plain'), ('POST', 'suggestion', 'text/plain')]
        calls.clear()
        status = page.evaluate("""async () => (await fetch(SERVICE+'/event',{
            method:'POST',headers:{'Content-Type':'application/json'},
            body:JSON.stringify({type:'control'})})).status""")
        print('JSON control', calls)
        assert status == 204 and calls == [('OPTIONS', 'content-type'), ('POST', 'control', 'application/json')]
        browser.close()


if __name__ == '__main__':
    main()
