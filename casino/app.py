from __future__ import annotations

from textual.app import App, ComposeResult
from textual.containers import Center, Vertical
from textual.reactive import reactive
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Label

from casino.games.slots.screen import SlotMachineScreen


class LobbyScreen(Screen):
    BINDINGS = [
        ("q", "quit", "Quit"),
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
        self.set_interval(0.2, self.refresh_balance)
        self.refresh_balance()

    def refresh_balance(self) -> None:
        label = self.query_one("#lobby-balance", Label)
        label.update(f"Balance ${self.app.balance:,}")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "play-slots":
            self.app.push_screen("slots")
            return
        if event.button.id == "quit-app":
            self.app.exit()


class CasinoApp(App):
    """Main app controller with a shared wallet and game routing."""

    CSS_PATH = "assets/styles.tcss"
    TITLE = "Gamba"
    SUB_TITLE = "Modern Terminal Casino"

    balance = reactive(2_000)

    def on_mount(self) -> None:
        self.install_screen(LobbyScreen(name="lobby"), name="lobby")
        self.install_screen(SlotMachineScreen(name="slots"), name="slots")
        self.push_screen("lobby")


def run() -> None:
    CasinoApp().run()


if __name__ == "__main__":
    run()
