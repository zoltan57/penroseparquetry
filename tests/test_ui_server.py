import base64
import binascii
import http.client
import json
import socket
import struct
import tempfile
import threading
import unittest
import zlib
from pathlib import Path
from xml.etree import ElementTree

from penroseparquetry.settings import load_preset
from penroseparquetry.ui.server import DashboardHandler, DashboardServer
from penroseparquetry.ui.settings import settings_from_preset


class DashboardServerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.preset = self.root / "preset.cfg"
        self.preset.write_text(
            "[layout]\nshape = \"rectangle\"\nwidth = 120\nheight = 80\n"
            "min_tile_edge = 25\nngen = 2\n"
            "borders = [{ thickness = 5, color = \"#8B4513\" }]\n"
            "[output]\nout_dir = \"images\"\n",
            encoding="utf-8",
        )
        self.server = DashboardServer(self.root, self.preset)
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.start()
        self.origin = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.thread.join()
        self.server.server_close()
        self.temporary.cleanup()

    def post(self, endpoint, data, *, origin=None, token=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=30)
        try:
            connection.request(
                "POST", endpoint, body=json.dumps(data),
                headers={
                    "Content-Type": "application/json",
                    "Origin": self.origin if origin is None else origin,
                    "X-Dashboard-Token": self.server.token if token is None else token,
                },
            )
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def post_binary(self, endpoint, data, content_type, *, origin=None, token=None, folder="images"):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=30)
        try:
            connection.request(
                "POST", endpoint, body=data,
                headers={
                    "Content-Type": content_type,
                    "Origin": self.origin if origin is None else origin,
                    "X-Dashboard-Token": self.server.token if token is None else token,
                    "X-Output-Directory-Base64": base64.b64encode(folder.encode()).decode("ascii"),
                },
            )
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def _exported_settings(self, settings: dict) -> dict:
        status, response = self.post(
            "/api/save-preset", {"settings": settings, "filename": "ABCD1234-test.cfg"},
        )
        self.assertEqual(status, 200, response)
        return load_preset(self.root / "images" / response["filename"])

    def test_disconnected_client_does_not_trigger_a_second_response(self):
        for body in ("{}", "{"):
            server_socket, client_socket = socket.socketpair()
            with self.subTest(body=body), server_socket, client_socket:
                request = (
                    "POST /api/bootstrap HTTP/1.1\r\n"
                    f"Host: 127.0.0.1:{self.server.server_port}\r\n"
                    f"Origin: {self.origin}\r\n"
                    f"X-Dashboard-Token: {self.server.token}\r\n"
                    "Content-Type: application/json\r\n"
                    f"Content-Length: {len(body)}\r\n\r\n{body}"
                )
                client_socket.sendall(request.encode("ascii"))
                client_socket.close()
                with self.assertLogs("penroseparquetry.ui.server", level="WARNING") as logs:
                    DashboardHandler(server_socket, ("127.0.0.1", 0), self.server)
                self.assertIn("Client disconnected", "\n".join(logs.output))

    def test_profile_selection_preview_export_and_reload(self):
        settings = self.post("/api/bootstrap", {})[1]["loaded"]
        self.assertEqual(settings["edge_profile"], "straight")
        settings["tiling_family"] = "P2"
        straight = self.post("/api/preview", settings)
        settings["edge_profile"] = "puzzle"
        status, profiled = self.post("/api/preview", settings)
        self.assertEqual(status, 200, profiled)
        self.assertNotEqual(straight[1]["tiles_bleed_svg"], profiled["tiles_bleed_svg"])
        status, saved = self.post("/api/save-svg", settings)
        self.assertEqual(status, 200, saved)
        path = self.root / "images" / f"{saved['id']}_tiles_bleed.svg"
        self.assertEqual(path.read_text(encoding="utf-8"), profiled["tiles_bleed_svg"])
        exported = self._exported_settings(settings)
        self.assertEqual(exported["edge_profile"], "puzzle")
        settings["edge_profile"] = "invalid"
        self.assertEqual(self.post("/api/preview", settings)[0], 400)

    def test_preview_conversion_and_explicit_saves(self):
        status, bootstrap = self.post("/api/bootstrap", {})
        self.assertEqual(status, 200)
        settings = bootstrap["loaded"]
        self.assertEqual(settings["width"], 120)
        status, image = self.post("/api/preview", settings)
        self.assertEqual(status, 200, image)
        for key in ("svg", "tiles_bleed_svg", "borders_svg"):
            self.assertEqual(ElementTree.fromstring(image[key]).tag, "{http://www.w3.org/2000/svg}svg")
        self.assertLessEqual(image["ngen"], settings["ngen"])
        self.assertFalse((self.root / "images").exists())

        settings["min_tile_edge"] = None
        status, default_image = self.post("/api/preview", settings)
        self.assertEqual(status, 200, default_image)
        self.assertEqual(default_image["requested_edge"], 25.4)
        self.assertTrue(default_image["edge_is_default"])
        settings["min_tile_edge"] = 25

        status, converted = self.post("/api/convert-in", settings)
        self.assertEqual(status, 200, converted)
        self.assertAlmostEqual(converted["settings"]["width"], 120 / 25.4)
        self.assertAlmostEqual(converted["settings"]["borders"][0]["thickness"], 5 / 25.4)

        status, response = self.post("/api/save-svg", settings)
        self.assertEqual(status, 200, response)
        output_id = response["id"]
        self.assertRegex(output_id, r"^[A-Z0-9]{8}$")
        self.assertEqual(
            {path.name for path in (self.root / "images").glob("*.svg")},
            {f"{output_id}_{suffix}.svg" for suffix in ("borders", "tiles_bleed", "combined_preview")},
        )
        self.assertEqual(load_preset(self.root / "images" / f"{output_id}.cfg")["width"], 120)
        for suffix in ("borders", "tiles_bleed", "combined_preview"):
            path = self.root / "images" / f"{output_id}_{suffix}.svg"
            self.assertEqual(ElementTree.parse(path).getroot().tag, "{http://www.w3.org/2000/svg}svg")
            key = "svg" if suffix == "combined_preview" else f"{suffix}_svg"
            self.assertEqual(path.read_text(encoding="utf-8"), image[key])

        settings["width"] = 150
        exported = self._exported_settings(settings)
        self.assertEqual(exported["width"], 150)
        self.assertEqual(exported["borders"][0].color, "#8B4513")

    def test_hashless_colors_load_preview_and_export_without_palette_drift(self):
        self.preset.write_text(
            "[layout]\nshape = \"rectangle\"\nwidth = 120\nheight = 80\n"
            "min_tile_edge = 25\nngen = 2\n"
            "borders = [{ thickness = 5, color = \"8B4513\" }]\n"
            "[p3]\nthick_color = \"abcdef\"\n"
            "[output]\nout_dir = \"images\"\n",
            encoding="utf-8",
        )
        settings = settings_from_preset(self.preset)
        self.assertEqual(settings["thick_color"], "#ABCDEF")
        self.assertEqual(settings["borders"][0]["color"], "#8B4513")
        settings["thin_color"] = "808080"
        status, preview = self.post("/api/preview", settings)
        self.assertEqual(status, 200, preview)
        self.assertIn('fill="#ABCDEF"', preview["svg"])
        self.assertIn('fill="#808080"', preview["svg"])
        self.assertIn('fill="#8B4513"', preview["svg"])
        exported = self._exported_settings(settings)
        self.assertEqual(exported["thick_color"], "#ABCDEF")
        self.assertEqual(exported["thin_color"], "#808080")
        self.assertEqual(exported["borders"][0].color, "#8B4513")

    def test_png_export_saves_only_valid_png_payloads(self):
        def chunk(name, content):
            payload = name + content
            return struct.pack(">I", len(content)) + payload + struct.pack(
                ">I", binascii.crc32(payload) & 0xFFFFFFFF
            )

        png = (
            b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00\x00"))
            + chunk(b"IEND", b"")
        )
        folder = "images ü"
        status, saved = self.post_binary("/api/save-png", png, "image/png", folder=folder)
        self.assertEqual(status, 200, saved)
        self.assertRegex(saved["id"], r"^[A-Z0-9]{8}$")
        self.assertEqual((self.root / folder / f"{saved['id']}.png").read_bytes(), png)
        self.assertEqual(
            self.post_binary("/api/save-png", b"not a PNG", "image/png")[0], 400
        )
        self.assertEqual(
            self.post_binary("/api/save-png", png[:-1], "image/png")[0], 400
        )
        self.assertEqual(
            self.post_binary("/api/save-png", png, "image/png", folder="../outside")[0], 400
        )

    def test_rejects_bad_input_paths_and_cross_origin_requests(self):
        settings = self.post("/api/bootstrap", {})[1]["loaded"]
        self.assertEqual(self.post("/api/preview", settings, origin="http://evil.example")[0], 403)
        self.assertEqual(self.post("/api/preview", settings, token="wrong")[0], 403)
        for folder in ("../outside", str(self.root), "bad\n[layout]", "bad\u2028[layout]"):
            with self.subTest(folder=folder):
                settings["out_dir"] = folder
                self.assertEqual(self.post("/api/save-svg", settings)[0], 400)
                self.assertEqual(
                    self.post("/api/save-preset", {"settings": settings, "filename": "ABCD1234.cfg"})[0], 400
                )
        settings["out_dir"] = "images"
        self.assertEqual(
            self.post("/api/save-preset", {"settings": settings, "filename": "../escape.cfg"})[0], 400
        )
        settings["width"] = -1
        self.assertEqual(self.post("/api/preview", settings)[0], 400)
        self.assertFalse((self.root / "images").exists())

    def test_preset_list_load_and_no_overwrite(self):
        settings = self.post("/api/bootstrap", {})[1]["loaded"]
        self.assertEqual(self.post("/api/list-presets", {"out_dir": "images"})[1]["presets"], [])
        status, suggestion = self.post("/api/suggest-preset", {"out_dir": "images"})
        self.assertEqual(status, 200, suggestion)
        self.assertRegex(suggestion["filename"], r"^[A-Z0-9]{8}\.cfg$")
        self._exported_settings(settings)
        status, listing = self.post("/api/list-presets", {"out_dir": "images"})
        self.assertEqual(status, 200, listing)
        self.assertEqual(listing["presets"], ["ABCD1234-test.cfg"])
        preset_path = self.root / "images" / "ABCD1234-test.cfg"
        preset_text = preset_path.read_text(encoding="utf-8")
        self.assertIn('out_dir = "images"', preset_text)
        preset_path.write_text(
            preset_text.replace('out_dir = "images"', f'out_dir = "{self.root.as_posix()}"'),
            encoding="utf-8",
        )
        status, loaded = self.post(
            "/api/load-preset", {"out_dir": "images", "filename": "ABCD1234-test.cfg"}
        )
        self.assertEqual(status, 200, loaded)
        self.assertEqual(loaded["settings"]["width"], settings["width"])
        self.assertEqual(loaded["settings"]["out_dir"], "images")
        original = preset_path.read_bytes()
        settings["width"] = 150
        self.assertNotEqual(
            self.post("/api/save-preset", {"settings": settings, "filename": "ABCD1234-test.cfg"})[0], 200
        )
        self.assertEqual(preset_path.read_bytes(), original)
        self.assertEqual(
            self.post("/api/load-preset", {"out_dir": "images", "filename": "../preset.cfg"})[0], 400
        )


if __name__ == "__main__":
    unittest.main()
