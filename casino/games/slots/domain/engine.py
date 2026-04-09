from __future__ import annotations

from random import Random

from casino.games.slots.domain.config import FreeSpinRule, HoldAndSpinRule, JackpotTier, SlotMachineConfig
from casino.games.slots.domain.models import BonusSymbolValue, Grid, SpinResult, WinLine
from casino.games.slots.domain.symbols import SymbolId


class SlotEngine:
    def __init__(self, config: SlotMachineConfig, *, seed: int | None = None) -> None:
        self._config = config
        self._random = Random(seed)

    def spin(
        self,
        active_line_count: int | None = None,
        total_bet: int = 1,
        free_spin_feature_state: dict[str, str | int | bool] | None = None,
    ) -> SpinResult:
        grid = self._roll_grid()
        grid, pre_feature_states = self._apply_trigger_symbol_reel_expansion(grid)
        free_spins_awarded, triggered_feature_states = self._evaluate_free_spins(grid)

        feature_states = dict(pre_feature_states)
        for key, state in triggered_feature_states.items():
            merged = dict(feature_states.get(key, {}))
            merged.update(state)
            feature_states[key] = merged
        display_grid = grid
        if free_spin_feature_state is not None:
            display_grid, live_effect_state = self._apply_free_spin_round_effects(
                grid,
                free_spin_feature_state,
            )
            feature_key = free_spin_feature_state.get("feature_key")
            if isinstance(feature_key, str):
                merged_state = dict(free_spin_feature_state)
                merged_state.update(live_effect_state)
                feature_states[feature_key] = merged_state

        wins = self._evaluate_paylines(display_grid, active_line_count)
        total_multiplier = sum(w.multiplier for w in wins)

        (
            bonus_triggered,
            bonus_active,
            bonus_trigger_symbol,
            bonus_initial_symbols,
            bonus_values,
            bonus_respins_left,
        ) = self._start_hold_and_spin(grid, total_bet=total_bet)

        return SpinResult(
            grid=display_grid,
            wins=wins,
            total_multiplier=total_multiplier,
            free_spins_awarded=free_spins_awarded,
            feature_states=feature_states,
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

    def _evaluate_free_spins(self, grid: Grid) -> tuple[int, dict[str, dict[str, str | int | bool]]]:
        total_awarded = 0
        triggered_feature_states: dict[str, dict[str, str | int | bool]] = {}
        for rule in self._config.features.free_spin_rules:
            if rule.count_distinct_reels:
                count = sum(
                    1
                    for col in range(self._config.cols)
                    if any(grid[row][col] == rule.trigger_symbol for row in range(self._config.rows))
                )
            elif rule.anywhere:
                count = sum(
                    1
                    for row in grid
                    for symbol in row
                    if symbol == rule.trigger_symbol
                )
            else:
                count = sum(1 for row in grid if row[0] == rule.trigger_symbol)

            awarded = rule.awarded_for_count(count)
            total_awarded += awarded
            if awarded <= 0:
                continue

            feature_state: dict[str, str | int | bool] = {
                "feature_key": self._free_spin_feature_key(rule),
                "trigger_symbol": rule.trigger_symbol.value,
                "trigger_count": count,
                "free_spins_awarded": awarded,
            }
            if rule.max_total_spins is not None:
                feature_state["max_total_spins"] = rule.max_total_spins
            feature_state.update(self._resolve_free_spin_round_effects(rule))
            triggered_feature_states[self._free_spin_feature_key(rule)] = feature_state

        return total_awarded, triggered_feature_states

    def _apply_trigger_symbol_reel_expansion(
        self,
        grid: Grid,
    ) -> tuple[Grid, dict[str, dict[str, str | int | bool]]]:
        mutable: list[list[SymbolId]] | None = None
        feature_states: dict[str, dict[str, str | int | bool]] = {}

        for rule in self._config.features.free_spin_rules:
            if not rule.trigger_symbol_expands_reel:
                continue

            expanded_reels = [
                col
                for col in range(self._config.cols)
                if any(grid[row][col] == rule.trigger_symbol for row in range(self._config.rows))
            ]
            if not expanded_reels:
                continue

            if mutable is None:
                mutable = [list(row) for row in grid]

            for col in expanded_reels:
                for row in range(self._config.rows):
                    mutable[row][col] = rule.trigger_symbol

            feature_states[self._free_spin_feature_key(rule)] = {
                "trigger_symbol": rule.trigger_symbol.value,
                "trigger_symbol_expands_reel": True,
                "trigger_symbol_expanded_reels": len(expanded_reels),
            }

        if mutable is None:
            return grid, feature_states
        return tuple(tuple(row) for row in mutable), feature_states

    def _resolve_free_spin_round_effects(self, rule: FreeSpinRule) -> dict[str, str | int | bool]:
        state: dict[str, str | int | bool] = {}
        for effect in rule.round_effects:
            if effect.kind != "expanding_symbol":
                continue
            symbol = self._pick_expanding_symbol(rule, effect.eligible_symbols, effect.excluded_symbols)
            if symbol is None:
                continue
            state["effect_id"] = effect.id
            state["effect_kind"] = effect.kind
            state["expanding_symbol"] = symbol.value
            break
        return state

    def _pick_expanding_symbol(
        self,
        rule: FreeSpinRule,
        eligible_symbols: tuple[SymbolId, ...],
        excluded_symbols: tuple[SymbolId, ...],
    ) -> SymbolId | None:
        excluded = set(excluded_symbols)
        if not eligible_symbols:
            candidates = [
                symbol
                for symbol in self._config.symbol_ids
                if symbol not in excluded and symbol != rule.trigger_symbol
            ]
        else:
            candidates = [
                symbol
                for symbol in eligible_symbols
                if symbol in self._config.symbol_ids and symbol not in excluded and symbol != rule.trigger_symbol
            ]

        if not candidates:
            return None

        weights = [self._config.symbol_by_id(symbol).weight for symbol in candidates]
        return self._random.choices(candidates, weights=weights, k=1)[0]

    def _apply_free_spin_round_effects(
        self,
        grid: Grid,
        feature_state: dict[str, str | int | bool],
    ) -> tuple[Grid, dict[str, str | int | bool]]:
        effect_kind = feature_state.get("effect_kind")
        expanding_symbol_value = feature_state.get("expanding_symbol")
        if effect_kind != "expanding_symbol" or not isinstance(expanding_symbol_value, str):
            return grid, {}

        try:
            expanding_symbol = SymbolId(expanding_symbol_value)
        except ValueError:
            return grid, {}

        expanded_reels = [
            col
            for col in range(self._config.cols)
            if any(grid[row][col] == expanding_symbol for row in range(self._config.rows))
        ]
        if not expanded_reels:
            return grid, {
                "expanded_symbol": expanding_symbol.value,
                "expanded_reels": 0,
            }

        mutable = [list(row) for row in grid]
        for col in expanded_reels:
            for row in range(self._config.rows):
                mutable[row][col] = expanding_symbol

        return tuple(tuple(row) for row in mutable), {
            "expanded_symbol": expanding_symbol.value,
            "expanded_reels": len(expanded_reels),
        }

    @staticmethod
    def _free_spin_feature_key(rule: FreeSpinRule) -> str:
        return f"free_spins:{rule.trigger_symbol.value}"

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
