"""
cards.py — Полная система карт и боевой цикл с защитой Укола.
"""
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum


# ============================================================
# 1. РЕДКОСТИ И СТАТУСЫ
# ============================================================
class Rarity(Enum):
    COMMON    = "Обычная"
    UNCOMMON  = "Необычная"
    RARE      = "Редкая"
    LEGENDARY = "Легендарная"


class StatusType(Enum):
    VULNERABLE = "Уязвимость"
    WEAK       = "Слабость"
    BLEED      = "Кровотечение"
    POISON     = "Яд"
    REGEN      = "Регенерация"


@dataclass
class StatusEffect:
    type: StatusType
    duration: int
    potency: int = 0


# ============================================================
# 2. ТРЕБОВАНИЯ К КУБИКУ
# ============================================================
class DiceRequirement(ABC):
    @abstractmethod
    def matches(self, v: int) -> bool: ...

    @abstractmethod
    def describe(self) -> str: ...


class AnyDice(DiceRequirement):
    def matches(self, v): return True
    def describe(self): return "Любой кубик"


class EvenDice(DiceRequirement):
    def matches(self, v): return v % 2 == 0
    def describe(self): return "Чётный кубик"


class MinDice(DiceRequirement):
    def __init__(self, n: int): self.n = n
    def matches(self, v): return v >= self.n
    def describe(self): return f"Кубик ≥ {self.n}"


class MaxDice(DiceRequirement):
    def __init__(self, n: int): self.n = n
    def matches(self, v): return v <= self.n
    def describe(self): return f"Кубик ≤ {self.n}"


class ExactDice(DiceRequirement):
    def __init__(self, n: int): self.n = n
    def matches(self, v): return v == self.n
    def describe(self): return f"Кубик = {self.n}"


class RangeDice(DiceRequirement):
    def __init__(self, lo: int, hi: int): self.lo, self.hi = lo, hi
    def matches(self, v): return self.lo <= v <= self.hi
    def describe(self): return f"Кубик {self.lo}–{self.hi}"


# ============================================================
# 3. КОНТЕКСТ БОЯ
# ============================================================
@dataclass
class BattleContext:
    dice_pool: list[int]
    spent_dice: list[int] = field(default_factory=list)
    turn: int = 1
    rerolls_left: int = 2
    player: object = None
    enemy: object = None

    def available_dice(self) -> list[int]:
        remaining = list(self.dice_pool)
        for d in self.spent_dice:
            if d in remaining:
                remaining.remove(d)
        return remaining

    def spend(self, dice_value: int) -> None:
        self.spent_dice.append(dice_value)


# ============================================================
# 4. БАЗОВЫЙ КЛАСС КАРТЫ
# ============================================================
class Card:
    def __init__(self, name: str, description: str, requirement: DiceRequirement, rarity: Rarity, card_id: str = ""):
        self.name = name
        self.description = description
        self.requirement = requirement
        self.rarity = rarity
        self.card_id = card_id or name
        self.is_permanent = False  # Если True — карта не сгорает после розыгрыша

    @property
    def condition_desc(self) -> str:
        return self.requirement.describe()

    def can_use(self, dice_value: int) -> bool:
        return self.requirement.matches(dice_value)

    def play(self, ctx: BattleContext, dice_value: int):
        raise NotImplementedError("Метод play() должен быть реализован в конкретной карте!")


# ============================================================
# 5. КАРТЫ
# ============================================================
# --- УКОЛ (ЗАЩИЩЕН ОТ УДАЛЕНИЯ) ---
class PunctureCard(Card):
    """Страховка от мёртвой руки — всегда в руке, отдельный слот."""
    def __init__(self):
        super().__init__(
            name="Укол",
            description="Наносит урон, равный значению кубика.",
            requirement=AnyDice(),
            rarity=Rarity.COMMON,
            card_id="puncture",
        )
        self.is_permanent = True  # <--- ВОТ ЗАЩИТА! Он не удалится.

    def play(self, ctx: BattleContext, dice_value: int):
        print(f"Вы используете '{self.name}' со значением {dice_value}!")
        ctx.enemy.take_damage(dice_value)


# --- ОБЫЧНЫЕ (Требуют 1 или любой) ---
class JabCard(Card):
    def __init__(self):
        super().__init__("Тычок", "Наносит 1 урон + значение кубика.", ExactDice(1), Rarity.COMMON, "jab")

    def play(self, ctx, v): ctx.enemy.take_damage(1 + v)


class GuardCard(Card):
    def __init__(self):
        super().__init__("Глухая оборона", "Даёт броню, равную значению кубика + 2.", MaxDice(1), Rarity.COMMON, "guard")

    def play(self, ctx, v): ctx.player.add_block(v + 2)


class FeintCard(Card):
    def __init__(self):
        super().__init__("Финт", "Даёт 2 брони и наносит 2 урона.", AnyDice(), Rarity.COMMON, "feint")

    def play(self, ctx, v):
        ctx.player.add_block(2)
        ctx.enemy.take_damage(2)


# --- НЕОБЫЧНЫЕ (Требуют 2-3) ---
class CleaveCard(Card):
    def __init__(self):
        super().__init__("Размах", "Урон = значение × 2.", RangeDice(2, 3), Rarity.UNCOMMON, "cleave")

    def play(self, ctx, v): ctx.enemy.take_damage(v * 2)


class BleedCard(Card):
    def __init__(self):
        super().__init__("Порез", "Кровотечение 3 хода (урон = значению).", RangeDice(2, 3), Rarity.UNCOMMON, "bleed")

    def play(self, ctx, v): return [StatusEffect(StatusType.BLEED, duration=3, potency=v)]


class HeavyBlowCard(Card):
    def __init__(self):
        super().__init__("Сокрушение", "Наносит 12 ед. урона.", RangeDice(2, 3), Rarity.UNCOMMON, "heavy_blow")

    def play(self, ctx, v): ctx.enemy.take_damage(12)


# --- РЕДКИЕ (Требуют 4-5) ---
class VulnerableCard(Card):
    def __init__(self):
        super().__init__("Раскол брони", "Уязвимость 2 хода (+50% урона).", RangeDice(4, 5), Rarity.RARE, "vulnerable")

    def play(self, ctx, v): return [StatusEffect(StatusType.VULNERABLE, duration=2, potency=50)]


class RegenCard(Card):
    def __init__(self):
        super().__init__("Второе дыхание", "Регенерация 3 хода (HP = значению).", RangeDice(4, 5), Rarity.RARE, "regen")

    def play(self, ctx, v): return [StatusEffect(StatusType.REGEN, duration=3, potency=v)]


class RerollCard(Card):
    def __init__(self):
        super().__init__("Второй шанс", "Перебрасывает один кубик (2 раза за бой).", RangeDice(4, 5), Rarity.RARE, "reroll")

    def play(self, ctx, v):
        if ctx.rerolls_left <= 0: return None
        ctx.rerolls_left -= 1
        return {"action": "reroll", "spent_dice": v}


# --- ЛЕГЕНДАРНЫЕ (Требуют ровно 6) ---
class PerfectParryCard(Card):
    def __init__(self):
        super().__init__("Идеальный блок", "Броня = значение × 2, урон 6.", ExactDice(6), Rarity.LEGENDARY, "perfect_parry")

    def play(self, ctx, v):
        ctx.player.add_block(v * 2)
        ctx.enemy.take_damage(6)


class ExecutionCard(Card):
    def __init__(self):
        super().__init__("Казнь", "Урон = значение × 4.", ExactDice(6), Rarity.LEGENDARY, "execution")

    def play(self, ctx, v): ctx.enemy.take_damage(v * 4)


# ============================================================
# 6. РЕЕСТР И ФАБРИКА
# ============================================================
CARD_REGISTRY = {
    "puncture": PunctureCard,
    "jab": JabCard,
    "guard": GuardCard,
    "feint": FeintCard,
    "cleave": CleaveCard,
    "bleed": BleedCard,
    "heavy_blow": HeavyBlowCard,
    "vulnerable": VulnerableCard,
    "regen": RegenCard,
    "reroll": RerollCard,
    "perfect_parry": PerfectParryCard,
    "execution": ExecutionCard,
}

REWARD_POOL_IDS = [cid for cid in CARD_REGISTRY if cid != "puncture"]


def create_card(card_id: str) -> Card:
    return CARD_REGISTRY[card_id]()


def all_cards() -> list[Card]:
    return [create_card(cid) for cid in CARD_REGISTRY]


def roll_reward_choices(count: int = 3) -> list[Card]:
    pool = [create_card(cid) for cid in REWARD_POOL_IDS]
    result = []
    weights = {Rarity.COMMON: 60, Rarity.UNCOMMON: 25, Rarity.RARE: 12, Rarity.LEGENDARY: 3}
    for _ in range(min(count, len(pool))):
        w = [weights[c.rarity] for c in pool]
        chosen = random.choices(pool, weights=w, k=1)[0]
        result.append(chosen)
        pool.remove(chosen)
    return result


STARTING_DECK = [
    "cleave", "cleave", "guard", "guard", "jab", "jab", "feint", "feint", "heavy_blow", "bleed"
]


def build_starting_deck() -> list[Card]:
    return [create_card(cid) for cid in STARTING_DECK]


def build_starting_hand(deck: list[Card], hand_size: int = 2) -> list[Card]:
    hand: list[Card] = []
    for _ in range(min(hand_size, len(deck))):
        hand.append(deck.pop(0))
    return hand