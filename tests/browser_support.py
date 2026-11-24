import base64
import json
import socket
import subprocess
import threading
import time
import urllib.request
import uuid
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import websocket

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def handle(self):
        try:
            super().handle()
        except (ConnectionResetError, BrokenPipeError):
            pass  # Navigation cancels an outstanding keep-alive connection.


class Browser:
    def __init__(self, width=1440, height=1000):
        self.events = []
        self.counter = 0
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(ROOT)))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.profile = ROOT / '.codex-tmp' / ('chrome-' + uuid.uuid4().hex)
        self.profile.mkdir(parents=True)
        with socket.socket() as endpoint:
            endpoint.bind(('127.0.0.1', 0))
            port = endpoint.getsockname()[1]
        self.process = subprocess.Popen([
            r'C:\Program Files\Google\Chrome\Application\chrome.exe',
            '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
            '--disable-background-networking', '--disable-extensions', '--disable-sync',
            '--remote-debugging-address=127.0.0.1', '--remote-debugging-port=' + str(port),
            '--user-data-dir=' + str(self.profile), 'about:blank',
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        deadline = time.monotonic() + 20
        while True:
            try:
                with urllib.request.urlopen(f'http://127.0.0.1:{port}/json', timeout=1) as response:
                    pages = json.load(response)
                break
            except (OSError, ValueError):
                pass
            if time.monotonic() > deadline:
                self.close()
                raise RuntimeError('Chrome debugging endpoint did not start')
            time.sleep(.1)
        target = next(p for p in pages if p['type'] == 'page')
        self.ws = websocket.create_connection(target['webSocketDebuggerUrl'], timeout=15, suppress_origin=True)
        for domain in ('Runtime', 'Page', 'Log', 'Network'):
            self.call(domain + '.enable')
        self.viewport(width, height)

    def call(self, method, params=None):
        self.counter += 1
        request_id = self.counter
        self.ws.send(json.dumps({'id': request_id, 'method': method, 'params': params or {}}))
        while True:
            message = json.loads(self.ws.recv())
            if message.get('id') == request_id:
                if 'error' in message:
                    raise RuntimeError(message['error'])
                return message.get('result', {})
            self.events.append(message)

    def viewport(self, width, height, mobile=False):
        return self.call('Emulation.setDeviceMetricsOverride', {
            'width': width, 'height': height, 'deviceScaleFactor': 1, 'mobile': mobile,
        })

    def navigate(self, path='docs/frontend/esp32_netz_frontend_v8.html'):
        self.call('Page.navigate', {'url': f'http://127.0.0.1:{self.server.server_port}/{path}'})
        deadline = time.monotonic() + 25
        while time.monotonic() < deadline:
            if self.evaluate("document.readyState === 'complete'"):
                return
            time.sleep(.2)
        raise RuntimeError('Page load timed out')

    def evaluate(self, expression):
        result = self.call('Runtime.evaluate', {
            'expression': expression, 'returnByValue': True, 'awaitPromise': True,
        })
        if 'exceptionDetails' in result:
            raise RuntimeError(result['exceptionDetails'])
        return result.get('result', {}).get('value')

    def screenshot(self, name):
        result = self.call('Page.captureScreenshot', {'captureBeyondViewport': False})
        path = ROOT / '.codex-tmp' / name
        path.write_bytes(base64.b64decode(result['data']))
        return path

    def close(self):
        if getattr(self, 'ws', None):
            self.ws.close()
        if getattr(self, 'process', None):
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
        if getattr(self, 'server', None):
            self.server.shutdown()
            self.server.server_close()


