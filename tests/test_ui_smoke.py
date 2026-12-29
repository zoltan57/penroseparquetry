import http.client
import json
import tempfile
import threading
from pathlib import Path
import re
from xml.etree import ElementTree

from penroseparquetry.settings import load_preset
from penroseparquetry.ui.server import DashboardServer


SVG = "{http://www.w3.org/2000/svg}"


def _start_server() -> tuple[DashboardServer, threading.Thread, Path]:
    temp = tempfile.TemporaryDirectory()
    root = Path(temp.name)
    preset = root / "preset.cfg"
    preset.write_text(
        "[layout]\nshape = \"rectangle\"\nwidth = 120\nheight = 80\n"
        "min_tile_edge = 25\nngen = 2\n"
        "borders = [{ thickness = 5, color = \"#8B4513\" }]\n"
        "[output]\nout_dir = \"images\"\n",
        encoding="utf-8",
    )
    server = DashboardServer(root, preset)
    server._tempdir = temp
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    return server, thread, preset


def _stop_server(server: DashboardServer, thread: threading.Thread) -> None:
    server.shutdown()
    thread.join()
    server.server_close()
    server._tempdir.cleanup()


def _post(server: DashboardServer, endpoint: str, data: object) -> tuple[int, dict]:
    conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=30)
    origin = f"http://127.0.0.1:{server.server_port}"
    try:
        conn.request(
            "POST",
            endpoint,
            body=json.dumps(data),
            headers={
                "Content-Type": "application/json",
                "Origin": origin,
                "X-Dashboard-Token": server.token,
            },
        )
        response = conn.getresponse()
        return response.status, json.loads(response.read())
    finally:
        conn.close()


def test_ui_index_route_returns_200():
    server, thread, _ = _start_server()
    conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=30)
    try:
        conn.request("GET", "/", headers={"Host": f"127.0.0.1:{server.server_port}"})
        response = conn.getresponse()
        body = response.read().decode("utf-8")
        assert response.status == 200
        assert "<!doctype html>" in body.lower()
    finally:
        conn.close()
        _stop_server(server, thread)


def test_ui_invalid_requests_return_4xx_not_500():
    server, thread, _ = _start_server()
    try:
        status, payload = _post(server, "/api/load-preset", {"out_dir": "images", "filename": "missing.cfg"})
        assert 400 <= status < 500
        assert "Traceback" not in payload.get("error", "")

        status, payload = _post(server, "/api/save-svg", {"out_dir": "../outside"})
        assert 400 <= status < 500
        assert "Traceback" not in payload.get("error", "")

        status, bootstrap = _post(server, "/api/bootstrap", {})
        assert status == 200
        settings = bootstrap["loaded"]
        for overrides, message in (
            ({"shape": 1}, "shape must be text"),
            ({"thick_color": "invalid"}, "Colors must be six-digit hex values"),
            ({"p3_sun_highlight": 1}, "p3_sun_highlight must be true or false"),
            ({"width": True}, "width must be a number"),
            ({"min_tile_edge": True}, "Minimum tile edge must be a number"),
            ({"ngen": True}, "Generations must be a non-negative integer"),
            ({"borders": [{"thickness": True, "color": "#123456"}]}, "Invalid border"),
            ({"out_dir": "bad\nfolder"}, "out_dir cannot contain line breaks"),
        ):
            status, payload = _post(server, "/api/preview", {**settings, **overrides})
            assert status == 400
            assert message in payload["error"]
    finally:
        _stop_server(server, thread)


def test_ui_preview_exercises_pipeline_and_returns_svg_payloads():
    server, thread, _ = _start_server()
    try:
        status, bootstrap = _post(server, "/api/bootstrap", {})
        assert status == 200
        settings = bootstrap["loaded"]
        settings["tiling_family"] = "P1"
        status, payload = _post(server, "/api/preview", settings)
        assert status == 200
        assert re.fullmatch(r"[A-Z0-9]{8}", payload["output_id"])
        assert payload["ngen"] >= 0
        assert payload["requested_ngen"] >= payload["ngen"]
        for key in ("svg", "tiles_bleed_svg", "borders_svg"):
            assert ElementTree.fromstring(payload[key]).tag == f"{SVG}svg"
    finally:
        _stop_server(server, thread)


def test_ui_save_preset_serializes_without_mutating_source_preset():
    server, thread, source_preset = _start_server()
    try:
        source_before = source_preset.read_bytes()
        status, bootstrap = _post(server, "/api/bootstrap", {})
        assert status == 200
        settings = bootstrap["loaded"]
        preview_status, preview = _post(server, "/api/preview", settings)
        assert preview_status == 200
        output_id = preview["output_id"]
        assert re.fullmatch(r"[A-Z0-9]{8}", output_id)

        svg_status, svg_payload = _post(server, "/api/save-svg", {**settings, "output_id": output_id})
        assert svg_status == 200
        assert svg_payload["id"] == output_id

        settings["width"] = 150
        filename = f"{output_id}_p1_circle.cfg"
        status, payload = _post(
            server,
            "/api/save-preset",
            {"settings": settings, "filename": filename},
        )
        assert status == 200
        assert payload["filename"] == filename
        exported = load_preset(source_preset.parent / "images" / payload["filename"])
        assert exported["width"] == 150
        assert source_preset.read_bytes() == source_before
    finally:
        _stop_server(server, thread)
