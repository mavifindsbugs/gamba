from __future__ import annotations

from textual import events
from textual.message import Message
from textual.widgets import Static


class PackWidget(Static):
    class Activated(Message):
        def __init__(self, widget: "PackWidget") -> None:
            super().__init__()
            self.widget = widget

    def __init__(self) -> None:
        super().__init__(id="booster-pack", classes="booster-pack")
        self._interactive = False
        self.set_idle()

    def on_click(self, event: events.Click) -> None:
        if not self._interactive:
            return
        event.stop()
        self.post_message(self.Activated(self))

    def set_idle(self) -> None:
        self._interactive = True
        self.remove_class("pack-ready", "pack-open", "pack-empty")
        self.update(
            "\n".join(
                (
                    "  ╔════════════╗  ",
                    "  ║ ✦ MYSTIC ✦ ║  ",
                    "  ║  BOOSTER   ║  ",
                    "  ║ ────────── ║  ",
                    "  ║  LEGENDS   ║  ",
                    "  ║    PACK    ║  ",
                    "  ║    x5      ║  ",
                    "  ╚════════════╝  ",
                    "    CLICK TO BUY  ",
                )
            )
        )

    def hide_pack(self) -> None:
        self._interactive = False
        self.add_class("hidden")

    def show_pack(self) -> None:
        self.remove_class("hidden")

    def set_ready(self, remaining: int, total: int, pulse: bool = False) -> None:
        self.show_pack()
        self._interactive = True
        self.remove_class("pack-open", "pack-empty")
        if pulse:
            self.add_class("pack-ready")
        else:
            self.remove_class("pack-ready")
        self.update(
            "\n".join(
                (
                    "  ╔════════════╗  ",
                    "  ║ ✦ MYSTIC ✦ ║  ",
                    "  ║  BOOSTER   ║  ",
                    "  ║ ══ SEALED ═║  ",
                    "  ║  OPENINGS  ║  ",
                    f"  ║  {remaining:>2}/{total:<2} LEFT  ║  ",
                    "  ║   READY    ║  ",
                    "  ╚════════════╝  ",
                    "   CLICK TO OPEN  ",
                )
            )
        )

    def set_rip_progress(self, step: int, total_steps: int, total_cards: int) -> None:
        self.show_pack()
        self._interactive = True
        self.remove_class("pack-ready", "pack-empty")
        self.add_class("pack-open")
        capped = max(0, min(total_steps, step))
        tears = (
            "╔════════════╗",
            "╔════╦═══════╗",
            "╔═══╦══╦═════╗",
            "╔══╦══╦══╦═══╗",
            "╔═╦═╦═╦═╦═╦══╗",
            "╔╦╦╦╦╦╦╦╦╦╦╦╗",
        )
        seam = (
            "║            ║",
            "║╱╱╱   ╲╲╲╲╲║",
            "║╱╲╱╲ ╲╱╲╱╲║",
            "║╳╱╲╳╱╲╳╱╲║",
            "║╳╳╳╳╳╳╳╳╳║",
            "║╳╳╳╳╳╳╳╳╳║",
        )
        self.update(
            "\n".join(
                (
                    f"  {tears[capped]}  ",
                    f"  {seam[capped]}  ",
                    "  ║ ✦ MYSTIC ✦ ║  ",
                    "  ║  BOOSTER   ║  ",
                    "  ║  OPENING   ║  ",
                    "  ║  TEAR MORE ║  ",
                    "  ║            ║  ",
                    "  ╚════════════╝  ",
                    "   CLICK TO OPEN  ",
                )
            )
        )

    def set_tearing(self, frame: int, remaining: int, total: int) -> None:
        self.show_pack()
        self._interactive = False
        self.remove_class("pack-ready", "pack-empty")
        self.add_class("pack-open")
        tear = ("╔═════╦═════╗", "╔════╦═╦════╗", "╔═══╦═══╦═══╗")[frame % 3]
        seam = ("║╱╱╱╱╱║╲╲╲╲╲║", "║╲╲╲╲╲║╱╱╱╱╱║", "║╱╲╱╲╱║╲╱╲╱╲║")[frame % 3]
        self.update(
            "\n".join(
                (
                    f"  {tear}  ",
                    f"  {seam}  ",
                    "  ║ ✦ MYSTIC ✦ ║  ",
                    "  ║  BOOSTER   ║  ",
                    "  ║  TEARING!  ║  ",
                    f"  ║  {remaining:>2}/{total:<2} LEFT  ║  ",
                    "  ║   OPENING  ║  ",
                    "  ╚════════════╝  ",
                    "     TEARING...   ",
                )
            )
        )

    def set_open(self, remaining: int, total: int) -> None:
        self.show_pack()
        self._interactive = remaining > 0
        self.remove_class("pack-ready", "pack-empty")
        self.add_class("pack-open")
        prompt = "PULL NEXT" if remaining > 0 else "PACK DONE"
        self.update(
            "\n".join(
                (
                    "  ╔═══╦═══╦═══╗  ",
                    "  ║\\\\\\║///║\\\\\\║  ",
                    "  ║ ✦ MYSTIC ✦ ║  ",
                    "  ║  BOOSTER   ║  ",
                    "  ║  OPENED    ║  ",
                    f"  ║  {remaining:>2}/{total:<2} LEFT  ║  ",
                    "  ║   PULLING  ║  ",
                    "  ╚════════════╝  ",
                    f"   {prompt:^12} ",
                )
            )
        )

    def set_empty(self) -> None:
        self.show_pack()
        self._interactive = False
        self.remove_class("pack-ready", "pack-open")
        self.add_class("pack-empty")
        self.update(
            "\n".join(
                (
                    "   ╔══════════╗   ",
                    "   ║  EMPTY   ║   ",
                    "   ║ WRAPPER  ║   ",
                    "   ║   USED   ║   ",
                    "   ║          ║   ",
                    "   ║ CLICK TO ║   ",
                    "   ║ BUY NEW  ║   ",
                    "   ╚══════════╝   ",
                    "                  ",
                )
            )
        )