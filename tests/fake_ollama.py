"""Ollama'nın kullandığımız uçlarını taklit eder: gerçek model gerekmez.

Tek başına çalıştırılırsa sohbet arayüzünü de açar (http://127.0.0.1:8080):
    python tests/fake_ollama.py
"""

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

YANIT = "Merhaba! Ben sahte bir modelim. Arayüzü gerçek model olmadan denemek için buradayım."


class SahteOllama(BaseHTTPRequestHandler):
    gecikme = 0.0
    istekler = []

    def log_message(self, *args):
        pass

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._json(200, {"models": [{"name": "sahte:1b"}]})

    def do_POST(self):
        istek = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.istekler.append(istek)
        if istek["model"] == "yok":
            return self._json(404, {"error": "model bulunamadı"})
        self.send_response(200)
        self.end_headers()
        try:
            for parca in YANIT.split(" "):
                satir = {"message": {"content": parca + " "}, "done": False}
                self.wfile.write(json.dumps(satir).encode() + b"\n")
                self.wfile.flush()
                time.sleep(self.gecikme)
            self.wfile.write(b'{"done": true}\n')
        except OSError:
            pass


def baslat(sinif, port=0):
    s = ThreadingHTTPServer(("127.0.0.1", port), sinif)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import server

    SahteOllama.gecikme = 0.15
    server.OLLAMA = "127.0.0.1:%d" % baslat(SahteOllama).server_address[1]
    print(f"http://127.0.0.1:{server.PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", server.PORT), server.Handler).serve_forever()
