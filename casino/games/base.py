from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.reactive import reactive
from textual.screen import Screen
from textual.widgets import Footer, Label


class GameScreen(Screen):
    """Base screen for every casino game.

    This class exposes helpers for wallet operations and shared footer/header UI.
    """

    balance = reactive(0)

    BINDINGS = [
        ("escape", "back_to_lobby", "Lobby"),
    ]

    def compose(self) -> ComposeResult:
        yield Horizontal(
            Label(self.__class__.__name__.replace("Screen", ""), id="game-title"),
            Label("$0", id="wallet-chip"),
            id="game-header",
        )
        yield Footer()

    def on_mount(self) -> None:
        self.balance = self.app.balance

    def watch_balance(self, balance: int) -> None:
        wallet = self.query_one("#wallet-chip", Label)
        wallet.update(f"${balance:,}")

    def update_balance(self, delta: int) -> int:
        """Apply balance delta and return new amount."""
        new_value = max(0, int(self.app.balance) + int(delta))
        self.app.balance = new_value
        self.balance = new_value
        return new_value

    def can_afford(self, amount: int) -> bool:
        return self.balance >= amount

    def action_back_to_lobby(self) -> None:
        self.app.pop_screen()
