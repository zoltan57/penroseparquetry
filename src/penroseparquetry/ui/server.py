"""Loopback-only HTTP boundary for the local dashboard."""

import argparse
import configparser
import json
import logging
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from ..cli import (
    default_settings, layout_spec_from_settings, resolve_filename_prefix, resolve_output_prefix,
)
from ..layout import (
    render_borders_svg,
    render_tiles_bleed_svg,
    resolve_min_tile_edge,
)
from .dashboard import DashboardState
from .preview import PreviewRequest, render_preview
from .settings import output_directory, parse_settings, save_config, settings_from_config, settings_from_spec

_LOG = logging.getLogger(__name__)
_ASSETS = Path(__file__).parent / "assets"
_MAX_BODY = 128 * 1024


class DashboardServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, root: Path, config: Path | None, port: int = 0):
        self.root = root.resolve()
        self.config = config if config is not None else self.root / "parquetry.cfg"
        defaults = default_settings()
        self.defaults = settings_from_spec(layout_spec_from_settings(defaults), defaults)
        self.loaded = (
            settings_from_config(self.config)
            if config is not None or self.config.exists() else self.defaults
        )
        self.token = secrets.token_urlsafe(32)
        self.generation_lock = threading.Lock()
        super().__init__(("127.0.0.1", port), DashboardHandler)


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
        self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; frame-ancestors 'none'")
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
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def _authorized(self) -> bool:
        return (
            self._host_allowed()
            and secrets.compare_digest(self.headers.get("X-Dashboard-Token", ""), self.server.token)
            and self.headers.get("Origin") == f"http://127.0.0.1:{self.server.server_port}"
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
            return {"loaded": self.server.loaded, "defaults": self.server.defaults}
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
            return {
                "svg": image.svg, "tiles_bleed_svg": tiles_svg, "borders_svg": borders_svg,
                "edge": image.layout.effective_tile_edge,
                "ngen": image.layout.effective_ngen, "units": image.spec.units,
                "requested_edge": resolve_min_tile_edge(image.spec),
                "edge_is_default": image.spec.min_tile_edge is None,
                "requested_ngen": image.spec.ngen,
            }
        if self.path == "/api/save-config":
            output_directory(self.server.root, values["out_dir"])
            resolve_filename_prefix(values["prefix"], values, spec)
            save_config(self.server.config, values, spec)
            return {"message": "Settings saved"}
        if self.path == "/api/save-svg":
            folder = output_directory(self.server.root, values["out_dir"])
            prefix = resolve_output_prefix(values["prefix"], values, spec)
            with self.server.generation_lock:
                image = render_preview(PreviewRequest(DashboardState(spec), None))
                svgs = {
                    "borders": render_borders_svg(image.spec, image.layout),
                    "tiles_bleed": render_tiles_bleed_svg(image.spec, image.layout),
                    "combined_preview": image.svg,
                }
            folder.mkdir(parents=True, exist_ok=True)
            for suffix, svg in svgs.items():
                (folder / f"{prefix}_{suffix}.svg").write_text(svg, encoding="utf-8")
            return {"message": "Saved all three SVGs"}
        raise ValueError("Unknown request")


def main() -> None:
    parser = argparse.ArgumentParser(description="Open the local Penrose dashboard")
    parser.add_argument("--config", type=Path, help="Configuration file (default: ./parquetry.cfg)")
    parser.add_argument("--port", type=int, default=0, help="Loopback port (default: automatic)")
    parser.add_argument("--no-browser", action="store_true", help="Print the URL without opening a browser")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    try:
        server = DashboardServer(Path.cwd(), args.config, args.port)
    except (ValueError, argparse.ArgumentTypeError) as exc:
        _LOG.error("Validation: could not start dashboard: %s", exc)
        raise SystemExit(1) from exc
    except (OSError, configparser.Error) as exc:
        _LOG.exception("Could not read dashboard configuration or start server")
        raise SystemExit(1) from exc
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"Dashboard: {url}", flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
