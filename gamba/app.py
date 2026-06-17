from __future__ import annotations

from textual.app import App, ComposeResult
from textual.containers import Center, Vertical
from textual.reactive import reactive
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Label

from gamba.data import GambaState, can_claim_daily, load_state, local_today_iso, save_state
from gamba.games.cards.domain.config import STANDARD_BOOSTER
from gamba.games.cards.ui.screen import BoosterScreen
from gamba.games.slots.domain.machines import CLASSIC, SHAMROCK_SPINS
from gamba.games.slots.ui.screen import SlotMachineScreen

_MACHINES = [CLASSIC, SHAMROCK_SPINS]
_SCREEN_NAME = {m.name: f"slots_{i}" for i, m in enumerate(_MACHINES)}
_BOOSTER_SCREEN = "booster_0"


class LobbyScreen(Screen):
    BINDINGS = [
        ("q", "app.exit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Center(
            Vertical(
                Label("GAMBA", id="lobby-title"),
                Label("$0", id="lobby-balance"),
                Button("Claim Daily +$2,000", id="claim-daily", variant="primary"),
                *[
                    Button(f"Play  {m.name}", id=f"play-{_SCREEN_NAME[m.name]}", variant="success")
                    for m in _MACHINES
                ],
                Button(f"Open  {STANDARD_BOOSTER.name}", id=f"play-{_BOOSTER_SCREEN}", variant="warning"),
                Button("Quit", id="quit-app", variant="error"),
                Label("[yellow] ⚠ For entertainment only. Please don't gamble. ⚠[/yellow]", id="lobby-disclaimer"),
                id="lobby-card",
            )
        )
        yield Footer()

    def on_mount(self) -> None:
        self.set_interval(0.2, self._refresh_balance)
        self._refresh_balance()

    def _refresh_balance(self) -> None:
        self.query_one("#lobby-balance", Label).update(f"Balance ${self.app.balance:,}")
        claim_button = self.query_one("#claim-daily", Button)
        can_claim = self.app.can_claim_daily_bonus()
        claim_button.disabled = not can_claim
        claim_button.label = "Claim Daily +$2,000" if can_claim else "Claimed Today"

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id and event.button.id.startswith("play-"):
            screen_name = event.button.id.removeprefix("play-")
            self.app.push_screen(screen_name)
        elif event.button.id == "claim-daily":
            self.app.claim_daily_bonus()
            self._refresh_balance()
        elif event.button.id == "quit-app":
            self.app.exit()


class GambaApp(App):
    CSS_PATH = "assets/styles.tcss"
    TITLE = "Gamba"
    SUB_TITLE = "Terminal Casino"
    DAILY_CLAIM_CREDITS = 2_000

    balance: reactive[int] = reactive(0)

    def on_mount(self) -> None:
        state = load_state()
        self._last_daily_claim_date = state.last_daily_claim_date
        self.balance = state.balance
        self.install_screen(LobbyScreen(name="lobby"), name="lobby")
        self.install_screen(BoosterScreen(STANDARD_BOOSTER, name=_BOOSTER_SCREEN), name=_BOOSTER_SCREEN)
        for machine in _MACHINES:
            screen_name = _SCREEN_NAME[machine.name]
            self.install_screen(SlotMachineScreen(machine, name=screen_name), name=screen_name)
        self.push_screen("lobby")

    def watch_balance(self, value: int) -> None:
        save_state(GambaState(balance=value, last_daily_claim_date=self._last_daily_claim_date))

    def can_claim_daily_bonus(self) -> bool:
        return can_claim_daily(self._last_daily_claim_date, today=local_today_iso())

    def claim_daily_bonus(self) -> bool:
        if not self.can_claim_daily_bonus():
            return False
        self._last_daily_claim_date = local_today_iso()
        self.balance += self.DAILY_CLAIM_CREDITS
        return True


def run() -> None:
    GambaApp().run()


if __name__ == "__main__":
    run()
