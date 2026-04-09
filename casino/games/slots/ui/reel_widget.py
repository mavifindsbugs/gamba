from __future__ import annotations

from collections.abc import Mapping

from rich.cells import set_cell_size
from rich.text import Text
from textual.reactive import reactive
from textual.widgets import Static

from casino.games.slots.domain.symbols import SymbolId

SymbolStyleMap = Mapping[str, str]

SYMBOL_STYLES: SymbolStyleMap = {
    "🔔": "bold #f8d878 on #2a190f",
    "🍒": "bold #ff8da1 on #2a1118",
    "🍋": "bold #d7ff6b on #1c2a0f",
    "💎": "bold #84e9ff on #0f1f29",
    "👑": "bold #ffd57f on #2a1a09",
    "B": "bold #f8d878 on #2a190f",
    "C": "bold #ff8da1 on #2a1118",
    "L": "bold #d7ff6b on #1c2a0f",
    "G": "bold #84e9ff on #0f1f29",
    "K": "bold #ffd57f on #2a1a09",
}

WIN_CSS_CLASS: Mapping[SymbolId, str] = {
    SymbolId.BELL: "hit-bell",
    SymbolId.CHERRY: "hit-cherry",
    SymbolId.LEMON: "hit-lemon",
    SymbolId.GEM: "hit-gem",
    SymbolId.CROWN: "hit-crown",
}


class ReelWidget(Static):
    symbols: reactive[tuple[str, ...]] = reactive(("?", "?", "?", "?"))
    line_overlays: reactive[tuple[tuple[str, str, str], ...]] = reactive(
        (("none", " ", " "), ("none", " ", " "), ("none", " ", " "), ("none", " ", " "))
    )
    flash_phase: reactive[bool] = reactive(False)

    def __init__(self, reel_index: int) -> None:
        super().__init__(id=f"reel-{reel_index}", classes="reel")
        self.reel_index = reel_index

    def on_mount(self) -> None:
        self.set_interval(0.4, self._toggle_flash_phase)

    def _toggle_flash_phase(self) -> None:
        self.flash_phase = not self.flash_phase

    def watch_flash_phase(self, flash_phase: bool) -> None:
        self._render_symbols()

    def watch_symbols(self, symbols: tuple[str, ...]) -> None:
        self._render_symbols()

    def watch_line_overlays(self, line_overlays: tuple[tuple[str, str, str], ...]) -> None:
        self._render_symbols()

    def set_line_overlays(self, line_overlays: tuple[tuple[str, str, str], ...]) -> None:
        self.line_overlays = line_overlays

    def _render_symbols(self) -> None:
        render = Text()
        for idx, symbol in enumerate(self.symbols):
            symbol_pair = set_cell_size(f"{symbol} {symbol}", 5)
            base_style = SYMBOL_STYLES.get(symbol, "bold #f9d27d on #24150d")
            border_style = "bold #d6a24f on #060b17"
            state, left_marker, right_marker = (
                self.line_overlays[idx]
                if idx < len(self.line_overlays)
                else ("none", " ", " ")
            )

            if state == "line":
                style = f"{base_style} on #2d2417"
                marker_style = "bold #c7a170 on #2d2417"
            elif state == "win":
                style = f"{base_style} on #5a2b15"
                marker_style = "bold #ffe588 on #5a2b15"
                border_style = "bold #ffd373 on #271308"
            else:
                style = base_style.replace("on #24150d", "on #1a0f09") if self.flash_phase else base_style
                marker_style = border_style

            render.append("╔═══════╗", style=border_style)
            render.append("\n")
            render.append("║", style=border_style)
            render.append(left_marker, style=marker_style)
            render.append(symbol_pair, style=style)
            render.append(right_marker, style=marker_style)
            render.append("║", style=border_style)
            render.append("\n")
            render.append("║", style=border_style)
            render.append(left_marker, style=marker_style)
            render.append(symbol_pair, style=style)
            render.append(right_marker, style=marker_style)
            render.append("║", style=border_style)
            render.append("\n")
            render.append("╚═══════╝", style=border_style)
            if idx < len(self.symbols) - 1:
                render.append("\n")
        self.update(render)

    def apply_win_classes(self, classes: set[str]) -> None:
        for css_class in WIN_CSS_CLASS.values():
            self.remove_class(css_class)
        for css_class in classes:
            self.add_class(css_class)

    def clear_win_classes(self) -> None:
        for css_class in WIN_CSS_CLASS.values():
            self.remove_class(css_class)

    def bump(self) -> None:
        self.add_class("stop-bump")
        self.set_timer(0.18, lambda: self.remove_class("stop-bump"))
