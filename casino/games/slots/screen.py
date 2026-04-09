from __future__ import annotations

import asyncio
from random import Random

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.reactive import reactive
from textual.widgets import Button, Label, Static

from casino.games.base import GameScreen
from casino.games.slots.engine import (
    COLS,
    FALLBACK_SYMBOLS,
    PAYLINES,
    ROWS,
    SYMBOLS,
    SlotEngine,
    SpinResult,
)

SYMBOL_STYLES = {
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

WIN_SYMBOL_CLASSES = {
    "bell": "hit-bell",
    "cherry": "hit-cherry",
    "lemon": "hit-lemon",
    "gem": "hit-gem",
    "crown": "hit-crown",
}


class Reel(Static):
    symbols = reactive(("?", "?", "?", "?"))

    def __init__(self, reel_index: int) -> None:
        super().__init__(id=f"reel-{reel_index}", classes="reel")
        self.reel_index = reel_index

    def watch_symbols(self, symbols: tuple[str, str, str, str]) -> None:
        render = Text()
        for idx, symbol in enumerate(symbols):
            render.append(f"  {symbol}  ", style=SYMBOL_STYLES.get(symbol, "bold #f9d27d on #24150d"))
            if idx < len(symbols) - 1:
                render.append("\n\n")
        self.update(render)


class SlotMachineScreen(GameScreen):
    BINDINGS = [
        ("escape", "back_to_lobby", "Lobby"),
        ("s", "spin", "Spin"),
        ("b", "bet_up", "Bet +"),
        ("v", "bet_down", "Bet -"),
        ("f", "toggle_font_fallback", "Fallback Font"),
    ]

    bet = reactive(50)
    spinning = reactive(False)
    fallback_icons = reactive(False)

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.engine = SlotEngine()
        self.fx_random = Random()
        self.reels = [Reel(index) for index in range(COLS)]
        self.overlay_timer = None

    def compose(self) -> ComposeResult:
        yield from super().compose()
        yield Vertical(
            Label("4x5 Neon Slots", id="slots-title"),
            Horizontal(*self.reels, id="reels-frame"),
            Label("Bet $50", id="bet-label"),
            Label("Press s to spin", id="status-line"),
            Horizontal(
                Button("Spin", id="spin-btn", variant="success"),
                Button("Bet +", id="bet-up", variant="default"),
                Button("Bet -", id="bet-down", variant="default"),
                Button("Fallback Font", id="toggle-fallback", variant="warning"),
                id="controls",
            ),
            Static("", id="win-overlay", classes="hidden"),
            id="slots-layout",
        )

    def on_mount(self) -> None:
        super().on_mount()
        self.set_interval(0.65, self._pulse_title)
        self._apply_idle_symbols()

    def watch_bet(self, bet: int) -> None:
        self.query_one("#bet-label", Label).update(f"Bet ${bet:,}")

    def watch_spinning(self, spinning: bool) -> None:
        self.query_one("#spin-btn", Button).disabled = spinning
        self.query_one("#bet-up", Button).disabled = spinning
        self.query_one("#bet-down", Button).disabled = spinning
        frame = self.query_one("#reels-frame", Horizontal)
        if spinning:
            self._clear_win_highlights()
            frame.add_class("spinning")
            self._set_status("Reels spinning...")
        else:
            frame.remove_class("spinning")

    def watch_fallback_icons(self, use_fallback: bool) -> None:
        state = "ON" if use_fallback else "OFF"
        self._set_status(f"Fallback font {state}")
        self._apply_idle_symbols()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "spin-btn":
            self.run_worker(self.action_spin(), exclusive=True)
        elif event.button.id == "bet-up":
            self.action_bet_up()
        elif event.button.id == "bet-down":
            self.action_bet_down()
        elif event.button.id == "toggle-fallback":
            self.action_toggle_font_fallback()

    async def action_spin(self) -> None:
        if self.spinning:
            return
        if not self.can_afford(self.bet):
            self._set_status("Not enough balance for this bet")
            return

        self.spinning = True
        self.update_balance(-self.bet)
        result = self.engine.spin()

        icon_map = FALLBACK_SYMBOLS if self.fallback_icons else SYMBOLS
        final_columns = [
            tuple(icon_map[result.grid[row][col]] for row in range(ROWS))
            for col in range(COLS)
        ]

        await asyncio.gather(*(self._animate_reel(index, final_columns[index], 14 + (index * 5)) for index in range(COLS)))

        payout = self.bet * result.total_multiplier
        if payout > 0:
            self._highlight_wins(result)
            self.update_balance(payout)
            self._set_status(f"Win x{result.total_multiplier}! +${payout:,}")
            if result.total_multiplier >= 24:
                self._show_big_win_overlay(result.total_multiplier, payout)
            else:
                self._show_win_overlay(result.total_multiplier, payout)
        else:
            self._set_status("No win. Spin again.")

        self.spinning = False

    async def _animate_reel(self, reel_index: int, final_symbols: tuple[str, str, str, str], ticks: int) -> None:
        reel = self.reels[reel_index]
        icon_values = list(FALLBACK_SYMBOLS.values() if self.fallback_icons else SYMBOLS.values())

        for step in range(ticks):
            reel.symbols = tuple(self.fx_random.choice(icon_values) for _ in range(ROWS))
            phase = step / max(1, ticks - 1)
            delay = 0.12 + (phase * phase) * 0.16
            await asyncio.sleep(delay)

        reel.symbols = final_symbols
        self._bump_reel(reel)

    def action_bet_up(self) -> None:
        if self.spinning:
            return
        self.bet = min(self.bet + 25, 500)

    def action_bet_down(self) -> None:
        if self.spinning:
            return
        self.bet = max(self.bet - 25, 25)

    def action_toggle_font_fallback(self) -> None:
        if self.spinning:
            return
        self.fallback_icons = not self.fallback_icons

    def _apply_idle_symbols(self) -> None:
        icon_map = FALLBACK_SYMBOLS if self.fallback_icons else SYMBOLS
        reels = [
            (icon_map["bell"], icon_map["cherry"], icon_map["lemon"], icon_map["gem"]),
            (icon_map["cherry"], icon_map["gem"], icon_map["bell"], icon_map["lemon"]),
            (icon_map["lemon"], icon_map["bell"], icon_map["crown"], icon_map["cherry"]),
            (icon_map["gem"], icon_map["lemon"], icon_map["cherry"], icon_map["bell"]),
            (icon_map["crown"], icon_map["bell"], icon_map["gem"], icon_map["lemon"]),
        ]
        for idx, reel in enumerate(self.reels):
            reel.symbols = reels[idx]

    def _show_win_overlay(self, multiplier: int, payout: int) -> None:
        overlay = self.query_one("#win-overlay", Static)
        overlay.update(f"JACKPOT FEEL\nX{multiplier}   +${payout:,}")
        overlay.remove_class("hidden")
        overlay.add_class("win-flash")

        if self.overlay_timer is not None:
            self.overlay_timer.stop()

        blinks = {"count": 0}

        def blink() -> None:
            blinks["count"] += 1
            overlay.toggle_class("blink-on")
            if blinks["count"] >= 8:
                overlay.add_class("hidden")
                overlay.remove_class("blink-on")
                overlay.remove_class("win-flash")
                if self.overlay_timer is not None:
                    self.overlay_timer.stop()
                    self.overlay_timer = None

        self.overlay_timer = self.set_interval(0.18, blink)

    def _show_big_win_overlay(self, multiplier: int, payout: int) -> None:
        overlay = self.query_one("#win-overlay", Static)
        frame = self.query_one("#reels-frame", Horizontal)
        title = self.query_one("#slots-title", Label)

        overlay.update(f"BIG WIN!\nX{multiplier}   +${payout:,}")
        overlay.remove_class("hidden")
        overlay.add_class("big-win")
        frame.add_class("big-win-frame")
        title.add_class("big-win-title")

        if self.overlay_timer is not None:
            self.overlay_timer.stop()

        blinks = {"count": 0}

        def blink() -> None:
            blinks["count"] += 1
            overlay.toggle_class("blink-on")
            frame.toggle_class("big-win-pulse")
            if blinks["count"] >= 14:
                overlay.add_class("hidden")
                overlay.remove_class("blink-on")
                overlay.remove_class("big-win")
                frame.remove_class("big-win-frame")
                frame.remove_class("big-win-pulse")
                title.remove_class("big-win-title")
                if self.overlay_timer is not None:
                    self.overlay_timer.stop()
                    self.overlay_timer = None

        self.overlay_timer = self.set_interval(0.14, blink)

    def _set_status(self, message: str) -> None:
        self.query_one("#status-line", Label).update(message)

    def _pulse_title(self) -> None:
        self.query_one("#slots-title", Label).toggle_class("title-glow")

    def _highlight_wins(self, result: SpinResult) -> None:
        symbol_classes_by_column = {column: set() for column in range(COLS)}

        for win in result.wins:
            symbol_class = WIN_SYMBOL_CLASSES.get(win.symbol)
            if symbol_class is None:
                continue
            line = PAYLINES[win.line_index]
            for _, column in line:
                symbol_classes_by_column[column].add(symbol_class)

        for column, reel in enumerate(self.reels):
            for class_name in WIN_SYMBOL_CLASSES.values():
                reel.remove_class(class_name)
            for class_name in symbol_classes_by_column[column]:
                reel.add_class(class_name)

    def _clear_win_highlights(self) -> None:
        for reel in self.reels:
            for class_name in WIN_SYMBOL_CLASSES.values():
                reel.remove_class(class_name)

    def _bump_reel(self, reel: Reel) -> None:
        reel.add_class("stop-bump")

        def clear() -> None:
            reel.remove_class("stop-bump")

        self.set_timer(0.18, clear)
