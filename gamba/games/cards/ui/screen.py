from __future__ import annotations

import asyncio

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.reactive import reactive
from textual.widgets import Label

from gamba.core.wallet import Wallet
from gamba.games.base import GameScreen
from gamba.games.cards.application.session import BoosterSession
from gamba.games.cards.domain.config import BoosterConfig
from gamba.games.cards.domain.models import Card, CardRarity
from gamba.games.cards.domain.engine import BoosterEngine
from gamba.games.cards.ui.card_widget import CardWidget
from gamba.games.cards.ui.pack_widget import PackWidget
from gamba.games.cards.ui.sound_fx import CardSoundFx
from gamba.games.slots.ui.win_overlay import WinOverlay


class BoosterScreen(GameScreen):
    BINDINGS = [
        ("escape", "back_to_lobby", "Lobby"),
        ("space", "advance_booster", "Advance"),
        ("enter", "advance_booster", "Advance"),
        ("o", "advance_booster", "Advance"),
        ("p", "advance_booster", "Advance"),
    ]

    opening: reactive[bool] = reactive(False)
    RIP_STEPS = 5

    def __init__(self, config: BoosterConfig, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        self._config = config
        self._session = BoosterSession(
            engine=BoosterEngine(config),
            wallet=Wallet(balance=0),
            pack_size=config.default_pack_size,
        )
        self._sound_fx = CardSoundFx()
        self._pack_widget = PackWidget()
        self._card_widget = CardWidget(0)
        self._summary_cards = [CardWidget(index + 1) for index in range(config.default_pack_size)]
        self._open_in_flight = False
        self._pull_in_flight = False
        self._pending_cards: tuple[Card, ...] = ()
        self._revealed_cards: list[Card] = []
        self._current_card_index = 0
        self._rip_progress = 0

    def compose(self) -> ComposeResult:
        yield from super().compose()
        yield Vertical(
            Label(self._config.name, id="booster-title"),
            Label(self._pack_info_text(), id="booster-pack-info"),
            Label("Click the booster to buy it, then click each card for the next pull.", id="booster-status"),
            Horizontal(self._pack_widget, self._card_widget, id="booster-stage"),
            Label("", id="booster-progress"),
            Label("Summary", id="booster-summary-title", classes="hidden"),
            Horizontal(*self._summary_cards, id="booster-summary-row", classes="hidden"),
            Label("", id="booster-summary-total", classes="hidden"),
            WinOverlay(),
            id="booster-layout",
        )

    def on_mount(self) -> None:
        super().on_mount()
        self._session.sync_wallet(self.app.balance)
        self._reset_stage()
        self.query_one(WinOverlay).set_styles(
            "border: double #8ec7ff; background: #10243a 82%; color: #edf6ff;"
        )

    def watch_opening(self, opening: bool) -> None:
        if not self.is_mounted:
            return
        self.query_one("#booster-pack-info", Label).update(self._pack_info_text())

    def on_pack_widget_activated(self, _: PackWidget.Activated) -> None:
        self.action_advance_booster()

    def on_card_widget_activated(self, _: CardWidget.Activated) -> None:
        self.action_advance_booster()

    def action_advance_booster(self) -> None:
        if not self._pending_cards:
            self._begin_pack_open()
            return
        if self._current_card_index < 0:
            self.action_rip_more()
            return
        self.action_pull_next_card()

    def action_rip_more(self) -> None:
        if self._pull_in_flight or self._open_in_flight:
            return
        if not self._pending_cards or self._current_card_index >= 0:
            return

        self._pull_in_flight = True
        self.run_worker(self._run_rip_step(), exclusive=True)

    def _begin_pack_open(self) -> None:
        if self._open_in_flight:
            return
        if self._pending_cards and self._current_card_index < len(self._pending_cards):
            self._set_status("Finish the current pack before starting another")
            return
        if not self._session.can_open():
            self._set_status(f"Need ${self._session.pack_cost:,} to open this pack")
            return

        self._open_in_flight = True
        self.run_worker(self._run_open_pack(), exclusive=True)

    def action_pull_next_card(self) -> None:
        if self._pull_in_flight or self._open_in_flight:
            return
        if not self._pending_cards:
            self._set_status("Buy a pack first")
            return
        if self._current_card_index >= len(self._pending_cards):
            self._set_status("Pack finished. Buy another pack to keep opening")
            return

        self._pull_in_flight = True
        self.run_worker(self._run_pull_next_card(), exclusive=True)

    async def _run_open_pack(self) -> None:
        self.opening = True
        self._set_status("Pack bought. Click the wrapper to rip it open.")
        self.query_one("#booster-summary-title", Label).add_class("hidden")
        self.query_one("#booster-summary-row", Horizontal).add_class("hidden")
        self.query_one("#booster-summary-total", Label).add_class("hidden")
        self.query_one("#booster-summary-total", Label).update("")
        self.query_one(WinOverlay).add_class("hidden")
        self._card_widget.hide_card()
        self._revealed_cards = []
        self._current_card_index = -1
        self._rip_progress = 0
        for widget in self._summary_cards:
            widget.hide_card()

        try:
            outcome = self._session.open_pack()
            self.app.balance = outcome.wallet_after.balance
            self.balance = outcome.wallet_after.balance
            self._pending_cards = outcome.result.cards
            self.query_one("#booster-progress", Label).update(self._progress_text())
            self._pack_widget.set_rip_progress(0, self.RIP_STEPS, len(self._pending_cards))
        finally:
            self._open_in_flight = False
            self.opening = False

    async def _run_rip_step(self) -> None:
        try:
            total_cards = len(self._pending_cards)
            self._rip_progress = min(self.RIP_STEPS, self._rip_progress + 1)
            self._sound_fx.pack_open()
            self._pack_widget.set_rip_progress(self._rip_progress, self.RIP_STEPS, total_cards)
            await asyncio.sleep(0.08)

            if self._rip_progress < self.RIP_STEPS:
                self._set_status("Tearing...")
                return

            self._pack_widget.hide_pack()
            self._current_card_index = 0
            self._set_status("Card 1 is out. Click the card to continue through the pack.")
            await self._show_current_card(first_reveal=True)
        finally:
            self._pull_in_flight = False

    async def _run_pull_next_card(self) -> None:
        try:
            total_cards = len(self._pending_cards)
            self._card_widget.start_exit()
            self._set_status(f"Sending card {self._current_card_index + 1} to the back...")
            await asyncio.sleep(0.16)
            self._current_card_index += 1
            remaining = total_cards - self._current_card_index
            self.query_one("#booster-progress", Label).update(self._progress_text())
            if remaining > 0:
                self._set_status(f"{remaining} cards left. Click the card for the next pull.")
                await self._show_current_card(first_reveal=False)
                return

            self._show_summary()
        finally:
            self._pull_in_flight = False

    async def _show_current_card(self, *, first_reveal: bool) -> None:
        card = self._pending_cards[self._current_card_index]
        self._card_widget.flash_blank()
        self._sound_fx.card_flip()
        await asyncio.sleep(0.08)
        self._card_widget.reveal(card, interactive=True)
        self._sound_fx.reveal_rarity(card.rarity)
        if first_reveal:
            self._revealed_cards.append(card)
        elif len(self._revealed_cards) <= self._current_card_index:
            self._revealed_cards.append(card)
        await asyncio.sleep(0.18 + 0.06 * int(card.rarity))

    def _pack_info_text(self) -> str:
        return f"5 Cards   Cost ${self._session.pack_cost:,}"

    def _set_status(self, message: str) -> None:
        self.query_one("#booster-status", Label).update(message)

    def _reset_stage(self) -> None:
        self._pending_cards = ()
        self._revealed_cards = []
        self._current_card_index = 0
        self._rip_progress = 0
        self._card_widget.hide_card()
        self._pack_widget.set_idle()
        self._pack_widget.show_pack()
        self.query_one("#booster-progress", Label).update(self._progress_text())
        self.query_one("#booster-summary-title", Label).add_class("hidden")
        self.query_one("#booster-summary-row", Horizontal).add_class("hidden")
        self.query_one("#booster-summary-total", Label).add_class("hidden")
        self.query_one("#booster-summary-total", Label).update("")
        for widget in self._summary_cards:
            widget.hide_card()

    def _progress_text(self) -> str:
        return ""

    def _show_summary(self) -> None:
        cards = tuple(self._revealed_cards)
        total_value = sum(card.credit_value for card in cards)
        self._pending_cards = ()
        self._current_card_index = len(cards)
        self._card_widget.hide_card()
        self._pack_widget.set_idle()
        self._pack_widget.show_pack()
        title = self.query_one("#booster-summary-title", Label)
        row = self.query_one("#booster-summary-row", Horizontal)
        total = self.query_one("#booster-summary-total", Label)
        title.remove_class("hidden")
        row.remove_class("hidden")
        total.remove_class("hidden")
        for index, card in enumerate(cards):
            self._summary_cards[index].reveal(card, interactive=False)
        total.update(f"Total value ${total_value:,}")
        big_win = self._is_big_hit(total_value, cards)
        if big_win:
            self._sound_fx.big_win()
        self.query_one(WinOverlay).show(f"PACK VALUE\n+${total_value:,}", big=big_win)
        self._set_status("Pack finished. Click the booster to buy and open another 5-card pack.")

    @staticmethod
    def _is_big_hit(payout: int, cards: tuple[Card, ...]) -> bool:
        return payout >= 3_000 or any(card.rarity >= CardRarity.EPIC for card in cards)