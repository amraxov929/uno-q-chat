#!/usr/bin/env python3
"""UNO Q yerel sohbet sunucusu: sayfayı sunar, /api/* isteklerini Ollama'ya aktarır,
/api/sys ile kartın canlı CPU/RAM/ısı verisini verir."""
import glob
import http.client
import json
import os
import shutil
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

OLLAMA = os.environ.get("CHAT_OLLAMA", "127.0.0.1:11434")
HERE = os.path.dirname(os.path.abspath(__file__))
HOST = os.environ.get("CHAT_HOST", "0.0.0.0")
PORT = int(os.environ.get("CHAT_PORT", "8080"))
MAX_BODY = 1 << 20  # sohbet isteği için 1 MB fazlasıyla yeter

STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/three.min.js": ("three.min.js", "application/javascript"),
    "/earth.jpg": ("earth.jpg", "image/jpeg"),
}

_cpu = {"idle": 0, "total": 0, "pct": 0.0, "t": 0.0}


def _read(path):
    """/proc dosyasını okur; Linux dışında (geliştirme bilgisayarı) None döner."""
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return None


def _cpu_pct():
    stat = _read("/proc/stat")
    if stat is None:
        return None
    v = list(map(int, stat.splitlines()[0].split()[1:]))
    idle, total = v[3] + v[4], sum(v)
    now = time.time()
    if now - _cpu["t"] > 0.8 and total > _cpu["total"]:
        _cpu["pct"] = 100.0 * (1 - (idle - _cpu["idle"]) / (total - _cpu["total"]))
        _cpu.update(idle=idle, total=total, t=now)
    return round(max(0.0, min(100.0, _cpu["pct"])), 1)


def sysinfo():
    mem = {}
    for line in (_read("/proc/meminfo") or "").splitlines():
        k, v = line.split(":")
        mem[k] = int(v.split()[0]) // 1024
    temps = []
    for p in glob.glob("/sys/class/thermal/thermal_zone*/temp"):
        try:
            temps.append(int(_read(p)) / 1000)
        except (TypeError, ValueError):
            pass
    du = shutil.disk_usage(HERE)
    uptime = _read("/proc/uptime")
    return {
        "cpu": _cpu_pct(),
        "load": os.getloadavg()[0] if hasattr(os, "getloadavg") else None,
        "mem_used": mem["MemTotal"] - mem["MemAvailable"] if mem else None,
        "mem_total": mem.get("MemTotal"),
        "temp": round(max(temps), 1) if temps else None,
        "uptime": int(float(uptime.split()[0])) if uptime else None,
        "disk_used": du.used // 2**30,
        "disk_total": du.total // 2**30,
    }


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in STATIC:
            name, ctype = STATIC[path]
            with open(os.path.join(HERE, name), "rb") as f:
                self._send(200, f.read(), ctype)
        elif path == "/api/sys":
            self._send(200, json.dumps(sysinfo()).encode(), "application/json")
        elif path in ("/api/tags", "/api/ps"):
            self._proxy("GET", None)
        else:
            self._send(404, b"yok", "text/plain")

    def do_POST(self):
        if self.path == "/api/chat":
            try:
                n = int(self.headers.get("Content-Length", 0))
            except ValueError:
                n = -1
            if not 0 < n <= MAX_BODY:
                self.close_connection = True  # okunmayan gövde bağlantıda kalmasın
                return self._send(413 if n > MAX_BODY else 400, b"gecersiz istek", "text/plain")
            self._proxy("POST", self.rfile.read(n))
        else:
            self.close_connection = True
            self._send(404, b"yok", "text/plain")

    def _proxy(self, method, body):
        try:
            c = http.client.HTTPConnection(OLLAMA, timeout=600)
            c.request(method, self.path, body, {"Content-Type": "application/json"})
            r = c.getresponse()
        except Exception as e:
            msg = json.dumps({"error": f"Ollama'ya ulaşılamadı: {e}"}).encode()
            return self._send(502, msg, "application/json")
        self.send_response(r.status)
        self.send_header("Content-Type", "application/x-ndjson")
        self.send_header("Transfer-Encoding", "chunked")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            while True:
                chunk = r.read1(4096)
                if not chunk:
                    break
                self.wfile.write(b"%x\r\n%s\r\n" % (len(chunk), chunk))
                self.wfile.flush()
            self.wfile.write(b"0\r\n\r\n")
        except (OSError, http.client.HTTPException):
            # Tarayıcı "Durdur"a bastı ya da Ollama yarıda kesildi: yarım kalan
            # yanıtın ardından bağlantı yeniden kullanılamaz.
            self.close_connection = True
        finally:
            c.close()


if __name__ == "__main__":
    print(f"Sohbet arayüzü: http://{HOST}:{PORT}")
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
