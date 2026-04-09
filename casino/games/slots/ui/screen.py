from __future__ import annotations

import asyncio
from random import Random

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.reactive import reactive
from textual.widgets import Button, Label

from casino.core.wallet import Wallet
from casino.games.base import GameScreen
from casino.games.slots.application.session import SlotSession
from casino.games.slots.domain.config import SlotMachineConfig
from casino.games.slots.domain.engine import SlotEngine
from casino.games.slots.domain.models import SpinResult
from casino.games.slots.domain.symbols import SymbolId
from casino.games.slots.ui.reel_widget import WIN_CSS_CLASS, ReelWidget
from casino.games.slots.ui.sound_fx import SlotSoundFx
from casino.games.slots.ui.win_overlay import WinOverlay


class SlotMachineScreen(GameScreen):
    BINDINGS = [
        ("escape", "back_to_lobby", "Lobby"),
        ("s", "spin", "Spin"),
        ("b", "bet_up", "Bet +"),
        ("v", "bet_down", "Bet -"),
        ("n", "lines_down", "Lines -"),
        ("m", "lines_up", "Lines +"),
        ("f", "toggle_font_fallback", "Fallback Font"),
    ]

    bet: reactive[int] = reactive(0)
    active_lines: reactive[int] = reactive(1)
    spinning: reactive[bool] = reactive(False)
    fallback_icons: reactive[bool] = reactive(False)

    def __init__(self, config: SlotMachineConfig, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        self._config = config
        self._session = SlotSession(
            engine=SlotEngine(config),
            wallet=Wallet(balance=0),
            bet=config.bet_presets[0],
        )
        self._sound_fx = SlotSoundFx()
        self._fx_random = Random()
        self._reels = [ReelWidget(i) for i in range(config.cols)]
        self._reel_symbol_rows: list[tuple[SymbolId, ...]] = [
            tuple(config.symbol_ids[0] for _ in range(config.rows))
            for _ in range(config.cols)
        ]
        self.bet = self._session.bet
        self.active_lines = self._session.active_lines

    def compose(self) -> ComposeResult:
        yield from super().compose()
        yield Vertical(
            Label(self._config.name, id="slots-title"),
            Horizontal(*self._reels, id="reels-frame"),
            Label(self._bet_text(), id="bet-label"),
            Label(self._line_count_text(), id="line-count-label"),
            Label("Press s to spin", id="status-line"),
            Horizontal(
                Button("Spin", id="spin-btn", variant="success"),
                Button("Bet +", id="bet-up", variant="default"),
                Button("Bet -", id="bet-down", variant="default"),
                Button("Lines +", id="lines-up", variant="default"),
                Button("Lines -", id="lines-down", variant="default"),
                id="controls",
            ),
            WinOverlay(),
            id="slots-layout",
        )

    def on_mount(self) -> None:
        super().on_mount()
        self._session.sync_wallet(self.app.balance)
        self.set_interval(0.65, self._pulse_title)
        self._show_idle_symbols()
        self._clear_reel_line_overlays()

    def watch_bet(self, bet: int) -> None:
        if not self.is_mounted:
            return
        self.query_one("#bet-label", Label).update(self._bet_text())

    def watch_active_lines(self, active_lines: int) -> None:
        if not self.is_mounted:
            return
        self.query_one("#line-count-label", Label).update(self._line_count_text())
        self.query_one("#bet-label", Label).update(self._bet_text())

    def watch_spinning(self, spinning: bool) -> None:
        if not self.is_mounted:
            return
        self.query_one("#spin-btn", Button).disabled = spinning
        self.query_one("#bet-up", Button).disabled = spinning
        self.query_one("#bet-down", Button).disabled = spinning
        self.query_one("#lines-up", Button).disabled = spinning
        self.query_one("#lines-down", Button).disabled = spinning
        frame = self.query_one("#reels-frame", Horizontal)
        if spinning:
            for reel in self._reels:
                reel.clear_win_classes()
            self._clear_reel_line_overlays()
            frame.add_class("spinning")
        else:
            frame.remove_class("spinning")

    def watch_fallback_icons(self, use_fallback: bool) -> None:
        if not self.is_mounted:
            return
        self._set_status(f"Fallback font {'ON' if use_fallback else 'OFF'}")
        self._render_all_reels()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        actions = {
            "spin-btn": lambda: self.run_worker(self.action_spin(), exclusive=True),
            "bet-up": self.action_bet_up,
            "bet-down": self.action_bet_down,
            "lines-up": self.action_lines_up,
            "lines-down": self.action_lines_down,
        }
        action = actions.get(event.button.id or "")
        if action:
            action()

    async def action_spin(self) -> None:
        if self.spinning:
            return
        if not self._session.can_spin():
            self._set_status(f"Need ${self._session.total_bet:,} total bet for this spin")
            return

        self.spinning = True
        self._sound_fx.spin_start()
        self._sound_fx.spin_loop()
        try:
            outcome = self._session.spin()
            self.app.balance = outcome.wallet_after.balance
            self.balance = outcome.wallet_after.balance

            await self._animate_all_reels(outcome.result)

            if outcome.payout > 0:
                is_big = outcome.result.total_multiplier >= self._config.big_win_threshold
                self._sound_fx.win(big=is_big)
                await self._animate_winning_lines(outcome.result)
                self._set_status(f"Win x{outcome.result.total_multiplier}! +${outcome.payout:,}")
                label = (
                    f"BIG WIN!\nX{outcome.result.total_multiplier}   +${outcome.payout:,}"
                    if is_big
                    else f"WIN!\nX{outcome.result.total_multiplier}   +${outcome.payout:,}"
                )
                self.query_one(WinOverlay).show(label, big=is_big)
            else:
                self._clear_reel_line_overlays()
                self._set_status("No win. Spin again.")
        finally:
            self._sound_fx.stop_spin_loop()
            self.spinning = False

    async def _animate_all_reels(self, result: SpinResult) -> None:
        final_columns = self._result_to_symbol_columns(result)
        await asyncio.gather(*(
            self._animate_reel(index, final_columns[index], 20 + index * 7)
            for index in range(self._config.cols)
        ))

    async def _animate_reel(
        self,
        reel_index: int,
        final_symbols: tuple[SymbolId, ...],
        ticks: int,
    ) -> None:
        # Feed one symbol per tick into the reel window so symbols visibly move each step.
        ticks = max(ticks, self._config.rows)
        incoming_symbols = [
            self._pick_weighted_symbol()
            for _ in range(ticks - self._config.rows)
        ] + list(reversed(final_symbols))

        current_window = list(self._reel_symbol_rows[reel_index])

        for step, incoming in enumerate(incoming_symbols):
            current_window = [incoming] + current_window[:-1]
            self._set_reel_symbols(reel_index, tuple(current_window))
            if step % 3 == 0:
                self._sound_fx.reel_spin(reel_index)
            phase = step / max(1, ticks - 1)
            await asyncio.sleep(0.06 + (phase**2.5) * 0.26)

        self._reels[reel_index].bump()
        self._sound_fx.reel_stop(reel_index)

    def action_bet_up(self) -> None:
        if not self.spinning:
            self._session.adjust_bet_preset(1)
            self.bet = self._session.bet

    def action_bet_down(self) -> None:
        if not self.spinning:
            self._session.adjust_bet_preset(-1)
            self.bet = self._session.bet

    def action_lines_up(self) -> None:
        if not self.spinning:
            self._session.adjust_active_lines(1)
            self.active_lines = self._session.active_lines

    def action_lines_down(self) -> None:
        if not self.spinning:
            self._session.adjust_active_lines(-1)
            self.active_lines = self._session.active_lines

    def action_toggle_font_fallback(self) -> None:
        if not self.spinning:
            self.fallback_icons = not self.fallback_icons

    def _show_idle_symbols(self) -> None:
        idle: list[tuple[SymbolId, ...]] = [
            (SymbolId.BELL, SymbolId.CHERRY, SymbolId.LEMON, SymbolId.GEM),
            (SymbolId.CHERRY, SymbolId.GEM, SymbolId.BELL, SymbolId.LEMON),
            (SymbolId.LEMON, SymbolId.BELL, SymbolId.CROWN, SymbolId.CHERRY),
            (SymbolId.GEM, SymbolId.LEMON, SymbolId.CHERRY, SymbolId.BELL),
            (SymbolId.CROWN, SymbolId.BELL, SymbolId.GEM, SymbolId.LEMON),
        ]
        for idx in range(self._config.cols):
            self._set_reel_symbols(idx, idle[idx])

    def _apply_win_highlights(self, result: SpinResult) -> None:
        classes_by_col: dict[int, set[str]] = {c: set() for c in range(self._config.cols)}
        for win in result.wins:
            css_class = WIN_CSS_CLASS.get(win.symbol)
            if css_class is None:
                continue
            positions = self._winning_positions(win.payline_index, win.match_count)
            for _, col in positions:
                classes_by_col[col].add(css_class)

        for col, reel in enumerate(self._reels):
            reel.apply_win_classes(classes_by_col[col])

    def _result_to_symbol_columns(self, result: SpinResult) -> list[tuple[SymbolId, ...]]:
        return [
            tuple(result.grid[row][col] for row in range(self._config.rows))
            for col in range(self._config.cols)
        ]

    def _set_reel_symbols(self, reel_index: int, symbols: tuple[SymbolId, ...]) -> None:
        self._reel_symbol_rows[reel_index] = symbols
        self._reels[reel_index].symbols = tuple(self._glyph(symbol) for symbol in symbols)

    def _render_all_reels(self) -> None:
        for reel_index, symbols in enumerate(self._reel_symbol_rows):
            self._reels[reel_index].symbols = tuple(self._glyph(symbol) for symbol in symbols)

    def _pick_weighted_symbol(self) -> SymbolId:
        return self._fx_random.choices(
            self._config.symbol_ids,
            weights=self._config.weights,
            k=1,
        )[0]

    def _glyph(self, symbol: SymbolId) -> str:
        ws = self._config.symbol_by_id(symbol)
        return ws.fallback_glyph if self.fallback_icons else ws.display_glyph

    def _set_status(self, message: str) -> None:
        self.query_one("#status-line", Label).update(message)

    def _line_count_text(self) -> str:
        return f"Lines {self.active_lines}/{len(self._config.paylines)}"

    def _bet_text(self) -> str:
        return f"Bet/Line ${self.bet:,}   Total ${self._session.total_bet:,}"

    def _clear_reel_line_overlays(self) -> None:
        empty = tuple(("none", " ", " ") for _ in range(self._config.rows))
        for reel in self._reels:
            reel.set_line_overlays(empty)

    def _winning_positions(self, payline_index: int, match_count: int) -> tuple[tuple[int, int], ...]:
        payline = next((p for p in self._config.paylines if p.index == payline_index), None)
        if payline is None:
            return ()
        ordered = tuple(sorted(payline.positions, key=lambda pos: pos[1]))
        return ordered[:match_count]

    def _show_winning_line_overlay(self, winning_lines: dict[int, int]) -> None:
        overlays_by_col = [
            [["none", " ", " "] for _ in range(self._config.rows)]
            for _ in range(self._config.cols)
        ]

        def connector(from_row: int, to_row: int) -> str:
            if to_row > from_row:
                return "╲"
            if to_row < from_row:
                return "╱"
            return "─"

        def apply_state(cell: list[str], state: str) -> None:
            if state == "win" or cell[0] == "none":
                cell[0] = state

        def apply_marker(cell: list[str], marker_index: int, marker: str, state: str) -> None:
            if state == "win" or cell[marker_index] == " ":
                cell[marker_index] = marker

        for payline_index, match_count in winning_lines.items():
            if payline_index >= self.active_lines:
                continue
            positions = self._winning_positions(payline_index, match_count)
            if not positions:
                continue
            state = "win"
            for pos_idx, (row, col) in enumerate(positions):
                current_cell = overlays_by_col[col][row]
                apply_state(current_cell, state)
                if pos_idx > 0:
                    prev_row, prev_col = positions[pos_idx - 1]
                    segment = connector(prev_row, row)
                    prev_cell = overlays_by_col[prev_col][prev_row]
                    apply_marker(prev_cell, 2, segment, state)
                    apply_marker(current_cell, 1, segment, state)

        for col, reel in enumerate(self._reels):
            reel.set_line_overlays(
                tuple((state, left, right) for state, left, right in overlays_by_col[col])
            )

    async def _animate_winning_lines(self, result: SpinResult) -> None:
        if not result.wins:
            self._clear_reel_line_overlays()
            return

        winning_lines = {w.payline_index: w.match_count for w in result.wins}
        paylines = tuple(sorted(winning_lines))

        for _ in range(2):
            for payline_index in paylines:
                self._show_winning_line_overlay({payline_index: winning_lines[payline_index]})
                await asyncio.sleep(0.14)
                self._clear_reel_line_overlays()
                await asyncio.sleep(0.08)

        self._show_winning_line_overlay(winning_lines)
        self._apply_win_highlights(result)

    def _game_title(self) -> str:
        return self._config.name

    def _pulse_title(self) -> None:
        self.query_one("#slots-title", Label).toggle_class("title-glow")
