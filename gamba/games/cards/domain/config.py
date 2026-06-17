from __future__ import annotations

from pydantic import BaseModel, ConfigDict, field_validator

from gamba.games.cards.domain.models import CardRarity


class BoosterConfig(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    pack_cost: int
    default_pack_size: int
    pack_size_presets: tuple[int, ...]
    rarity_weights: tuple[tuple[CardRarity, float], ...]
    attack_ranges: dict[CardRarity, tuple[int, int]]
    defense_ranges: dict[CardRarity, tuple[int, int]]
    credit_ranges: dict[CardRarity, tuple[int, int]]
    holo_weights: tuple[tuple[str, float], ...]
    holo_multipliers: dict[str, float]
    max_card_value: int
    symbols: dict[CardRarity, str]
    illustrations: dict[CardRarity, tuple[tuple[str, str, str], ...]]
    name_prefixes: dict[CardRarity, tuple[str, ...]]
    name_cores: dict[CardRarity, tuple[str, ...]]
    name_suffixes: dict[CardRarity, tuple[str, ...]]

    @field_validator("pack_size_presets")
    @classmethod
    def validate_pack_sizes(cls, value: tuple[int, ...]) -> tuple[int, ...]:
        if not value:
            raise ValueError("pack_size_presets cannot be empty")
        if tuple(sorted(value)) != value:
            raise ValueError("pack_size_presets must be sorted")
        return value

    @field_validator("pack_cost")
    @classmethod
    def validate_pack_cost(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("pack_cost must be positive")
        return value

    def validate_pack_size(self, pack_size: int) -> int:
        if pack_size not in self.pack_size_presets:
            raise ValueError(f"unsupported pack size: {pack_size}")
        return pack_size

    @property
    def credit_cost_per_card(self) -> int:
        return self.pack_cost // self.default_pack_size

    def pack_cost_for_size(self, pack_size: int) -> int:
        size = self.validate_pack_size(pack_size)
        return self.credit_cost_per_card * size


STANDARD_BOOSTER = BoosterConfig(
    name="Mystic Booster",
    pack_cost=5,
    default_pack_size=5,
    pack_size_presets=(3, 4, 5, 6),
    rarity_weights=(
        (CardRarity.COMMON, 0.60),
        (CardRarity.UNCOMMON, 0.25),
        (CardRarity.RARE, 0.10),
        (CardRarity.EPIC, 0.04),
        (CardRarity.LEGENDARY, 0.01),
    ),
    attack_ranges={
        CardRarity.COMMON: (6, 16),
        CardRarity.UNCOMMON: (10, 22),
        CardRarity.RARE: (18, 36),
        CardRarity.EPIC: (32, 58),
        CardRarity.LEGENDARY: (54, 86),
    },
    defense_ranges={
        CardRarity.COMMON: (6, 16),
        CardRarity.UNCOMMON: (10, 22),
        CardRarity.RARE: (18, 36),
        CardRarity.EPIC: (32, 58),
        CardRarity.LEGENDARY: (54, 86),
    },
    credit_ranges={
        # Tuned for a "normal" RTP around mid-90% with a 5-credit pack cost,
        # while preserving bigger Epic/Legendary spikes.
        CardRarity.COMMON: (0, 1),
        CardRarity.UNCOMMON: (0, 1),
        CardRarity.RARE: (1, 3),
        CardRarity.EPIC: (3, 8),
        CardRarity.LEGENDARY: (8, 22),
    },
    holo_weights=(
        ("normal", 0.99675),
        ("holo", 0.00300),
        ("prismatic", 0.00020),
        ("mythic", 0.00005),
    ),
    holo_multipliers={
        "normal": 1.0,
        "holo": 1.6,
        "prismatic": 6.0,
        "mythic": 23.0,
    },
    max_card_value=500,
    symbols={
        CardRarity.COMMON: "✦",
        CardRarity.UNCOMMON: "☘",
        CardRarity.RARE: "✶",
        CardRarity.EPIC: "✹",
        CardRarity.LEGENDARY: "👑",
    },
    illustrations={
        CardRarity.COMMON: (
            ("  /\\  ", " /__\\ ", "  ||  "),
            ("  __   ", " /  \\ ", " \\__/ "),
            ("  <>   ", " <==>  ", "  <>   "),
        ),
        CardRarity.UNCOMMON: (
            (" .--.  ", "( /\\ ) ", " '--'  "),
            ("  /\\   ", " <**>  ", "  \\/   "),
            ("  __   ", " /_/\\  ", " \\_\\/ "),
        ),
        CardRarity.RARE: (
            (" /\\__/\\", "( o  o)", " \\_==_/"),
            ("  /\\   ", " {==}  ", "  \\/   "),
            (" /####\\", "|######|", " \\####/"),
        ),
        CardRarity.EPIC: (
            (" .-**-. ", "( *||* )", " '-**-' "),
            ("  /^\\  ", " /%%%\\ ", " \\%%%/ "),
            ("  ____  ", " / __ \\ ", " \\/__\\/ "),
        ),
        CardRarity.LEGENDARY: (
            ("  __^__ ", " /|+++|\\", "  /_\\  "),
            (" .-@@-. ", "<|####|>", " '-@@-' "),
            ("  /^^\\ ", " <||||> ", "  \\__/ "),
        ),
    },
    name_prefixes={
        CardRarity.COMMON: ("Dust", "Brass", "Rune", "Moss", "Ash"),
        CardRarity.UNCOMMON: ("Silver", "Bloom", "Gale", "Amber", "Verdant"),
        CardRarity.RARE: ("Azure", "Crimson", "Golden", "Astral", "Ivory"),
        CardRarity.EPIC: ("Storm", "Void", "Ember", "Sunforged", "Moonlit"),
        CardRarity.LEGENDARY: ("King", "Eternal", "Celestial", "Mythic", "Crowned"),
    },
    name_cores={
        CardRarity.COMMON: ("Sigil", "Charm", "Badge", "Spark", "Shard"),
        CardRarity.UNCOMMON: ("Lantern", "Medal", "Relic", "Idol", "Bloom"),
        CardRarity.RARE: ("Phoenix", "Dragon", "Aegis", "Crest", "Oracle"),
        CardRarity.EPIC: ("Throne", "Nova", "Eclipse", "Scepter", "Comet"),
        CardRarity.LEGENDARY: ("Crown", "Paragon", "Ascendant", "Monolith", "Sovereign"),
    },
    name_suffixes={
        CardRarity.COMMON: ("of Luck", "of Dust", "of Embers", "of Echoes"),
        CardRarity.UNCOMMON: ("of Fortune", "of Bloom", "of Sparks", "of Tides"),
        CardRarity.RARE: ("of Kings", "of Dawn", "of Stars", "of Flame"),
        CardRarity.EPIC: ("of Tempests", "of Suns", "of Night", "of Wonders"),
        CardRarity.LEGENDARY: ("of Eternity", "of Worlds", "of Triumph", "of Legends"),
    },
)