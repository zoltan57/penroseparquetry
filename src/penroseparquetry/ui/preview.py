"""Scheduler-neutral preview requests and last-successful-image state."""

import math
from copy import deepcopy
from dataclasses import dataclass
from typing import Literal

from ..config import PREVIEW_DEBOUNCE_SECONDS
from ..layout import LayoutResult, LayoutSpec, build_layout, render_combined_preview_svg
from .dashboard import DashboardState


@dataclass(eq=False)
class PreviewRequest:
    state: DashboardState
    ready_at: float | None


@dataclass
class PreviewImage:
    spec: LayoutSpec
    layout: LayoutResult
    svg: str


def render_preview(request: PreviewRequest) -> PreviewImage:
    """Run on a worker; propagate failures to the caller."""
    spec = request.state.to_layout_spec()
    layout = build_layout(spec)
    return PreviewImage(spec, layout, render_combined_preview_svg(spec, layout))


class PreviewService:
    """Coordinate requests on one UI thread; the caller owns timers and workers."""

    def __init__(self, debounce_seconds: float = PREVIEW_DEBOUNCE_SECONDS) -> None:
        if not math.isfinite(debounce_seconds) or debounce_seconds < 0:
            raise ValueError("Debounce duration must be finite and non-negative")
        self.debounce_seconds = debounce_seconds
        self.status: Literal["idle", "pending", "running", "error"] = "idle"
        self.last_success: PreviewImage | None = None
        self.error: Exception | None = None
        self._enabled = False
        self._pending: PreviewRequest | None = None
        self._running: PreviewRequest | None = None

    def generate(self, state: DashboardState) -> PreviewRequest:
        self._enabled = True
        request = PreviewRequest(deepcopy(state), None)
        self._pending = None
        self._running = request
        self.error = None
        self.status = "running"
        return request

    def edit(self, state: DashboardState, now: float) -> PreviewRequest | None:
        if not math.isfinite(now):
            raise ValueError("Time must be finite")
        if not self._enabled:
            return None
        request = PreviewRequest(deepcopy(state), now + self.debounce_seconds)
        self._pending = request
        self._running = None
        self.error = None
        self.status = "pending"
        return request

    def start(self, request: PreviewRequest | None, now: float) -> PreviewRequest | None:
        if not math.isfinite(now):
            raise ValueError("Time must be finite")
        if request is None or request is not self._pending:
            return None
        if request.ready_at is None or now < request.ready_at:
            return None
        self._pending = None
        self._running = request
        self.status = "running"
        return request

    def succeed(self, request: PreviewRequest, image: PreviewImage) -> bool:
        if self._running is None or request is not self._running:
            return False
        self._running = None
        self.last_success = image
        self.error = None
        self.status = "idle"
        return True

    def fail(self, request: PreviewRequest, error: Exception) -> bool:
        if self._running is None or request is not self._running:
            return False
        self._running = None
        self.error = error
        self.status = "error"
        return True
