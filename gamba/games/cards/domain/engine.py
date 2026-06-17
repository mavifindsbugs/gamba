from __future__ import annotations

from random import Random

from gamba.games.cards.domain.config import BoosterConfig
from gamba.games.cards.domain.models import Card, CardRarity, OpenResult


class BoosterEngine:
    def __init__(self, config: BoosterConfig, seed: int | None = None) -> None:
        self._config = config
        self._random = Random(seed)

    @property
    def config(self) -> BoosterConfig:
        return self._config

    def open_pack(self, pack_size: int | None = None) -> OpenResult:
        size = self._config.validate_pack_size(pack_size or self._config.default_pack_size)
        generated_cards: list[tuple[int, Card]] = []

        for index in range(size):
            rarity = self._roll_rarity(self._random)
            attack = self._roll_attack(rarity, self._random)
            defense = self._roll_defense(rarity, self._random)
            finish = self._roll_finish(self._random)
            generated_cards.append((
                index,
                Card(
                    rarity=rarity,
                    finish=finish,
                    name=self._generate_name(rarity, self._random),
                    attack=attack,
                    defense=defense,
                    credit_value=self._roll_credit_value(
                        rarity,
                        attack,
                        defense,
                        finish,
                        self._random,
                    ),
                    symbol=self._config.symbols[rarity],
                    illustration=self._pick_illustration(rarity, self._random),
                ),
            ))

        generated_cards.sort(key=lambda item: (int(item[1].rarity), item[0]))
        cards = tuple(card for _, card in generated_cards)
        return OpenResult(
            cards=cards,
            total_credits=sum(card.credit_value for card in cards),
            pack_size=size,
            pack_cost=self._config.pack_cost_for_size(size),
        )

    def _roll_rarity(self, rng: Random) -> CardRarity:
        rarities, weights = zip(*self._config.rarity_weights)
        return rng.choices(rarities, weights=weights, k=1)[0]

    def _roll_attack(self, rarity: CardRarity, rng: Random) -> int:
        low, high = self._config.attack_ranges[rarity]
        return rng.randint(low, high)

    def _roll_defense(self, rarity: CardRarity, rng: Random) -> int:
        low, high = self._config.defense_ranges[rarity]
        return rng.randint(low, high)

    def _roll_finish(self, rng: Random) -> str:
        finishes, weights = zip(*self._config.holo_weights)
        return rng.choices(finishes, weights=weights, k=1)[0]

    def _roll_credit_value(
        self,
        rarity: CardRarity,
        attack: int,
        defense: int,
        finish: str,
        rng: Random,
    ) -> int:
        low, high = self._config.credit_ranges[rarity]
        atk_low, atk_high = self._config.attack_ranges[rarity]
        def_low, def_high = self._config.defense_ranges[rarity]
        min_power = atk_low + def_low
        max_power = atk_high + def_high
        power = attack + defense
        normalized = 0.0 if max_power == min_power else (power - min_power) / (max_power - min_power)

        # Stronger cards trend higher within their rarity payout band.
        scaled = low + normalized * (high - low)
        base_value = max(low, min(high, int(round(scaled))))

        multiplier = self._config.holo_multipliers.get(finish, 1.0)
        value = int(round(base_value * multiplier))
        return max(low, min(self._config.max_card_value, value))

    def _generate_name(self, rarity: CardRarity, rng: Random) -> str:
        return " ".join((
            rng.choice(self._config.name_prefixes[rarity]),
            rng.choice(self._config.name_cores[rarity]),
            rng.choice(self._config.name_suffixes[rarity]),
        ))

    def _pick_illustration(self, rarity: CardRarity, rng: Random) -> tuple[str, str, str]:
        return rng.choice(self._config.illustrations[rarity])