from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.reactive import reactive
from textual.screen import Screen
from textual.widgets import Footer, Label


class GameScreen(Screen):
    balance: reactive[int] = reactive(0)

    BINDINGS = [
        ("escape", "back_to_lobby", "Lobby"),
    ]

    def compose(self) -> ComposeResult:
        yield Horizontal(
            Label(self._game_title(), id="game-title"),
            Label("$0", id="wallet-chip"),
            id="game-header",
        )
        yield Footer()

    def on_mount(self) -> None:
        self.balance = self.app.balance

    def watch_balance(self, balance: int) -> None:
        self.query_one("#wallet-chip", Label).update(f"${balance:,}")

    def action_back_to_lobby(self) -> None:
        self.app.pop_screen()

    def _game_title(self) -> str:
        return self.__class__.__name__.replace("Screen", "")
