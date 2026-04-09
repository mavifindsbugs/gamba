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
        ("f", "toggle_font_fallback", "Fallback Font"),
    ]

    bet: reactive[int] = reactive(50)
    spinning: reactive[bool] = reactive(False)
    fallback_icons: reactive[bool] = reactive(False)

    def __init__(self, config: SlotMachineConfig, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        self._config = config
        self._session = SlotSession(
            engine=SlotEngine(config),
            wallet=Wallet(balance=0),
            bet=50,
        )
        self._sound_fx = SlotSoundFx()
        self._fx_random = Random()
        self._reels = [ReelWidget(i) for i in range(config.cols)]

    def compose(self) -> ComposeResult:
        yield from super().compose()
        yield Vertical(
            Label(self._config.name, id="slots-title"),
            Horizontal(*self._reels, id="reels-frame"),
            Label(f"Bet ${self.bet:,}", id="bet-label"),
            Label("Press s to spin", id="status-line"),
            Horizontal(
                Button("Spin", id="spin-btn", variant="success"),
                Button("Bet +", id="bet-up", variant="default"),
                Button("Bet -", id="bet-down", variant="default"),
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

    def watch_bet(self, bet: int) -> None:
        if not self.is_mounted:
            return
        self.query_one("#bet-label", Label).update(f"Bet ${bet:,}")

    def watch_spinning(self, spinning: bool) -> None:
        if not self.is_mounted:
            return
        self.query_one("#spin-btn", Button).disabled = spinning
        self.query_one("#bet-up", Button).disabled = spinning
        self.query_one("#bet-down", Button).disabled = spinning
        frame = self.query_one("#reels-frame", Horizontal)
        if spinning:
            for reel in self._reels:
                reel.clear_win_classes()
            frame.add_class("spinning")
        else:
            frame.remove_class("spinning")

    def watch_fallback_icons(self, use_fallback: bool) -> None:
        if not self.is_mounted:
            return
        self._set_status(f"Fallback font {'ON' if use_fallback else 'OFF'}")
        self._show_idle_symbols()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        actions = {
            "spin-btn": lambda: self.run_worker(self.action_spin(), exclusive=True),
            "bet-up": self.action_bet_up,
            "bet-down": self.action_bet_down,
        }
        action = actions.get(event.button.id or "")
        if action:
            action()

    async def action_spin(self) -> None:
        if self.spinning:
            return
        if not self._session.can_spin():
            self._set_status("Not enough balance for this bet")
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
                self._apply_win_highlights(outcome.result)
                self._set_status(f"Win x{outcome.result.total_multiplier}! +${outcome.payout:,}")
                is_big = outcome.result.total_multiplier >= self._config.big_win_threshold
                self._sound_fx.win(big=is_big)
                label = (
                    f"BIG WIN!\nX{outcome.result.total_multiplier}   +${outcome.payout:,}"
                    if is_big
                    else f"WIN!\nX{outcome.result.total_multiplier}   +${outcome.payout:,}"
                )
                self.query_one(WinOverlay).show(label, big=is_big)
            else:
                self._set_status("No win. Spin again.")
        finally:
            self._sound_fx.stop_spin_loop()
            self.spinning = False

    async def _animate_all_reels(self, result: SpinResult) -> None:
        final_columns = self._result_to_columns(result)
        await asyncio.gather(*(
            self._animate_reel(index, final_columns[index], 20 + index * 7)
            for index in range(self._config.cols)
        ))

    async def _animate_reel(
        self,
        reel_index: int,
        final_symbols: tuple[str, ...],
        ticks: int,
    ) -> None:
        reel = self._reels[reel_index]
        all_glyphs = self._all_glyphs()

        for step in range(ticks):
            reel.symbols = tuple(
                self._fx_random.choice(all_glyphs) for _ in range(self._config.rows)
            )
            if step % 3 == 0:
                self._sound_fx.reel_spin(reel_index)
            phase = step / max(1, ticks - 1)
            await asyncio.sleep(0.06 + (phase**2.5) * 0.26)

        reel.symbols = final_symbols
        reel.bump()
        self._sound_fx.reel_stop(reel_index)

    def action_bet_up(self) -> None:
        if not self.spinning:
            self._session.adjust_bet(self._config.bet_step)
            self.bet = self._session.bet

    def action_bet_down(self) -> None:
        if not self.spinning:
            self._session.adjust_bet(-self._config.bet_step)
            self.bet = self._session.bet

    def action_toggle_font_fallback(self) -> None:
        if not self.spinning:
            self.fallback_icons = not self.fallback_icons

    def _show_idle_symbols(self) -> None:
        idle: list[tuple[str, ...]] = [
            ("bell", "cherry", "lemon", "gem"),
            ("cherry", "gem", "bell", "lemon"),
            ("lemon", "bell", "crown", "cherry"),
            ("gem", "lemon", "cherry", "bell"),
            ("crown", "bell", "gem", "lemon"),
        ]
        for idx, reel in enumerate(self._reels):
            reel.symbols = tuple(self._glyph(SymbolId(s)) for s in idle[idx])

    def _apply_win_highlights(self, result: SpinResult) -> None:
        classes_by_col: dict[int, set[str]] = {c: set() for c in range(self._config.cols)}
        for win in result.wins:
            css_class = WIN_CSS_CLASS.get(win.symbol)
            if css_class is None:
                continue
            payline = next(p for p in self._config.paylines if p.index == win.payline_index)
            for _, col in payline.positions:
                classes_by_col[col].add(css_class)

        for col, reel in enumerate(self._reels):
            reel.apply_win_classes(classes_by_col[col])

    def _result_to_columns(self, result: SpinResult) -> list[tuple[str, ...]]:
        return [
            tuple(self._glyph(result.grid[row][col]) for row in range(self._config.rows))
            for col in range(self._config.cols)
        ]

    def _glyph(self, symbol: SymbolId) -> str:
        ws = self._config.symbol_by_id(symbol)
        return ws.fallback_glyph if self.fallback_icons else ws.display_glyph

    def _all_glyphs(self) -> list[str]:
        return [
            ws.fallback_glyph if self.fallback_icons else ws.display_glyph
            for ws in self._config.symbols
        ]

    def _set_status(self, message: str) -> None:
        self.query_one("#status-line", Label).update(message)

    def _game_title(self) -> str:
        return self._config.name

    def _pulse_title(self) -> None:
        self.query_one("#slots-title", Label).toggle_class("title-glow")
