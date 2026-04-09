from __future__ import annotations

from random import Random

from casino.games.slots.domain.config import HoldAndSpinRule, JackpotTier, SlotMachineConfig
from casino.games.slots.domain.models import BonusSymbolValue, Grid, SpinResult, WinLine
from casino.games.slots.domain.symbols import SymbolId


class SlotEngine:
    def __init__(self, config: SlotMachineConfig, *, seed: int | None = None) -> None:
        self._config = config
        self._random = Random(seed)

    def spin(self, active_line_count: int | None = None, total_bet: int = 1) -> SpinResult:
        grid = self._roll_grid()
        wins = self._evaluate_paylines(grid, active_line_count)
        total_multiplier = sum(w.multiplier for w in wins)
        free_spins_awarded = self._evaluate_free_spins(grid)

        (
            bonus_triggered,
            bonus_active,
            bonus_trigger_symbol,
            bonus_initial_symbols,
            bonus_values,
            bonus_respins_left,
        ) = self._start_hold_and_spin(grid, total_bet=total_bet)

        return SpinResult(
            grid=grid,
            wins=wins,
            total_multiplier=total_multiplier,
            free_spins_awarded=free_spins_awarded,
            bonus_triggered=bonus_triggered,
            bonus_payout=0,
            bonus_locked_symbols=len(bonus_values),
            bonus_initial_symbols=bonus_initial_symbols,
            bonus_respins_played=0,
            bonus_respins_left=bonus_respins_left,
            bonus_active=bonus_active,
            bonus_completed=False,
            bonus_trigger_symbol=bonus_trigger_symbol,
            bonus_values=bonus_values,
        )

    def respin_hold_and_spin(
        self,
        *,
        rule: HoldAndSpinRule,
        locked_values: tuple[BonusSymbolValue, ...],
        initial_symbols: int,
        respins_left: int,
        respins_played: int,
        total_bet: int,
    ) -> SpinResult:
        locked_by_position: dict[tuple[int, int], BonusSymbolValue] = {
            value.position: value
            for value in locked_values
            if value.position is not None
        }

        new_values: list[BonusSymbolValue] = []
        display_grid = [
            [self._pick_symbol_excluding(rule.trigger_symbol) for _ in range(self._config.cols)]
            for _ in range(self._config.rows)
        ]
        for row in range(self._config.rows):
            for col in range(self._config.cols):
                position = (row, col)
                if position in locked_by_position:
                    continue
                if self._random.random() >= rule.respin_hit_rate:
                    continue
                value = self._make_bonus_value(rule, row=row, col=col, total_bet=total_bet)
                locked_by_position[position] = value
                new_values.append(value)

        respins_played += 1
        if new_values:
            respins_left = rule.respins
        else:
            respins_left = max(0, respins_left - 1)

        board_full = len(locked_by_position) >= self._config.rows * self._config.cols
        completed = respins_left == 0 or board_full

        for row, col in locked_by_position:
            display_grid[row][col] = rule.trigger_symbol
        grid: Grid = tuple(tuple(row) for row in display_grid)

        final_values = tuple(
            locked_by_position[position]
            for position in sorted(locked_by_position)
        )
        payout = sum(value.amount for value in final_values) if completed else 0

        return SpinResult(
            grid=grid,
            wins=(),
            total_multiplier=0,
            free_spins_awarded=0,
            bonus_triggered=True,
            bonus_payout=payout,
            bonus_locked_symbols=len(final_values),
            bonus_initial_symbols=initial_symbols,
            bonus_respins_played=respins_played,
            bonus_respins_left=respins_left,
            bonus_new_symbols=len(new_values),
            bonus_active=not completed,
            bonus_completed=completed,
            bonus_trigger_symbol=rule.trigger_symbol,
            bonus_values=final_values,
        )

    def _roll_grid(self) -> Grid:
        return tuple(
            tuple(self._pick_symbol() for _ in range(self._config.cols))
            for _ in range(self._config.rows)
        )

    def _pick_symbol(self) -> SymbolId:
        return self._random.choices(
            self._config.symbol_ids,
            weights=self._config.weights,
            k=1,
        )[0]

    def _pick_symbol_excluding(self, excluded: SymbolId) -> SymbolId:
        symbol_ids = [symbol_id for symbol_id in self._config.symbol_ids if symbol_id != excluded]
        weights = [
            weight
            for symbol_id, weight in zip(self._config.symbol_ids, self._config.weights)
            if symbol_id != excluded
        ]
        return self._random.choices(symbol_ids, weights=weights, k=1)[0]

    def _evaluate_paylines(
        self,
        grid: Grid,
        active_line_count: int | None = None,
    ) -> tuple[WinLine, ...]:
        wins: list[WinLine] = []
        paylines = tuple(sorted(self._config.paylines, key=lambda p: p.index))
        if active_line_count is not None:
            active_line_count = max(1, min(active_line_count, len(paylines)))
            paylines = paylines[:active_line_count]

        for payline in paylines:
            symbols_on_line = [grid[row][col] for row, col in payline.positions]
            winning_symbol, match_count, multiplier = self._best_line_match(symbols_on_line)
            if winning_symbol is not None and match_count >= 3:
                wins.append(
                    WinLine(
                        symbol=winning_symbol,
                        payline_index=payline.index,
                        match_count=match_count,
                        multiplier=multiplier,
                    )
                )
        return tuple(wins)

    def _best_line_match(self, symbols_on_line: list[SymbolId]) -> tuple[SymbolId | None, int, int]:
        best_symbol: SymbolId | None = None
        best_count = 0
        best_multiplier = 0

        candidates = set(symbols_on_line)
        candidates.update(
            symbol.symbol
            for symbol in self._config.symbols
            if symbol.symbol not in self._wild_symbol_set()
        )

        for candidate in candidates:
            if candidate in self._wild_symbol_set():
                continue
            count = self._count_left_to_right_match(symbols_on_line, candidate)
            if count < 3:
                continue
            multiplier = self._config.symbol_by_id(candidate).payout_for_count(min(count, 5))
            if multiplier > best_multiplier or (multiplier == best_multiplier and count > best_count):
                best_symbol = candidate
                best_count = count
                best_multiplier = multiplier

        for wild_symbol in self._wild_symbol_set():
            count = self._count_exact_left_to_right(symbols_on_line, wild_symbol)
            if count < 3:
                continue
            multiplier = self._config.symbol_by_id(wild_symbol).payout_for_count(min(count, 5))
            if multiplier > best_multiplier or (multiplier == best_multiplier and count > best_count):
                best_symbol = wild_symbol
                best_count = count
                best_multiplier = multiplier

        return best_symbol, best_count, best_multiplier

    def _count_left_to_right_match(self, symbols_on_line: list[SymbolId], candidate: SymbolId) -> int:
        match_count = 0
        for symbol in symbols_on_line:
            if symbol == candidate or self._wild_substitutes(symbol, candidate):
                match_count += 1
                continue
            break
        return match_count

    @staticmethod
    def _count_exact_left_to_right(symbols_on_line: list[SymbolId], target: SymbolId) -> int:
        match_count = 0
        for symbol in symbols_on_line:
            if symbol != target:
                break
            match_count += 1
        return match_count

    def _wild_symbol_set(self) -> set[SymbolId]:
        return {rule.symbol for rule in self._config.features.wild_rules}

    def _wild_substitutes(self, wild_symbol: SymbolId, candidate: SymbolId) -> bool:
        for rule in self._config.features.wild_rules:
            if rule.symbol == wild_symbol:
                return candidate not in rule.does_not_substitute
        return False

    def _evaluate_free_spins(self, grid: Grid) -> int:
        total_awarded = 0
        for rule in self._config.features.free_spin_rules:
            if rule.anywhere:
                count = sum(
                    1
                    for row in grid
                    for symbol in row
                    if symbol == rule.trigger_symbol
                )
            else:
                count = sum(1 for row in grid if row[0] == rule.trigger_symbol)
            total_awarded += rule.awarded_for_count(count)
        return total_awarded

    def _start_hold_and_spin(
        self,
        grid: Grid,
        *,
        total_bet: int,
    ) -> tuple[bool, bool, SymbolId | None, int, tuple[BonusSymbolValue, ...], int]:
        for rule in self._config.features.hold_and_spin_rules:
            locked_positions = [
                (row, col)
                for row in range(self._config.rows)
                for col in range(self._config.cols)
                if grid[row][col] == rule.trigger_symbol
            ]
            if len(locked_positions) < rule.trigger_count:
                continue

            values = tuple(
                self._make_bonus_value(rule, row=row, col=col, total_bet=total_bet)
                for row, col in sorted(locked_positions)
            )
            return True, True, rule.trigger_symbol, len(values), values, rule.respins

        return False, False, None, 0, (), 0

    def hold_and_spin_rule_for_symbol(self, symbol: SymbolId) -> HoldAndSpinRule | None:
        for rule in self._config.features.hold_and_spin_rules:
            if rule.trigger_symbol == symbol:
                return rule
        return None

    def _make_bonus_value(
        self,
        rule: HoldAndSpinRule,
        *,
        row: int,
        col: int,
        total_bet: int,
    ) -> BonusSymbolValue:
        tier = self._pick_jackpot_tier(rule)
        return BonusSymbolValue(
            symbol=rule.trigger_symbol,
            tier_name=tier.name,
            amount=tier.resolve_amount(total_bet=total_bet),
            color=tier.color,
            position=(row, col),
        )

    def _pick_jackpot_tier(self, rule: HoldAndSpinRule) -> JackpotTier:
        return self._random.choices(
            list(rule.jackpot_tiers),
            weights=[tier.weight for tier in rule.jackpot_tiers],
            k=1,
        )[0]
