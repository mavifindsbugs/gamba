from __future__ import annotations

import textwrap

from textual import events
from textual.message import Message
from textual.widgets import Static

from gamba.games.cards.domain.models import Card


class CardWidget(Static):
    CONTENT_WIDTH = 17

    class Activated(Message):
        def __init__(self, widget: "CardWidget") -> None:
            super().__init__()
            self.widget = widget

    def __init__(self, index: int) -> None:
        super().__init__(id=f"booster-card-{index}", classes="booster-card hidden")
        self._card: Card | None = None
        self._interactive = False
        self.face_down()

    def on_click(self, event: events.Click) -> None:
        if not self._interactive:
            return
        event.stop()
        self.post_message(self.Activated(self))

    def hide_card(self) -> None:
        self._card = None
        self._interactive = False
        self.add_class("hidden")
        self.remove_class(
            "card-face-up",
            "rarity-common",
            "rarity-uncommon",
            "rarity-rare",
            "rarity-epic",
            "rarity-legendary",
            "card-active",
            "card-exit",
            "card-holo-glow",
        )
        self.add_class("card-face-down")
        self.update(self._render_back())

    def face_down(self) -> None:
        self._card = None
        self._interactive = False
        self.remove_class("hidden")
        self.remove_class(
            "card-face-up",
            "rarity-common",
            "rarity-uncommon",
            "rarity-rare",
            "rarity-epic",
            "rarity-legendary",
            "card-active",
            "card-exit",
            "card-holo-glow",
        )
        self.add_class("card-face-down")
        self.update(self._render_back())

    def reveal(self, card: Card, *, interactive: bool = True) -> None:
        self._card = card
        self._interactive = interactive
        self.remove_class("hidden", "card-face-down")
        self.remove_class(
            "rarity-common",
            "rarity-uncommon",
            "rarity-rare",
            "rarity-epic",
            "rarity-legendary",
            "card-holo",
            "finish-holo",
            "finish-prismatic",
            "finish-mythic",
            "card-exit",
            "card-holo-glow",
        )
        self.add_class("card-face-up", card.rarity.css_class)
        if card.finish != "normal":
            self.add_class("card-holo", "card-holo-glow", f"finish-{card.finish}")
        if interactive:
            self.add_class("card-active")
        else:
            self.remove_class("card-active")
        self.update(self._render_face(card))

    def flash_blank(self) -> None:
        self._interactive = False
        self.update("\n".join(["" for _ in range(11)]))

    def start_exit(self) -> None:
        self._interactive = False
        self.remove_class("card-active")
        self.add_class("card-exit")

    @classmethod
    def _fit_line(cls, text: str, width: int | None = None) -> str:
        target_width = width if width is not None else cls.CONTENT_WIDTH
        truncated = text[:target_width]
        return truncated.center(target_width)

    def _render_back(self) -> str:
        lines = [
            self._fit_line("CARD BACK"),
            self._fit_line(""),
            self._fit_line(".---."),
            self._fit_line("/ /\\ \\\\"),
            self._fit_line("\\_\\/_/"),
            self._fit_line(""),
            self._fit_line("MYSTIC"),
            self._fit_line("BOOSTER"),
            self._fit_line(""),
            self._fit_line(""),
            self._fit_line(""),
        ]
        return "\n".join(lines)

    def _render_face(self, card: Card) -> str:
        display_name = card.name + (" (Holo)" if card.finish != "normal" else "")
        name_lines = textwrap.wrap(display_name, width=self.CONTENT_WIDTH)[:3]
        while len(name_lines) < 3:
            name_lines.append("")

        attack, defense = self._combat_stats(card)
        rarity_letter = card.rarity.label[0].upper()
        footer = f"{rarity_letter}" + f"A{attack:02d} D{defense:02d}".rjust(self.CONTENT_WIDTH - 1)
        finish_badge = self._finish_badge(card.finish)
        aura_top, aura_mid, swirl_line = self._finish_fx_lines(card.finish)

        lines = [
            aura_top,
            f"{self._fit_line(name_lines[0])}",
            f"{self._fit_line(name_lines[1])}",
            f"{self._fit_line(name_lines[2])}",
            aura_mid,
            f"{self._fit_line(card.illustration[0])}",
            f"{self._fit_line(card.illustration[1])}",
            f"{self._fit_line(card.illustration[2])}",
            swirl_line,
            f"{self._fit_line(f'${card.credit_value:,}')}",
            footer,
        ]
        if finish_badge:
            lines[8] = self._fit_line(finish_badge)
        return "\n".join(lines)

    @staticmethod
    def _combat_stats(card: Card) -> tuple[int, int]:
        return card.attack, card.defense

    @staticmethod
    def _finish_badge(finish: str) -> str:
        badges = {
            "normal": "",
            "holo": "* HOLO *",
            "prismatic": "* PRISM *",
            "mythic": "* MYTHIC *",
        }
        return badges.get(finish, "")

    @classmethod
    def _finish_fx_lines(cls, finish: str) -> tuple[str, str, str]:
        width = cls.CONTENT_WIDTH
        if finish == "normal":
            blank = cls._fit_line("")
            return blank, blank, blank

        edge_char = {
            "holo": "✧",
            "prismatic": "✦",
            "mythic": "✸",
        }.get(finish, "✧")
        aura_top = f"{edge_char}{' ' * (width - 2)}{edge_char}"

        aura_mid_seed = {
            "holo": "⟡   ·   ·   ⟡",
            "prismatic": "✶   ⟡ ◌ ⟡   ✶",
            "mythic": "✹  ❈  ◌  ❈  ✹",
        }.get(finish, "")
        swirl_seed = {
            "holo": "⟲    ✧  ✧    ⟳",
            "prismatic": "⟲  ✦  ⟡  ✦  ⟳",
            "mythic": "⟲  ✸  ❈  ✸  ⟳",
        }.get(finish, "")

        return cls._fit_line(aura_top, width), cls._fit_line(aura_mid_seed, width), cls._fit_line(swirl_seed, width)
