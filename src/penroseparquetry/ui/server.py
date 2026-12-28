"""Loopback-only HTTP boundary for the local dashboard."""

import argparse
import base64
import json
import logging
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from .. import config as defaults
from ..settings import (
    default_settings,
    layout_spec_from_settings,
)
from ..output import save_design, save_png, save_preset, suggest_output_id, validate_output_id
from ..layout import (
    render_borders_svg,
    render_tiles_bleed_svg,
    resolve_min_tile_edge,
)
from .dashboard import DashboardState
from .preview import PreviewRequest, render_preview
from .settings import output_directory, parse_settings, settings_from_preset, settings_from_spec

_LOG = logging.getLogger(__name__)
_ASSETS = Path(__file__).parent / "assets"
_MAX_BODY = defaults.DASHBOARD_MAX_BODY_BYTES


class DashboardServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, root: Path, preset: Path | None, port: int = defaults.DASHBOARD_PORT):
        self.root = root.resolve()
        self.preset = preset
        default_values = default_settings()
        self.defaults = settings_from_spec(layout_spec_from_settings(default_values), default_values)
        self.loaded = settings_from_preset(self.preset)
        self.token = secrets.token_urlsafe(32)
        self.current_output_id: str | None = None
        self.generation_lock = threading.Lock()
        super().__init__((defaults.DASHBOARD_HOST, port), DashboardHandler)


class DashboardHandler(BaseHTTPRequestHandler):
    server: DashboardServer

    def log_message(self, format: str, *args: object) -> None:
        _LOG.info("%s", format % args)

    def _respond(self, status: int, payload: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' blob:; object-src 'none'; frame-ancestors 'none'",
        )
        try:
            self.end_headers()
            self.wfile.write(payload)
        except ConnectionError as exc:
            self.close_connection = True
            _LOG.warning("Client disconnected while sending response to %s %s: %s",
                         self.command, self.path, exc)

    def _json(self, status: int, data: object) -> None:
        self._respond(status, json.dumps(data, allow_nan=False).encode("utf-8"), "application/json")

    def _host_allowed(self) -> bool:
        return self.headers.get("Host") == f"{defaults.DASHBOARD_HOST}:{self.server.server_port}"

    def _authorized(self) -> bool:
        return (
            self._host_allowed()
            and secrets.compare_digest(self.headers.get("X-Dashboard-Token", ""), self.server.token)
            and self.headers.get("Origin") == f"http://{defaults.DASHBOARD_HOST}:{self.server.server_port}"
        )

    def do_GET(self) -> None:
        if not self._host_allowed():
            self._json(403, {"error": "Request denied"})
            return
        assets = {"/": ("index.html", "text/html; charset=utf-8"),
                  "/app.js": ("app.js", "text/javascript; charset=utf-8"),
                  "/style.css": ("style.css", "text/css; charset=utf-8")}
        if self.path in assets:
            name, content_type = assets[self.path]
            payload = (_ASSETS / name).read_bytes()
            if self.path == "/":
                payload = payload.replace(b"__DASHBOARD_TOKEN__", self.server.token.encode("ascii"))
            self._respond(200, payload, content_type)
        else:
            self._json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        if not self._authorized():
            self._json(403, {"error": "Request denied"})
            return
        if self.path == "/api/save-png":
            if self.headers.get_content_type() != "image/png":
                self._json(415, {"error": "Expected PNG image"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > defaults.DASHBOARD_MAX_PNG_BYTES:
                    raise ValueError("Invalid PNG size")
                try:
                    folder_name = base64.b64decode(
                        self.headers.get("X-Output-Directory-Base64", ""), validate=True
                    ).decode("utf-8")
                except (ValueError, UnicodeDecodeError) as exc:
                    raise ValueError("Invalid output folder encoding") from exc
                folder = output_directory(self.server.root, folder_name)
                output_id_header = self.headers.get("X-Output-Id", "")
                output_id = validate_output_id(output_id_header) if output_id_header else None
                data = self.rfile.read(length)
                if len(data) != length:
                    raise ValueError("Incomplete PNG image")
                output_id = save_png(folder, data, output_id=output_id)
                self._json(200, {"id": output_id, "message": f"Saved PNG {output_id}.png"})
            except ValueError as exc:
                self._json(400, {"error": f"Validation: {exc}"})
            except OSError:
                _LOG.exception("Dashboard PNG save failed")
                self._json(500, {"error": "Processing: PNG save failed; check the application log"})
            return
        if self.headers.get_content_type() != "application/json":
            self._json(415, {"error": "Expected JSON"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > _MAX_BODY:
                raise ValueError("Invalid request size")
            data = json.loads(self.rfile.read(length))
            result = self._dispatch(data)
            self._json(200, result)
        except (ValueError, json.JSONDecodeError) as exc:
            self._json(400, {"error": f"Validation: {exc}"})
        except OSError:
            _LOG.exception("Dashboard file operation failed")
            self._json(500, {"error": "Processing: file operation failed; check the application log"})
        except Exception:
            _LOG.exception("Unexpected dashboard failure")
            self._json(500, {"error": "Internal: operation failed; check the application log"})

    def _dispatch(self, data: object) -> dict[str, Any]:
        if self.path == "/api/bootstrap":
            return {
                "loaded": self.server.loaded, "defaults": self.server.defaults,
                "ui_config": {
                    "preview_view": defaults.DEFAULT_PREVIEW_VIEW,
                    "max_borders": defaults.MAX_BORDERS,
                    "border_width": defaults.DEFAULT_BORDER_WIDTH,
                    "border_color": defaults.DEFAULT_BORDER_COLOR,
                    "debounce_ms": defaults.PREVIEW_DEBOUNCE_SECONDS * 1000,
                    "zoom_in": defaults.PREVIEW_ZOOM_IN_FACTOR,
                    "zoom_out": defaults.PREVIEW_ZOOM_OUT_FACTOR,
                    "intensity_min": defaults.MIN_PARABOLIC_INTENSITY,
                    "intensity_max": defaults.MAX_PARABOLIC_INTENSITY,
                    "apex_min": defaults.MIN_PARABOLIC_APEX,
                    "apex_max": defaults.MAX_PARABOLIC_APEX,
                },
            }
        if self.path == "/api/suggest-preset":
            if not isinstance(data, dict) or not isinstance(data.get("out_dir"), str):
                raise ValueError("Output folder must be text")
            folder = output_directory(self.server.root, data["out_dir"])
            return {"filename": f"{suggest_output_id(folder)}.cfg"}
        if self.path in ("/api/list-presets", "/api/load-preset"):
            if not isinstance(data, dict) or not isinstance(data.get("out_dir"), str):
                raise ValueError("Output folder must be text")
            folder = output_directory(self.server.root, data["out_dir"])
            if self.path == "/api/list-presets":
                if not folder.exists():
                    return {"presets": []}
                return {"presets": sorted(
                    (path.name for path in folder.iterdir()
                     if path.suffix.lower() == ".cfg" and path.is_file() and not path.is_symlink()),
                    key=str.casefold,
                )}
            filename = data.get("filename")
            if (not isinstance(filename, str) or not filename or "/" in filename or "\\" in filename
                    or filename in (".", "..") or Path(filename).suffix.lower() != ".cfg"):
                raise ValueError("Invalid preset filename")
            path = folder / filename
            if path.is_symlink() or not path.is_file():
                raise ValueError("Preset not found")
            settings = settings_from_preset(path, data["out_dir"])
            return {"settings": settings}
        if self.path == "/api/save-preset":
            if not isinstance(data, dict) or not isinstance(data.get("filename"), str):
                raise ValueError("Preset filename must be text")
            filename = data["filename"].strip()
            values, spec = parse_settings(data.get("settings"))
            folder = output_directory(self.server.root, values["out_dir"])
            save_preset(folder, filename, values, DashboardState(spec).to_layout_spec())
            return {"filename": filename}
        values, spec = parse_settings(data)
        if self.path == "/api/convert-mm" or self.path == "/api/convert-in":
            units = "mm" if self.path.endswith("-mm") else "in"
            converted = DashboardState(spec).with_units(units)
            return {"settings": settings_from_spec(converted.spec, values)}
        if self.path == "/api/preview":
            with self.server.generation_lock:
                image = render_preview(PreviewRequest(DashboardState(spec), None))
                tiles_svg = render_tiles_bleed_svg(image.spec, image.layout)
                borders_svg = render_borders_svg(image.spec, image.layout)
                folder = output_directory(self.server.root, values["out_dir"])
                self.server.current_output_id = suggest_output_id(folder)
            return {
                "svg": image.svg, "tiles_bleed_svg": tiles_svg, "borders_svg": borders_svg,
                "edge": image.layout.effective_tile_edge,
                "ngen": image.layout.effective_ngen, "units": image.spec.units,
                "requested_edge": resolve_min_tile_edge(image.spec),
                "edge_is_default": values["min_tile_edge"] is None,
                "requested_ngen": image.spec.ngen,
                "output_id": self.server.current_output_id,
            }
        if self.path == "/api/save-svg":
            folder = output_directory(self.server.root, values["out_dir"])
            requested_id = (
                validate_output_id(data["output_id"])
                if isinstance(data, dict) and isinstance(data.get("output_id"), str)
                else self.server.current_output_id
            )
            with self.server.generation_lock:
                image = render_preview(PreviewRequest(DashboardState(spec), None))
                output_id = save_design(folder, values, image.spec, image.layout, output_id=requested_id)
            return {"id": output_id, "message": f"Saved three SVGs and {output_id}.cfg"}
        raise ValueError("Unknown request")


def main() -> None:
    parser = argparse.ArgumentParser(description="Open the local Penrose dashboard")
    parser.add_argument("--port", type=int, default=defaults.DASHBOARD_PORT, help="Loopback port (default: automatic)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    try:
        server = DashboardServer(Path.cwd(), None, args.port)
    except (ValueError, argparse.ArgumentTypeError) as exc:
        _LOG.error("Validation: could not start dashboard: %s", exc)
        raise SystemExit(1) from exc
    except OSError as exc:
        _LOG.exception("Could not read dashboard configuration or start server")
        raise SystemExit(1) from exc
    url = f"http://{defaults.DASHBOARD_HOST}:{server.server_port}/"
    print(f"Dashboard: {url}", flush=True)
    webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
