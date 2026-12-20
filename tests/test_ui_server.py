import http.client
import json
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from xml.etree import ElementTree

from penroseparquetry.cli import load_cfg
from penroseparquetry.ui.server import DashboardHandler, DashboardServer
from penroseparquetry.ui.settings import settings_from_config


class DashboardServerTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.config = self.root / "parquetry.cfg"
        self.config.write_text(
            "# Keep this comment\n[layout]\nshape = rectangle\nwidth = 120\nheight = 80\n"
            "min_tile_edge = 25\nngen = 2\n[borders]\nborder_1 = 5:#8B4513\n"
            "[output]\nout_dir = images\nprefix = [shape][width]\n"
            "[other]\ncustom = keep\n",
            encoding="utf-8",
        )
        self.server = DashboardServer(self.root, self.config)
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

    def test_profile_selection_preview_export_and_config_round_trip(self):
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
        path = self.root / "images" / "rectangle120_profiled_puzzle_tiles_bleed.svg"
        self.assertEqual(path.read_text(encoding="utf-8"), profiled["tiles_bleed_svg"])
        self.assertNotIn("edge_profile", load_cfg(self.config))
        status, saved = self.post("/api/save-config", settings)
        self.assertEqual(status, 200, saved)
        self.assertEqual(settings_from_config(self.config)["edge_profile"], "puzzle")
        settings["edge_profile"] = "invalid"
        self.assertEqual(self.post("/api/preview", settings)[0], 400)

    def test_parabolic_intensity_and_mixed_profile_round_trip(self):
        settings = self.post("/api/bootstrap", {})[1]["loaded"]
        self.assertEqual(settings["parabolic_intensity"], 100)
        settings["edge_profile"] = "parabolic"
        settings["parabolic_intensity"] = 50
        status, shallow = self.post("/api/preview", settings)
        self.assertEqual(status, 200, shallow)
        settings["parabolic_intensity"] = -100
        status, deep = self.post("/api/preview", settings)
        self.assertEqual(status, 200, deep)
        self.assertNotEqual(shallow["tiles_bleed_svg"], deep["tiles_bleed_svg"])
        settings["edge_profile"] = "spikes-and-arcs"
        status, mixed = self.post("/api/preview", settings)
        self.assertEqual(status, 200, mixed)
        status, saved = self.post("/api/save-config", settings)
        self.assertEqual(status, 200, saved)
        reloaded = settings_from_config(self.config)
        self.assertEqual(reloaded["edge_profile"], "spikes-and-arcs")
        self.assertEqual(reloaded["parabolic_intensity"], -100)
        settings["parabolic_intensity"] = 226
        self.assertEqual(self.post("/api/preview", settings)[0], 400)

    def test_preview_conversion_and_explicit_saves(self):
        status, bootstrap = self.post("/api/bootstrap", {})
        self.assertEqual(status, 200)
        settings = bootstrap["loaded"]
        self.assertEqual(settings["width"], 120)
        before = self.config.read_text(encoding="utf-8")
        status, image = self.post("/api/preview", settings)
        self.assertEqual(status, 200, image)
        for key in ("svg", "tiles_bleed_svg", "borders_svg"):
            self.assertEqual(ElementTree.fromstring(image[key]).tag, "{http://www.w3.org/2000/svg}svg")
        self.assertLessEqual(image["ngen"], settings["ngen"])
        self.assertEqual(self.config.read_text(encoding="utf-8"), before)
        self.assertFalse((self.root / "images").exists())

        settings["min_tile_edge"] = None
        status, default_image = self.post("/api/preview", settings)
        self.assertEqual(status, 200, default_image)
        self.assertEqual(default_image["requested_edge"], 25)
        self.assertTrue(default_image["edge_is_default"])
        settings["min_tile_edge"] = 25

        status, converted = self.post("/api/convert-in", settings)
        self.assertEqual(status, 200, converted)
        self.assertAlmostEqual(converted["settings"]["width"], 120 / 25.4)
        self.assertAlmostEqual(converted["settings"]["borders"][0]["thickness"], 5 / 25.4)

        status, response = self.post("/api/save-svg", settings)
        self.assertEqual(status, 200, response)
        self.assertEqual(
            {path.name for path in (self.root / "images").glob("*.svg")},
            {f"rectangle120_{suffix}.svg" for suffix in ("borders", "tiles_bleed", "combined_preview")},
        )
        for suffix in ("borders", "tiles_bleed", "combined_preview"):
            path = self.root / "images" / f"rectangle120_{suffix}.svg"
            self.assertEqual(ElementTree.parse(path).getroot().tag, "{http://www.w3.org/2000/svg}svg")
            key = "svg" if suffix == "combined_preview" else f"{suffix}_svg"
            self.assertEqual(path.read_text(encoding="utf-8"), image[key])
        self.assertEqual(self.config.read_text(encoding="utf-8"), before)

        settings["width"] = 150
        status, response = self.post("/api/save-config", settings)
        self.assertEqual(status, 200, response)
        saved = self.config.read_text(encoding="utf-8")
        self.assertIn("# Keep this comment", saved)
        self.assertIn("custom = keep", saved)
        self.assertEqual(load_cfg(self.config)["width"], 150)
        self.assertEqual(load_cfg(self.config)["borders"][0].color, "#8B4513")

    def test_circle_config_has_usable_height_when_disabled_height_is_invalid(self):
        settings = self.post("/api/bootstrap", {})[1]["loaded"]
        settings.update(shape="circle", height=0)
        status, response = self.post("/api/save-config", settings)
        self.assertEqual(status, 200, response)
        self.assertEqual(load_cfg(self.config)["height"], settings["width"])

    def test_hashless_colors_load_preview_and_save_without_changing_palette(self):
        config = self.config.read_text(encoding="utf-8").replace("#8B4513", "8B4513")
        self.config.write_text(config + "\n[p3]\nthick_color = abcdef\n", encoding="utf-8")
        settings = settings_from_config(self.config)
        self.assertEqual(settings["thick_color"], "#abcdef")
        self.assertEqual(settings["borders"][0]["color"], "#8B4513")
        settings["thin_color"] = "808080"
        status, preview = self.post("/api/preview", settings)
        self.assertEqual(status, 200, preview)
        self.assertIn('fill="#99CCFF"', preview["svg"])
        self.assertIn('fill="#999999"', preview["svg"])
        status, response = self.post("/api/save-config", settings)
        self.assertEqual(status, 200, response)
        saved = load_cfg(self.config)
        self.assertEqual(saved["thick_color"], "#abcdef")
        self.assertEqual(saved["thin_color"], "#808080")
        self.assertEqual(saved["borders"][0].color, "#8B4513")

    def test_p3_sun_highlight_round_trip(self):
        settings = self.post("/api/bootstrap", {})[1]["loaded"]
        settings["tiling_family"] = "P3"
        settings["seed"] = "star"
        settings["width"] = 160
        settings["height"] = 140
        settings["ngen"] = 4
        settings["borders"] = []
        settings["p3_sun_highlight"] = True
        settings["sun_white_color"] = "#FFCC00"
        settings["sun_black_color"] = "#CC3333"
        status, preview = self.post("/api/preview", settings)
        self.assertEqual(status, 200, preview)
        self.assertIn('fill="#FFCC00"', preview["svg"])
        self.assertIn('fill="#CC3333"', preview["svg"])
        status, response = self.post("/api/save-config", settings)
        self.assertEqual(status, 200, response)
        saved = load_cfg(self.config)
        self.assertTrue(saved["p3_sun_highlight"])
        self.assertEqual(saved["sun_white_color"], "#FFCC00")
        self.assertEqual(saved["sun_black_color"], "#CC3333")

    def test_p3_color_rules_preview_export_and_config(self):
        settings = self.post("/api/bootstrap", {})[1]["loaded"]
        settings.update(
            tiling_family="P3", seed="star", width=160, height=140, ngen=4, borders=[],
            p3_sun_highlight=True, p3_orientation_highlight=True, p3_vertex_highlight=True,
            p3_color_priority="orientation,sun,vertex", orientation_1_color="#00FF00",
        )
        status, orientation = self.post("/api/preview", settings)
        self.assertEqual(status, 200, orientation)
        self.assertIn('fill="#00FF00"', orientation["svg"])
        settings["p3_color_priority"] = "sun,vertex,orientation"
        status, combined = self.post("/api/preview", settings)
        self.assertEqual(status, 200, combined)
        self.assertNotEqual(orientation["tiles_bleed_svg"], combined["tiles_bleed_svg"])
        status, exported = self.post("/api/save-svg", settings)
        self.assertEqual(status, 200, exported)
        self.assertEqual(
            (self.root / "images" / "rectangle160_tiles_bleed.svg").read_text(encoding="utf-8"),
            combined["tiles_bleed_svg"],
        )
        status, converted = self.post("/api/convert-in", settings)
        self.assertEqual(status, 200, converted)
        self.assertEqual(converted["settings"]["p3_color_priority"], settings["p3_color_priority"])
        self.assertEqual(converted["settings"]["orientation_1_color"], "#00FF00")
        status, saved = self.post("/api/save-config", settings)
        self.assertEqual(status, 200, saved)
        reloaded = settings_from_config(self.config)
        for key in ("p3_orientation_highlight", "p3_vertex_highlight", "p3_color_priority", "orientation_1_color"):
            self.assertEqual(reloaded[key], settings[key])
        settings["p3_color_priority"] = "sun,sun,vertex"
        self.assertEqual(self.post("/api/preview", settings)[0], 400)
        self.assertEqual(self.post("/api/save-config", settings)[0], 400)

    def test_rejects_bad_input_paths_and_cross_origin_requests(self):
        settings = self.post("/api/bootstrap", {})[1]["loaded"]
        self.assertEqual(self.post("/api/preview", settings, origin="http://evil.example")[0], 403)
        self.assertEqual(self.post("/api/preview", settings, token="wrong")[0], 403)
        for folder in ("../outside", str(self.root), "bad\n[layout]", "bad\u2028[layout]"):
            with self.subTest(folder=folder):
                settings["out_dir"] = folder
                self.assertEqual(self.post("/api/save-svg", settings)[0], 400)
                self.assertEqual(self.post("/api/save-config", settings)[0], 400)
        settings["out_dir"] = "images"
        settings["prefix"] = "../escape"
        self.assertEqual(self.post("/api/save-svg", settings)[0], 400)
        settings["prefix"] = "safe"
        settings["width"] = -1
        self.assertEqual(self.post("/api/preview", settings)[0], 400)
        self.assertFalse((self.root / "images").exists())


if __name__ == "__main__":
    unittest.main()
