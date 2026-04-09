from __future__ import annotations

from collections.abc import Mapping

from rich.text import Text
from textual.reactive import reactive
from textual.widgets import Static

from casino.games.slots.domain.symbols import SymbolId

SymbolStyleMap = Mapping[str, str]

SYMBOL_STYLES: SymbolStyleMap = {
    "🔔": "bold #f8d878 on #2a190f",
    "🍒": "bold #ff8da1 on #2a1118",
    "🍋": "bold #ffe17c on #29210e",
    "💎": "bold #84e9ff on #0f1f29",
    "👑": "bold #ffd57f on #2a1a09",
    "B": "bold #f8d878 on #2a190f",
    "C": "bold #ff8da1 on #2a1118",
    "L": "bold #ffe17c on #29210e",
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

    def __init__(self, reel_index: int) -> None:
        super().__init__(id=f"reel-{reel_index}", classes="reel")
        self.reel_index = reel_index

    def watch_symbols(self, symbols: tuple[str, ...]) -> None:
        render = Text()
        for idx, symbol in enumerate(symbols):
            style = SYMBOL_STYLES.get(symbol, "bold #f9d27d on #24150d")
            render.append(f"  {symbol}  ", style=style)
            if idx < len(symbols) - 1:
                render.append("\n\n")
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
