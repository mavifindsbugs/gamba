from __future__ import annotations

from textual.app import App, ComposeResult
from textual.containers import Center, Vertical
from textual.reactive import reactive
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Label

from casino.games.slots.domain.machines import NEON_CLASSIC
from casino.games.slots.ui.screen import SlotMachineScreen


class LobbyScreen(Screen):
    BINDINGS = [
        ("q", "app.exit", "Quit"),
    ]

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Center(
            Vertical(
                Label("GAMBA", id="lobby-title"),
                Label("Neon Terminal Casino", id="lobby-subtitle"),
                Label("$0", id="lobby-balance"),
                Button("Play Slots", id="play-slots", variant="success"),
                Button("Quit", id="quit-app", variant="error"),
                id="lobby-card",
            )
        )
        yield Footer()

    def on_mount(self) -> None:
        self.set_interval(0.2, self._refresh_balance)
        self._refresh_balance()

    def _refresh_balance(self) -> None:
        self.query_one("#lobby-balance", Label).update(f"Balance ${self.app.balance:,}")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "play-slots":
            self.app.push_screen("slots")
        elif event.button.id == "quit-app":
            self.app.exit()


class CasinoApp(App):
    CSS_PATH = "assets/styles.tcss"
    TITLE = "Gamba"
    SUB_TITLE = "Modern Terminal Casino"

    balance: reactive[int] = reactive(2_000)

    def on_mount(self) -> None:
        self.install_screen(LobbyScreen(name="lobby"), name="lobby")
        self.install_screen(SlotMachineScreen(NEON_CLASSIC, name="slots"), name="slots")
        self.push_screen("lobby")


def run() -> None:
    CasinoApp().run()


if __name__ == "__main__":
    run()
