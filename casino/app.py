from __future__ import annotations

from textual.app import App, ComposeResult
from textual.containers import Center, Vertical
from textual.reactive import reactive
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Label

from casino.games.slots.domain.machines import NEON_CLASSIC, SHAMROCK_SPINS
from casino.games.slots.ui.screen import SlotMachineScreen

_MACHINES = [NEON_CLASSIC, SHAMROCK_SPINS]
_SCREEN_NAME = {m.name: f"slots_{i}" for i, m in enumerate(_MACHINES)}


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
                *[
                    Button(f"Play  {m.name}", id=f"play-{_SCREEN_NAME[m.name]}", variant="success")
                    for m in _MACHINES
                ],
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
        if event.button.id and event.button.id.startswith("play-slots_"):
            screen_name = event.button.id.removeprefix("play-")
            self.app.push_screen(screen_name)
        elif event.button.id == "quit-app":
            self.app.exit()


class CasinoApp(App):
    CSS_PATH = "assets/styles.tcss"
    TITLE = "Gamba"
    SUB_TITLE = "Modern Terminal Casino"

    balance: reactive[int] = reactive(2_000)

    def on_mount(self) -> None:
        self.install_screen(LobbyScreen(name="lobby"), name="lobby")
        for machine in _MACHINES:
            screen_name = _SCREEN_NAME[machine.name]
            self.install_screen(SlotMachineScreen(machine, name=screen_name), name=screen_name)
        self.push_screen("lobby")


def run() -> None:
    CasinoApp().run()


if __name__ == "__main__":
    run()
