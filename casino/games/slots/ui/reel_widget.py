from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

from rich.cells import set_cell_size
from rich.text import Text
from textual.reactive import reactive
from textual.widgets import Static

from casino.games.slots.domain.symbols import SymbolId

SymbolStyleMap = Mapping[str, str]
BonusLabel = tuple[str, str] | None
WILD_GLYPHS = {"🃏", "W"}
BOOK_GLYPHS = {"📖", "P"}

SYMBOL_STYLES: SymbolStyleMap = {
    "📖": "bold #ffe5a6 on #2b1c0f",
    "🔔": "bold #f8d878 on #2a190f",
    "🍒": "bold #ff8da1 on #2a1118",
    "🍋": "bold #d7ff6b on #1c2a0f",
    "💎": "bold #84e9ff on #0f1f29",
    "👑": "bold #ffd57f on #2a1a09",
    "🪲": "bold #a7f5a1 on #0f2a1b",
    "🗺": "bold #9dd8ff on #102230",
    "💍": "bold #d5f5ff on #112130",
    "🗿": "bold #d3d3d3 on #1e1e24",
    "🔥": "bold #ffb37a on #2b130b",
    "P": "bold #ffe5a6 on #2b1c0f",
    "B": "bold #f8d878 on #2a190f",
    "C": "bold #ff8da1 on #2a1118",
    "L": "bold #d7ff6b on #1c2a0f",
    "G": "bold #84e9ff on #0f1f29",
    "K": "bold #ffd57f on #2a1a09",
    "A": "bold #a7f5a1 on #0f2a1b",
    "M": "bold #9dd8ff on #102230",
    "I": "bold #d5f5ff on #112130",
    "U": "bold #d3d3d3 on #1e1e24",
    "T": "bold #ffb37a on #2b130b",
    "🍀": "bold #adff8f on #103315",
    "💰": "bold #ffe588 on #2f240a",
    "🌈": "bold #a4e9ff on #1b1530",
    "⭐": "bold #ffd37a on #302109",
    "🎩": "bold #dedcf0 on #1e1a2f",
    "🃏": "bold #ff9f9f on #2c1010",
    "V": "bold #adff8f on #103315",
    "O": "bold #ffe588 on #2f240a",
    "R": "bold #a4e9ff on #1b1530",
    "S": "bold #ffd37a on #302109",
    "H": "bold #dedcf0 on #1e1a2f",
    "W": "bold #ff9f9f on #2c1010",
}

WIN_CSS_CLASS: Mapping[SymbolId, str] = {
    SymbolId.BOOK: "hit-book",
    SymbolId.BELL: "hit-bell",
    SymbolId.CHERRY: "hit-cherry",
    SymbolId.LEMON: "hit-lemon",
    SymbolId.GEM: "hit-gem",
    SymbolId.CROWN: "hit-crown",
    SymbolId.SCARAB: "hit-scarab",
    SymbolId.MAP: "hit-map",
    SymbolId.RING: "hit-ring",
    SymbolId.STATUE: "hit-statue",
    SymbolId.TORCH: "hit-torch",
    SymbolId.CLOVER: "hit-clover",
    SymbolId.COIN: "hit-coin",
    SymbolId.RAINBOW: "hit-rainbow",
    SymbolId.SHAMROCK: "hit-shamrock",
    SymbolId.HAT: "hit-hat",
    SymbolId.WILD: "hit-wild",
}

WIN_WIDGET_STYLES: Mapping[str, tuple[str, str]] = {
    "hit-book": ("#ffe5a6", "#3b260d"),
    "hit-bell": ("#ffe08a", "#3d2712"),
    "hit-cherry": ("#ff8094", "#3a1318"),
    "hit-lemon": ("#ffe17c", "#3d2c0f"),
    "hit-gem": ("#80dfff", "#122f3d"),
    "hit-crown": ("#ffcd73", "#3c250c"),
    "hit-scarab": ("#9af2a0", "#12301a"),
    "hit-map": ("#8fd8ff", "#122a38"),
    "hit-ring": ("#bdeeff", "#142a35"),
    "hit-statue": ("#d8d8d8", "#2a2a2f"),
    "hit-torch": ("#ffb178", "#3d170b"),
    "hit-clover": ("#8fe47a", "#102d14"),
    "hit-coin": ("#ffe588", "#3b2d0e"),
    "hit-rainbow": ("#8fdfff", "#1b1534"),
    "hit-shamrock": ("#ffd373", "#36240d"),
    "hit-hat": ("#c8c4f4", "#231d34"),
    "hit-wild": ("#fff0a6", "#55111e"),
}

BUMP_WIDGET_STYLE = ("#ffd373", "#17181d")


class _Stoppable(Protocol):
    def stop(self) -> None: ...


class ReelWidget(Static):
    symbols: reactive[tuple[str, ...]] = reactive(("?", "?", "?", "?"))
    bonus_labels: reactive[tuple[BonusLabel, ...]] = reactive((None, None, None, None))
    line_overlays: reactive[tuple[tuple[str, str, str], ...]] = reactive(
        (("none", " ", " "), ("none", " ", " "), ("none", " ", " "), ("none", " ", " "))
    )
    flash_phase: reactive[bool] = reactive(False)

    def __init__(self, reel_index: int) -> None:
        super().__init__(id=f"reel-{reel_index}", classes="reel")
        self.reel_index = reel_index
        self._base_border_color = "#b7823a"
        self._base_background = "#060b17"
        self._highlight_class: str | None = None
        self._bump_active = False
        self._bump_timer: _Stoppable | None = None
        self._sync_widget_style()

    def on_mount(self) -> None:
        self.set_interval(0.4, self._toggle_flash_phase)

    def _toggle_flash_phase(self) -> None:
        self.flash_phase = not self.flash_phase

    def watch_flash_phase(self, flash_phase: bool) -> None:
        self._render_symbols()

    def watch_symbols(self, symbols: tuple[str, ...]) -> None:
        self._render_symbols()

    def watch_bonus_labels(self, bonus_labels: tuple[BonusLabel, ...]) -> None:
        self._render_symbols()

    def watch_line_overlays(self, line_overlays: tuple[tuple[str, str, str], ...]) -> None:
        self._render_symbols()

    def set_line_overlays(self, line_overlays: tuple[tuple[str, str, str], ...]) -> None:
        self.line_overlays = line_overlays

    def set_bonus_labels(self, bonus_labels: tuple[BonusLabel, ...]) -> None:
        self.bonus_labels = bonus_labels

    def _render_symbols(self) -> None:
        render = Text()
        for idx, symbol in enumerate(self.symbols):
            symbol_pair = set_cell_size(f"{symbol} {symbol}", 5)
            bonus_label = self.bonus_labels[idx] if idx < len(self.bonus_labels) else None
            is_wild = symbol in WILD_GLYPHS
            is_book = symbol in BOOK_GLYPHS
            base_style = SYMBOL_STYLES.get(symbol, "bold #f9d27d on #24150d")
            border_style = "bold #ffcf6b on #19070b" if is_wild else "bold #d6a24f on #060b17"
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

            if is_wild and state == "none":
                style = "bold #fff4c2 on #5b1022" if self.flash_phase else "bold #ffe58a on #3d0d18"
                marker_style = "bold #ffd373 on #3d0d18"
                border_style = "bold #fff0a6 on #21060d"

            if is_book and state == "none":
                style = "bold #fff1b8 on #4a2a09" if self.flash_phase else "bold #ffe5a6 on #2b1c0f"
                marker_style = "bold #ffd373 on #3b260d"
                border_style = "bold #ffdf86 on #281707"

            cell_background = self._background_from_style(style)

            render.append("╔═══════╗", style=border_style)
            render.append("\n")
            render.append("║", style=border_style)
            render.append(left_marker, style=marker_style)
            if is_wild:
                render.append(
                    set_cell_size("BONUS", 5),
                    style=f"bold #fff0a6 on {cell_background}",
                )
            else:
                render.append(symbol_pair, style=style)
            render.append(right_marker, style=marker_style)
            render.append("║", style=border_style)
            render.append("\n")
            render.append("║", style=border_style)
            render.append(left_marker, style=marker_style)
            if bonus_label is not None:
                label_text, label_color = bonus_label
                render.append(
                    set_cell_size(label_text, 5),
                    style=f"bold {label_color} on {cell_background}",
                )
            elif is_wild:
                render.append(
                    set_cell_size("WILD", 5),
                    style=f"bold #fff0a6 on {cell_background}",
                )
            else:
                render.append(symbol_pair, style=style)
            render.append(right_marker, style=marker_style)
            render.append("║", style=border_style)
            render.append("\n")
            render.append("╚═══════╝", style=border_style)
            if idx < len(self.symbols) - 1:
                render.append("\n")
        self.update(render)

    @staticmethod
    def _background_from_style(style: str) -> str:
        if " on " in style:
            return style.rsplit(" on ", 1)[1]
        return "#24150d"

    def set_base_style(self, border_color: str, background: str) -> None:
        self._base_border_color = border_color
        self._base_background = background
        self._sync_widget_style()

    def _sync_widget_style(self) -> None:
        if self._bump_active:
            border_color, background = BUMP_WIDGET_STYLE
        elif self._highlight_class is not None:
            border_color, background = WIN_WIDGET_STYLES[self._highlight_class]
        else:
            border_color, background = self._base_border_color, self._base_background
        self.set_styles(f"border: heavy {border_color}; background: {background};")

    @staticmethod
    def _pick_highlight_class(classes: set[str]) -> str | None:
        for css_class in WIN_WIDGET_STYLES:
            if css_class in classes:
                return css_class
        return None

    def apply_win_classes(self, classes: set[str]) -> None:
        for css_class in WIN_CSS_CLASS.values():
            self.remove_class(css_class)
        for css_class in classes:
            self.add_class(css_class)
        self._highlight_class = self._pick_highlight_class(classes)
        self._sync_widget_style()

    def clear_win_classes(self) -> None:
        for css_class in WIN_CSS_CLASS.values():
            self.remove_class(css_class)
        self._highlight_class = None
        self._sync_widget_style()

    def bump(self) -> None:
        if self._bump_timer is not None:
            self._bump_timer.stop()
        self.add_class("stop-bump")
        self._bump_active = True
        self._sync_widget_style()

        def clear_bump() -> None:
            self.remove_class("stop-bump")
            self._bump_active = False
            self._bump_timer = None
            self._sync_widget_style()

        self._bump_timer = self.set_timer(0.18, clear_bump)
