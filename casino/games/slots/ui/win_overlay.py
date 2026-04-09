from __future__ import annotations

import contextlib
from typing import Protocol

from rich.console import RenderableType
from textual.widgets import Static


class _Stoppable(Protocol):
    def stop(self) -> None: ...


class WinOverlay(Static):
    DEFAULT_CSS = ""

    def __init__(self) -> None:
        super().__init__("", id="win-overlay", classes="hidden")
        self._timer: _Stoppable | None = None

    def show(
        self,
        message: RenderableType,
        *,
        big: bool = False,
        blink: bool = True,
    ) -> None:
        self._cancel_timer()
        self.update(message)
        self.remove_class("hidden", "win-flash", "big-win", "blink-on")

        if big:
            self.add_class("big-win")
            if blink:
                self._start_blink(
                    ticks=14, interval=0.14, extra_classes=["big-win-frame", "big-win-title"]
                )
            else:
                self._start_hide_timer(ticks=14, interval=0.14, extra_classes=["big-win-frame", "big-win-title"])
        else:
            self.add_class("win-flash")
            if blink:
                self._start_blink(ticks=8, interval=0.18)
            else:
                self._start_hide_timer(ticks=12, interval=0.18)

    def _start_blink(
        self,
        ticks: int,
        interval: float,
        extra_classes: list[str] | None = None,
    ) -> None:
        count = 0

        def blink() -> None:
            nonlocal count
            count += 1
            self.toggle_class("blink-on")
            if count >= ticks:
                self._dismiss(extra_classes or [])

        self._timer = self.set_interval(interval, blink)

    def _start_hide_timer(
        self,
        ticks: int,
        interval: float,
        extra_classes: list[str] | None = None,
    ) -> None:
        count = 0

        def hide() -> None:
            nonlocal count
            count += 1
            if count >= ticks:
                self._dismiss(extra_classes or [])

        self._timer = self.set_interval(interval, hide)

    def _dismiss(self, extra_classes: list[str]) -> None:
        self._cancel_timer()
        self.add_class("hidden")
        self.remove_class("blink-on", "win-flash", "big-win")

        screen = self.screen
        for css_class in extra_classes:
            with contextlib.suppress(Exception):
                screen.query_one(f".{css_class}").remove_class(css_class)

    def _cancel_timer(self) -> None:
        if self._timer is not None:
            self._timer.stop()
            self._timer = None
