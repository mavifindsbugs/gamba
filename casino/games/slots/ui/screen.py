from __future__ import annotations

import asyncio
from random import Random

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.reactive import reactive
from textual.widgets import Button, Label

from casino.core.wallet import Wallet
from casino.games.base import GameScreen
from casino.games.slots.application.session import SpinOutcome, SlotSession
from casino.games.slots.domain.config import HoldAndSpinRule, SlotMachineConfig
from casino.games.slots.domain.engine import SlotEngine
from casino.games.slots.domain.models import BonusSymbolValue, SpinResult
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
        ("n", "lines_down", "Lines -"),
        ("m", "lines_up", "Lines +"),
        ("i", "toggle_overview", "Legend"),
        ("f", "toggle_font_fallback", "Fallback Font"),
        Binding("ctrl+shift+g", "secret_next_free_spin", "", show=False),
    ]

    bet: reactive[int] = reactive(0)
    active_lines: reactive[int] = reactive(1)
    spinning: reactive[bool] = reactive(False)
    fallback_icons: reactive[bool] = reactive(False)
    show_top_overview: reactive[bool] = reactive(False)

    def __init__(self, config: SlotMachineConfig, *args: object, **kwargs: object) -> None:
        super().__init__(*args, **kwargs)
        self._config = config
        self._session = SlotSession(
            engine=SlotEngine(config),
            wallet=Wallet(balance=0),
            bet=config.bet_presets[0],
        )
        self._sound_fx = SlotSoundFx()
        self._fx_random = Random()
        self._reels = [ReelWidget(i) for i in range(config.cols)]
        self._reel_symbol_rows: list[tuple[SymbolId, ...]] = [
            tuple(config.symbol_ids[0] for _ in range(config.rows))
            for _ in range(config.cols)
        ]
        self._reel_bonus_rows: list[tuple[tuple[str, str] | None, ...]] = [
            tuple(None for _ in range(config.rows))
            for _ in range(config.cols)
        ]
        self._pending_final_symbol_columns: list[tuple[SymbolId, ...]] | None = None
        self._pending_final_bonus_rows: list[tuple[tuple[str, str] | None, ...]] | None = None
        self._fast_forward_requested = False
        self._fast_forward_event: asyncio.Event | None = None
        self._spin_in_flight = False
        self.bet = self._session.bet
        self.active_lines = self._session.active_lines

    def compose(self) -> ComposeResult:
        control_buttons: list[Button] = [
            Button("Spin", id="spin-btn", variant="success"),
            Button("Bet +", id="bet-up", variant="default"),
            Button("Bet -", id="bet-down", variant="default"),
            Button("Lines +", id="lines-up", variant="default"),
            Button("Lines -", id="lines-down", variant="default"),
            Button("Legend", id="legend-toggle", variant="default"),
        ]
        if self._has_trigger_features():
            control_buttons.append(Button("?", id="secret-free-spin", variant="primary"))

        yield from super().compose()
        yield Vertical(
            Label(self._jackpot_overview_text(), id="jackpot-overview"),
            Label(self._symbol_legend_text(), id="symbol-legend"),
            Label(self._display_title_text(), id="slots-title"),
            Horizontal(*self._reels, id="reels-frame"),
            Label(self._bet_text(), id="bet-label"),
            Label(self._line_count_text(), id="line-count-label"),
            Label("Press s to spin", id="status-line"),
            Horizontal(
                *control_buttons,
                id="controls",
            ),
            WinOverlay(),
            id="slots-layout",
        )

    def on_mount(self) -> None:
        super().on_mount()
        self._session.sync_wallet(self.app.balance)
        self._apply_theme()
        self.set_interval(0.65, self._pulse_title)
        self._show_idle_symbols()
        self._clear_reel_line_overlays()
        self._sync_wager_controls()
        self._sync_jackpot_visibility()
        self._sync_symbol_legend_visibility()

    def _apply_theme(self) -> None:
        theme = self._config.theme

        self.set_styles(f"background: {theme.screen_background}; color: {theme.screen_foreground};")
        self.query_one("#game-header", Horizontal).set_styles(
            f"background: {theme.header_background}; border-bottom: wide {theme.header_border};"
        )
        self.query_one("#wallet-chip", Label).set_styles(f"color: {theme.wallet_color};")
        self.query_one("#slots-title", Label).set_styles(f"color: {theme.title_color};")
        self.query_one("#reels-frame", Horizontal).set_styles(
            f"border: double {theme.frame_border}; background: {theme.frame_background};"
        )
        self.query_one("#bet-label", Label).set_styles(f"color: {theme.bet_label_color};")
        self.query_one("#line-count-label", Label).set_styles(f"color: {theme.line_label_color};")
        self.query_one("#status-line", Label).set_styles(f"color: {theme.status_color};")
        self.query_one("#jackpot-overview", Label).set_styles(
            (
                f"color: {theme.line_label_color};"
                f" border: round {theme.header_border};"
                f" background: {theme.frame_background};"
            )
        )
        self.query_one("#symbol-legend", Label).set_styles(
            (
                f"color: {theme.screen_foreground};"
                f" border: round {theme.header_border};"
                f" background: {theme.frame_background};"
            )
        )
        self.query_one(WinOverlay).set_styles(
            (
                f"border: double {theme.win_overlay_border};"
                f" background: {theme.win_overlay_background} 80%;"
                f" color: {theme.win_overlay_color};"
            )
        )

        for reel in self._reels:
            reel.set_base_style(theme.reel_border, theme.reel_background)

    def watch_bet(self, bet: int) -> None:
        if not self.is_mounted:
            return
        self.query_one("#bet-label", Label).update(self._bet_text())
        self._update_jackpot_overview()
        self._update_symbol_legend()

    def watch_active_lines(self, active_lines: int) -> None:
        if not self.is_mounted:
            return
        self.query_one("#line-count-label", Label).update(self._line_count_text())
        self.query_one("#bet-label", Label).update(self._bet_text())
        self._update_jackpot_overview()
        self._update_symbol_legend()

    def watch_spinning(self, spinning: bool) -> None:
        if not self.is_mounted:
            return
        spin_button = self.query_one("#spin-btn", Button)
        spin_button.disabled = False
        spin_button.label = "Fast" if spinning else "Spin"
        self._sync_wager_controls()
        frame = self.query_one("#reels-frame", Horizontal)
        theme = self._config.theme
        if spinning:
            for reel in self._reels:
                reel.clear_win_classes()
            self._clear_reel_line_overlays()
            frame.add_class("spinning")
            frame.set_styles(
                f"border: double {theme.frame_spinning_border}; background: {theme.frame_spinning_background};"
            )
        else:
            frame.remove_class("spinning")
            frame.set_styles(f"border: double {theme.frame_border}; background: {theme.frame_background};")

    def watch_fallback_icons(self, use_fallback: bool) -> None:
        if not self.is_mounted:
            return
        self._set_status(f"Fallback font {'ON' if use_fallback else 'OFF'}")
        self._update_jackpot_overview()
        self._update_symbol_legend()
        self._render_all_reels()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "spin-btn":
            self.action_spin()
            return

        actions = {
            "bet-up": self.action_bet_up,
            "bet-down": self.action_bet_down,
            "lines-up": self.action_lines_up,
            "lines-down": self.action_lines_down,
            "legend-toggle": self.action_toggle_overview,
            "secret-free-spin": self.action_secret_next_free_spin,
        }
        action = actions.get(event.button.id or "")
        if action:
            action()

    def action_spin(self) -> None:
        if self._spin_in_flight:
            self._request_fast_forward()
            return
        if not self._session.can_spin():
            self._set_status(f"Need ${self._session.total_bet:,} total bet for this spin")
            return

        self._spin_in_flight = True
        self.run_worker(self._run_spin(), exclusive=True)

    async def _run_spin(self) -> None:

        self._fast_forward_requested = False
        self._fast_forward_event = asyncio.Event()
        self.spinning = True
        self._sound_fx.spin_start()
        self._sound_fx.spin_loop()
        try:
            was_bonus_round = self._session.in_bonus_round
            locked_row_masks = [
                tuple(label is not None for label in bonus_rows)
                for bonus_rows in self._reel_bonus_rows
            ]
            outcome = self._session.spin()
            self.app.balance = outcome.wallet_after.balance
            self.balance = outcome.wallet_after.balance

            feature_event_triggered = (
                (outcome.result.bonus_triggered and not was_bonus_round)
                or outcome.result.free_spins_awarded > 0
                or (was_bonus_round and outcome.result.bonus_new_symbols > 0)
            )

            if outcome.result.bonus_triggered:
                bonus_columns, bonus_rows = self._build_final_bonus_display(outcome.result)
                self._pending_final_symbol_columns = bonus_columns
                self._pending_final_bonus_rows = bonus_rows
            else:
                self._pending_final_symbol_columns = None
                self._pending_final_bonus_rows = None

            await self._animate_all_reels(
                outcome.result,
                preserve_locked_rows=locked_row_masks if was_bonus_round else None,
            )
            self._sound_fx.stop_spin_loop()
            if feature_event_triggered:
                self._sound_fx.feature_trigger()

            if outcome.result.bonus_triggered:
                is_big = outcome.payout >= self._config.big_win_threshold * self.bet
                await self._animate_winning_lines(outcome.result)
                self._set_status(self._spin_status_message(outcome))
            elif outcome.payout > 0:
                is_big = outcome.result.total_multiplier >= self._config.big_win_threshold
                if not feature_event_triggered:
                    self._sound_fx.win(big=is_big)
                await self._animate_winning_lines(outcome.result)
                self._set_status(self._spin_status_message(outcome))
                label = (
                    f"BIG WIN!\nX{outcome.result.total_multiplier}   +${outcome.payout:,}"
                    if is_big
                    else f"WIN!\nX{outcome.result.total_multiplier}   +${outcome.payout:,}"
                )
                self.query_one(WinOverlay).show(label, big=is_big)
            else:
                self._clear_reel_line_overlays()
                self._set_status(self._spin_status_message(outcome))
        finally:
            self._pending_final_symbol_columns = None
            self._pending_final_bonus_rows = None
            self._fast_forward_event = None
            self._spin_in_flight = False
            self.spinning = False
            self.query_one("#bet-label", Label).update(self._bet_text())

    async def _animate_all_reels(
        self,
        result: SpinResult,
        preserve_locked_rows: list[tuple[bool, ...]] | None = None,
    ) -> None:
        final_columns = (
            self._pending_final_symbol_columns
            if self._pending_final_symbol_columns is not None
            else self._result_to_symbol_columns(result)
        )
        await asyncio.gather(*(
            self._animate_reel(
                index,
                final_columns[index],
                20 + index * 7,
                self._pending_final_bonus_rows[index] if self._pending_final_bonus_rows else None,
                preserve_locked_rows[index] if preserve_locked_rows is not None else None,
            )
            for index in range(self._config.cols)
        ))

    async def _animate_reel(
        self,
        reel_index: int,
        final_symbols: tuple[SymbolId, ...],
        ticks: int,
        final_bonus_labels: tuple[tuple[str, str] | None, ...] | None,
        preserve_locked_rows: tuple[bool, ...] | None,
    ) -> None:
        if preserve_locked_rows is not None:
            await self._animate_bonus_reel(
                reel_index,
                final_symbols,
                ticks,
                final_bonus_labels,
                preserve_locked_rows,
            )
            return

        # Feed one symbol per tick into the reel window so symbols visibly move each step.
        ticks = max(ticks, self._config.rows)
        incoming_symbols = [
            self._pick_weighted_symbol()
            for _ in range(ticks - self._config.rows)
        ] + list(reversed(final_symbols))

        current_window = list(self._reel_symbol_rows[reel_index])

        for step, incoming in enumerate(incoming_symbols):
            if self._fast_forward_requested:
                self._set_reel_symbols(
                    reel_index,
                    final_symbols,
                    bonus_labels_override=final_bonus_labels,
                )
                break
            current_window = [incoming] + current_window[:-1]
            is_last_tick = step == len(incoming_symbols) - 1
            if is_last_tick and final_bonus_labels is not None:
                self._set_reel_symbols(
                    reel_index,
                    tuple(current_window),
                    bonus_labels_override=final_bonus_labels,
                )
            else:
                self._set_reel_symbols(reel_index, tuple(current_window))
            if step % 3 == 0:
                self._sound_fx.reel_spin(reel_index)
            phase = step / max(1, ticks - 1)
            if await self._pause_for_fast_forward(0.06 + (phase**2.5) * 0.26):
                self._set_reel_symbols(
                    reel_index,
                    final_symbols,
                    bonus_labels_override=final_bonus_labels,
                )
                break

        self._reels[reel_index].bump()
        self._sound_fx.reel_stop(reel_index)

    async def _animate_bonus_reel(
        self,
        reel_index: int,
        final_symbols: tuple[SymbolId, ...],
        ticks: int,
        final_bonus_labels: tuple[tuple[str, str] | None, ...] | None,
        preserve_locked_rows: tuple[bool, ...],
    ) -> None:
        ticks = max(ticks, 8)
        current_symbols = list(self._reel_symbol_rows[reel_index])
        current_bonus = list(self._reel_bonus_rows[reel_index])

        for step in range(ticks):
            if self._fast_forward_requested:
                self._set_reel_symbols(
                    reel_index,
                    final_symbols,
                    bonus_labels_override=final_bonus_labels,
                )
                break
            is_last_tick = step == ticks - 1
            next_symbols = list(current_symbols)
            next_bonus = list(current_bonus)

            for row in range(self._config.rows):
                if row < len(preserve_locked_rows) and preserve_locked_rows[row]:
                    continue

                symbol = final_symbols[row] if is_last_tick else self._pick_weighted_symbol()
                next_symbols[row] = symbol
                if is_last_tick and final_bonus_labels is not None:
                    next_bonus[row] = final_bonus_labels[row]
                else:
                    next_bonus[row] = self._sample_bonus_label(symbol)

            current_symbols = next_symbols
            current_bonus = next_bonus
            self._set_reel_symbols(
                reel_index,
                tuple(current_symbols),
                bonus_labels_override=tuple(current_bonus),
            )
            if step % 2 == 0:
                self._sound_fx.reel_spin(reel_index)
            phase = step / max(1, ticks - 1)
            if await self._pause_for_fast_forward(0.05 + (phase**2.2) * 0.18):
                self._set_reel_symbols(
                    reel_index,
                    final_symbols,
                    bonus_labels_override=final_bonus_labels,
                )
                break

        self._reels[reel_index].bump()
        self._sound_fx.reel_stop(reel_index)

    def action_bet_up(self) -> None:
        if self.spinning:
            return
        if self._session.wager_locked:
            self._set_status("Bet and lines are locked during feature rounds")
            return
        self._session.adjust_bet_preset(1)
        self.bet = self._session.bet

    def action_bet_down(self) -> None:
        if self.spinning:
            return
        if self._session.wager_locked:
            self._set_status("Bet and lines are locked during feature rounds")
            return
        self._session.adjust_bet_preset(-1)
        self.bet = self._session.bet

    def action_lines_up(self) -> None:
        if self.spinning:
            return
        if self._session.wager_locked:
            self._set_status("Bet and lines are locked during feature rounds")
            return
        self._session.adjust_active_lines(1)
        self.active_lines = self._session.active_lines

    def action_lines_down(self) -> None:
        if self.spinning:
            return
        if self._session.wager_locked:
            self._set_status("Bet and lines are locked during feature rounds")
            return
        self._session.adjust_active_lines(-1)
        self.active_lines = self._session.active_lines

    def action_toggle_font_fallback(self) -> None:
        if not self.spinning:
            self.fallback_icons = not self.fallback_icons

    def action_toggle_overview(self) -> None:
        self.show_top_overview = not self.show_top_overview

    def action_secret_next_free_spin(self) -> None:
        if self.spinning:
            return
        if not self._has_trigger_features():
            return
        self._session.arm_guaranteed_next_free_spin()
        self._set_status("Secret primed: next spin guarantees a bonus trigger")

    def _show_idle_symbols(self) -> None:
        ids = self._config.symbol_ids
        n = len(ids)
        for idx in range(self._config.cols):
            col_symbols = tuple(ids[(idx + row) % n] for row in range(self._config.rows))
            self._set_reel_symbols(idx, col_symbols)

    def _apply_win_highlights(self, result: SpinResult) -> None:
        classes_by_col: dict[int, set[str]] = {c: set() for c in range(self._config.cols)}
        for win in result.wins:
            css_class = WIN_CSS_CLASS.get(win.symbol)
            if css_class is None:
                continue
            positions = self._winning_positions(win.payline_index, win.match_count)
            for _, col in positions:
                classes_by_col[col].add(css_class)

        for col, reel in enumerate(self._reels):
            reel.apply_win_classes(classes_by_col[col])

    def _result_to_symbol_columns(self, result: SpinResult) -> list[tuple[SymbolId, ...]]:
        return [
            tuple(result.grid[row][col] for row in range(self._config.rows))
            for col in range(self._config.cols)
        ]

    def _set_reel_symbols(
        self,
        reel_index: int,
        symbols: tuple[SymbolId, ...],
        bonus_labels_override: tuple[tuple[str, str] | None, ...] | None = None,
    ) -> None:
        self._reel_symbol_rows[reel_index] = symbols
        bonus_labels = (
            bonus_labels_override
            if bonus_labels_override is not None
            else tuple(self._sample_bonus_label(symbol) for symbol in symbols)
        )
        self._reel_bonus_rows[reel_index] = bonus_labels
        self._reels[reel_index].symbols = tuple(self._glyph(symbol) for symbol in symbols)
        self._reels[reel_index].set_bonus_labels(bonus_labels)

    def _render_all_reels(self) -> None:
        for reel_index, symbols in enumerate(self._reel_symbol_rows):
            self._reels[reel_index].symbols = tuple(self._glyph(symbol) for symbol in symbols)
            self._reels[reel_index].set_bonus_labels(self._reel_bonus_rows[reel_index])

    def _sample_bonus_label(self, symbol: SymbolId) -> tuple[str, str] | None:
        rule = self._bonus_rule_for_symbol(symbol)
        if rule is None:
            return None
        tier = self._fx_random.choices(
            list(rule.jackpot_tiers),
            weights=[tier.weight for tier in rule.jackpot_tiers],
            k=1,
        )[0]
        amount = tier.resolve_amount(total_bet=self._session.total_bet)
        return self._format_reel_amount(amount), tier.color

    @staticmethod
    def _format_reel_amount(amount: int) -> str:
        if amount < 10_000:
            return f"${amount}"
        return f"${amount // 1000}K"

    def _update_jackpot_overview(self) -> None:
        self.query_one("#jackpot-overview", Label).update(self._jackpot_overview_text())

    def _update_symbol_legend(self) -> None:
        self.query_one("#symbol-legend", Label).update(self._symbol_legend_text())

    def _jackpot_overview_text(self) -> Text:
        rules = self._config.features.hold_and_spin_rules
        if not rules:
            return Text()

        text = Text()
        first_entry = True
        for rule in rules:
            symbol = self._glyph(rule.trigger_symbol)
            for tier in rule.jackpot_tiers:
                amount = tier.resolve_amount(total_bet=self._session.total_bet)
                if not first_entry:
                    text.append("   |   ", style="#78b58b")
                first_entry = False
                text.append(f"{symbol} ")
                text.append(f"{tier.name.upper()} ", style=f"bold {tier.color}")
                text.append(f"${amount:,}", style=f"bold {tier.color}")

            text.justify = "center"

        return text

    def _symbol_legend_text(self) -> Text:
        # Compact casino-style legend: regular symbols show 3/4/5 payouts,
        # special symbols show short behavior tags.
        special_symbols = {
            rule.symbol
            for rule in self._config.features.wild_rules
        }
        special_symbols.update(
            rule.trigger_symbol
            for rule in self._config.features.free_spin_rules
        )
        special_symbols.update(
            rule.trigger_symbol
            for rule in self._config.features.hold_and_spin_rules
        )

        regular_entries: list[str] = []
        for weighted_symbol in sorted(self._config.symbols, key=lambda ws: ws.payouts[2], reverse=True):
            if weighted_symbol.symbol in special_symbols:
                continue
            p3, p4, p5 = weighted_symbol.payouts
            regular_entries.append(f"{self._glyph(weighted_symbol.symbol)} {p3}/{p4}/{p5}")

        special_entries: list[str] = []
        for rule in self._config.features.free_spin_rules:
            awards = "/".join(str(spins) for _, spins in rule.awards)
            thresholds = "/".join(str(count) for count, _ in rule.awards)
            special_entries.append(
                f"{self._glyph(rule.trigger_symbol)} FS {thresholds}->{awards}"
            )
        for rule in self._config.features.wild_rules:
            special_entries.append(f"{self._glyph(rule.symbol)} WILD")
        for rule in self._config.features.hold_and_spin_rules:
            special_entries.append(
                f"{self._glyph(rule.trigger_symbol)} BONUS {rule.trigger_count}+"
            )

        def _balanced_line(entries: list[str], columns: int = 4) -> list[str]:
            if not entries:
                return []

            width = max(12, max(len(entry) for entry in entries) + 2)
            rows: list[str] = []
            for offset in range(0, len(entries), columns):
                row = entries[offset:offset + columns]
                cells = [entry.center(width) for entry in row]
                rows.append("".join(cells).rstrip())
            return rows

        lines: list[str] = []
        lines.extend(_balanced_line(regular_entries))
        lines.extend(_balanced_line(special_entries))

        return Text("\n".join(lines), justify="center")

    def watch_show_top_overview(self, _: bool) -> None:
        if not self.is_mounted:
            return
        self._sync_symbol_legend_visibility()

    def _sync_jackpot_visibility(self) -> None:
        overview = self.query_one("#jackpot-overview", Label)
        always_show = bool(self._config.features.hold_and_spin_rules)
        if always_show:
            overview.remove_class("hidden")
            self._update_jackpot_overview()
        else:
            overview.add_class("hidden")

    def _sync_symbol_legend_visibility(self) -> None:
        legend = self.query_one("#symbol-legend", Label)
        if self.show_top_overview:
            legend.remove_class("hidden")
            self._update_symbol_legend()
        else:
            legend.add_class("hidden")

    def _bonus_rule_for_symbol(self, symbol: SymbolId) -> HoldAndSpinRule | None:
        for rule in self._config.features.hold_and_spin_rules:
            if rule.trigger_symbol == symbol:
                return rule
        return None

    def _build_final_bonus_display(
        self,
        result: SpinResult,
    ) -> tuple[list[tuple[SymbolId, ...]], list[tuple[tuple[str, str] | None, ...]]]:
        # Build final bonus symbols + labels from exact locked positions.
        final_grid = [list(row) for row in result.grid]
        result_rows: list[tuple[tuple[str, str] | None, ...]] = []
        labels_by_position: dict[tuple[int, int], tuple[str, str]] = {}
        symbol_by_position: dict[tuple[int, int], SymbolId] = {}
        for value in result.bonus_values:
            if value.position is None:
                continue
            labels_by_position[value.position] = (self._format_reel_amount(value.amount), value.color)
            symbol_by_position[value.position] = value.symbol

        for (row, col), symbol in symbol_by_position.items():
            if 0 <= row < self._config.rows and 0 <= col < self._config.cols:
                final_grid[row][col] = symbol

        for col in range(self._config.cols):
            labels: list[tuple[str, str] | None] = [None for _ in range(self._config.rows)]
            for row in range(self._config.rows):
                labels[row] = labels_by_position.get((row, col))
            result_rows.append(tuple(labels))

        # Fallback path for old results without position metadata.
        if not labels_by_position and result.bonus_values:
            flat_values = list(result.bonus_values)
            flat_values.sort(key=lambda value: value.amount, reverse=True)
            for col in range(self._config.cols):
                symbols = [final_grid[row][col] for row in range(self._config.rows)]
                labels = list(result_rows[col])
                for row, symbol in enumerate(symbols):
                    if not flat_values:
                        break
                    if symbol != flat_values[0].symbol:
                        continue
                    value = flat_values.pop(0)
                    labels[row] = (self._format_reel_amount(value.amount), value.color)
                result_rows[col] = tuple(labels)

        final_columns = [
            tuple(final_grid[row][col] for row in range(self._config.rows))
            for col in range(self._config.cols)
        ]

        return final_columns, result_rows

    def _pick_weighted_symbol(self) -> SymbolId:
        return self._fx_random.choices(
            self._config.symbol_ids,
            weights=self._config.weights,
            k=1,
        )[0]

    def _glyph(self, symbol: SymbolId) -> str:
        ws = self._config.symbol_by_id(symbol)
        return ws.fallback_glyph if self.fallback_icons else ws.display_glyph

    def _set_status(self, message: str) -> None:
        self.query_one("#status-line", Label).update(message)

    def _line_count_text(self) -> str:
        return f"Lines {self.active_lines}/{len(self._config.paylines)}"

    def _bet_text(self) -> str:
        free_spins = self._session.free_spins_remaining
        if free_spins > 0:
            return (
                f"Bet/Line ${self.bet:,}   Total ${self._session.total_bet:,}"
                f"   Free Spins {free_spins}"
            )
        return f"Bet/Line ${self.bet:,}   Total ${self._session.total_bet:,}"

    def _sync_wager_controls(self) -> None:
        locked = self.spinning or self._session.wager_locked
        self.query_one("#bet-up", Button).disabled = locked
        self.query_one("#bet-down", Button).disabled = locked
        self.query_one("#lines-up", Button).disabled = locked
        self.query_one("#lines-down", Button).disabled = locked

    def _spin_status_message(self, outcome: SpinOutcome) -> str:
        cost_text = "FREE SPIN" if outcome.used_free_spin else f"-${outcome.spin_cost:,}"
        if outcome.result.bonus_active:
            return (
                f"Hold&Spin: {outcome.result.bonus_locked_symbols} locked, "
                f"+{outcome.result.bonus_new_symbols} new, "
                f"{outcome.result.bonus_respins_left} respins left"
            )
        if outcome.result.bonus_completed:
            return (
                f"Hold&Spin: {outcome.result.bonus_initial_symbols}->{outcome.result.bonus_locked_symbols}"
                f" clovers in {outcome.result.bonus_respins_played} respins,"
                f" +${outcome.result.bonus_payout:,}"
            )

        base = (
            f"Win x{outcome.result.total_multiplier}! +${outcome.payout:,}"
            if outcome.payout > 0
            else f"No win. {cost_text}."
        )
        extras: list[str] = []
        expanding_symbol = self._active_expanding_symbol(outcome.result)
        if expanding_symbol is not None:
            extras.append(f"expanding {self._glyph(expanding_symbol)}")
        if outcome.free_spins_awarded > 0:
            extras.append(f"+{outcome.free_spins_awarded} free spins")
        if outcome.free_spins_remaining > 0:
            extras.append(f"{outcome.free_spins_remaining} free spins left")
        if not extras:
            return base
        return f"{base} ({', '.join(extras)})"

    @staticmethod
    def _active_expanding_symbol(result: SpinResult) -> SymbolId | None:
        for key, state in result.feature_states.items():
            if not key.startswith("free_spins:"):
                continue
            if state.get("effect_kind") != "expanding_symbol":
                continue
            symbol_value = state.get("expanding_symbol")
            if not isinstance(symbol_value, str):
                continue
            try:
                return SymbolId(symbol_value)
            except ValueError:
                continue
        return None

    def _has_trigger_features(self) -> bool:
        features = self._config.features
        return bool(features.free_spin_rules or features.hold_and_spin_rules)

    def _clear_reel_line_overlays(self) -> None:
        empty = tuple(("none", " ", " ") for _ in range(self._config.rows))
        for reel in self._reels:
            reel.set_line_overlays(empty)

    def _winning_positions(self, payline_index: int, match_count: int) -> tuple[tuple[int, int], ...]:
        payline = next((p for p in self._config.paylines if p.index == payline_index), None)
        if payline is None:
            return ()
        ordered = tuple(sorted(payline.positions, key=lambda pos: pos[1]))
        return ordered[:match_count]

    def _show_winning_line_overlay(self, winning_lines: dict[int, int]) -> None:
        overlays_by_col = [
            [["none", " ", " "] for _ in range(self._config.rows)]
            for _ in range(self._config.cols)
        ]

        def connector(from_row: int, to_row: int) -> str:
            if to_row > from_row:
                return "╲"
            if to_row < from_row:
                return "╱"
            return "─"

        def apply_state(cell: list[str], state: str) -> None:
            if state == "win" or cell[0] == "none":
                cell[0] = state

        def apply_marker(cell: list[str], marker_index: int, marker: str, state: str) -> None:
            if state == "win" or cell[marker_index] == " ":
                cell[marker_index] = marker

        for payline_index, match_count in winning_lines.items():
            if payline_index >= self.active_lines:
                continue
            positions = self._winning_positions(payline_index, match_count)
            if not positions:
                continue
            state = "win"
            for pos_idx, (row, col) in enumerate(positions):
                current_cell = overlays_by_col[col][row]
                apply_state(current_cell, state)
                if pos_idx > 0:
                    prev_row, prev_col = positions[pos_idx - 1]
                    segment = connector(prev_row, row)
                    prev_cell = overlays_by_col[prev_col][prev_row]
                    apply_marker(prev_cell, 2, segment, state)
                    apply_marker(current_cell, 1, segment, state)

        for col, reel in enumerate(self._reels):
            reel.set_line_overlays(
                tuple((state, left, right) for state, left, right in overlays_by_col[col])
            )

    async def _animate_winning_lines(self, result: SpinResult) -> None:
        if not result.wins:
            self._clear_reel_line_overlays()
            return

        if self._fast_forward_requested:
            winning_lines = {w.payline_index: w.match_count for w in result.wins}
            self._show_winning_line_overlay(winning_lines)
            self._apply_win_highlights(result)
            return

        winning_lines = {w.payline_index: w.match_count for w in result.wins}
        paylines = tuple(sorted(winning_lines))

        for _ in range(2):
            for payline_index in paylines:
                self._show_winning_line_overlay({payline_index: winning_lines[payline_index]})
                if await self._pause_for_fast_forward(0.14):
                    self._show_winning_line_overlay(winning_lines)
                    self._apply_win_highlights(result)
                    return
                self._clear_reel_line_overlays()
                if await self._pause_for_fast_forward(0.08):
                    self._show_winning_line_overlay(winning_lines)
                    self._apply_win_highlights(result)
                    return

        self._show_winning_line_overlay(winning_lines)
        self._apply_win_highlights(result)

    def _game_title(self) -> str:
        return self._config.name

    def _display_title_text(self) -> str:
        return self._config.name

    def _pulse_title(self) -> None:
        title = self.query_one("#slots-title", Label)
        title.toggle_class("title-glow")
        glow = "title-glow" in title.classes
        color = self._config.theme.title_glow_color if glow else self._config.theme.title_color
        title.set_styles(f"color: {color};")

    def _request_fast_forward(self) -> None:
        self._fast_forward_requested = True
        if self._fast_forward_event is not None:
            self._fast_forward_event.set()

    async def _pause_for_fast_forward(self, duration: float) -> bool:
        if self._fast_forward_requested:
            return True
        if self._fast_forward_event is None:
            await asyncio.sleep(duration)
            return self._fast_forward_requested
        try:
            await asyncio.wait_for(self._fast_forward_event.wait(), timeout=duration)
            return True
        except TimeoutError:
            return self._fast_forward_requested
