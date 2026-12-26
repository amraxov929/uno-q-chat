"""Çalıştırma (proje kökünde):  python -m unittest discover -s tests -v"""

import http.client
import json
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent)]

import server
from fake_ollama import YANIT, SahteOllama, baslat


class SunucuTesti(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.ollama = baslat(SahteOllama)
        cls.web = baslat(server.Handler)
        cls.adres = "127.0.0.1:%d" % cls.ollama.server_address[1]

    @classmethod
    def tearDownClass(cls):
        for s in (cls.web, cls.ollama):
            s.shutdown()
            s.server_close()

    def setUp(self):
        server.OLLAMA = self.adres
        SahteOllama.gecikme = 0
        self.c = http.client.HTTPConnection(*self.web.server_address, timeout=5)
        self.addCleanup(self.c.close)

    def iste(self, method, path, body=None):
        self.c.request(method, path, body)
        r = self.c.getresponse()
        return r.status, r.read()

    def sohbet(self, model="sahte:1b"):
        return json.dumps({"model": model, "messages": [{"role": "user", "content": "selam"}]})

    def test_statik_dosyalar(self):
        for yol in ("/", "/three.min.js", "/earth.jpg"):
            with self.subTest(yol):
                durum, govde = self.iste("GET", yol)
                self.assertEqual(durum, 200)
                self.assertGreater(len(govde), 1000)

    def test_listede_olmayan_dosya_verilmez(self):
        for yol in ("/server.py", "/../server.py", "/%2e%2e/server.py"):
            self.assertEqual(self.iste("GET", yol)[0], 404)

    def test_sistem_bilgisi(self):
        durum, govde = self.iste("GET", "/api/sys")
        self.assertEqual(durum, 200)
        self.assertGreater(json.loads(govde)["disk_total"], 0)

    def test_linux_proc_degerleri(self):
        proc = {
            "/proc/stat": "cpu  100 0 100 700 100 0 0 0 0 0\ncpu0 1 2 3 4\n",
            "/proc/meminfo": "MemTotal: 4096000 kB\nMemAvailable: 1024000 kB\n",
            "/proc/uptime": "3661.5 100.0\n",
        }
        with mock.patch.object(server, "_read", proc.get), \
                mock.patch.dict(server._cpu, idle=0, total=0, t=0.0):
            s = server.sysinfo()
        self.assertEqual((s["cpu"], s["mem_used"], s["mem_total"], s["uptime"]),
                         (20.0, 3000, 4000, 3661))

    def test_model_listesi(self):
        self.assertIn(b"sahte:1b", self.iste("GET", "/api/tags")[1])

    def test_sohbet_yaniti_eksiksiz_ve_baglanti_surer(self):
        for _ in range(2):
            durum, govde = self.iste("POST", "/api/chat", self.sohbet())
            satirlar = [json.loads(s) for s in govde.splitlines()]
            metin = "".join(s.get("message", {}).get("content", "") for s in satirlar)
            self.assertEqual((durum, metin.strip()), (200, YANIT))

    def test_yanit_parca_parca_gelir(self):
        SahteOllama.gecikme = 0.1
        t0 = time.monotonic()
        self.c.request("POST", "/api/chat", self.sohbet())
        r = self.c.getresponse()
        r.readline()
        ilk = time.monotonic() - t0
        r.read()
        self.assertLess(ilk, (time.monotonic() - t0) / 2)

    def test_ollama_hatasi_iletilir(self):
        durum, govde = self.iste("POST", "/api/chat", self.sohbet("yok"))
        self.assertEqual((durum, json.loads(govde)["error"]), (404, "model bulunamadı"))

    def test_ollama_kapaliysa_502(self):
        server.OLLAMA = "127.0.0.1:1"
        durum, govde = self.iste("GET", "/api/tags")
        self.assertEqual(durum, 502)
        self.assertIn("error", json.loads(govde))

    def test_cok_buyuk_ve_bos_istek_reddedilir(self):
        self.c.putrequest("POST", "/api/chat")
        self.c.putheader("Content-Length", str(server.MAX_BODY + 1))
        self.c.endheaders()
        self.assertEqual(self.c.getresponse().status, 413)
        self.c.close()
        self.assertEqual(self.iste("POST", "/api/chat", "")[0], 400)


if __name__ == "__main__":
    unittest.main()
