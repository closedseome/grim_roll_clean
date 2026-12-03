"""
cards.py — блок карт для игры с кубиками.
Зависимости: entities.Player, entities.Enemy (используются через BattleContext).
"""

from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
import random


# ============================================================
# 1. РЕДКОСТИ И СТАТУСЫ
# ============================================================

class Rarity(Enum):
    COMMON    = "Обычная"
    UNCOMMON  = "Необычная"
    RARE      = "Редкая"
    LEGENDARY = "Легендарная"


class StatusType(Enum):
    VULNERABLE = "Уязвимость"    # +potency% входящего урона
    WEAK       = "Слабость"      # −potency% исходящего урона
    BLEED      = "Кровотечение"  # potency урона в конце хода
    POISON     = "Яд"            # накопительный урон
    REGEN      = "Регенерация"   # +potency HP в конце хода


@dataclass
class StatusEffect:
    type: StatusType
    duration: int
    potency: int = 0


# ============================================================
# 2. ТРЕБОВАНИЯ К КУБИКУ (DSL)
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


class OddDice(DiceRequirement):
    def matches(self, v): return v % 2 == 1
    def describe(self): return "Нечётный кубик"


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
    """
    Передаётся в Card.play(). Содержит всё, что нужно картам.
    player/enemy — объекты из entities (Player/Enemy).
    """
    dice_pool: list[int]                      # все 3 кубика на этот ход
    spent_dice: list[int] = field(default_factory=list)
    turn: int = 1
    rerolls_left: int = 2                     # бесплатный реролл, 2 за бой
    player: object = None                     # entities.Player
    enemy: object = None                      # entities.Enemy

    def available_dice(self) -> list[int]:
        """Кубики, которые ещё не потрачены."""
        remaining = list(self.dice_pool)
        for d in self.spent_dice:
            if d in remaining:
                remaining.remove(d)
        return remaining

    def spend(self, dice_value: int) -> None:
        """Отмечает кубик как потраченный."""
        self.spent_dice.append(dice_value)


# ============================================================
# 4. БАЗОВЫЙ КЛАСС КАРТЫ
# ============================================================

class Card:
    def __init__(
        self,
        name: str,
        description: str,
        requirement: DiceRequirement,
        rarity: Rarity,
        card_id: str = "",
    ):
        self.name = name
        self.description = description
        self.requirement = requirement
        self.rarity = rarity
        self.card_id = card_id or name

    @property
    def condition_desc(self) -> str:
        return self.requirement.describe()

    def can_use(self, dice_value: int) -> bool:
        return self.requirement.matches(dice_value)

    def play(self, ctx: BattleContext, dice_value: int):
        """
        Эффект карты. Возвращает:
          - None              — эффект применён напрямую
          - list[StatusEffect] — статусы для наложения движком
          - dict               — спец-действие (например, {"action": "reroll"})
        """
        raise NotImplementedError("Метод play() должен быть реализован в конкретной карте!")

    def __repr__(self):
        return f"<{self.__class__.__name__} {self.name} [{self.rarity.value}]>"


# ============================================================
# 5. КАРТЫ — COMMON
# ============================================================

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

    def play(self, ctx: BattleContext, dice_value: int):
        print(f"Вы используете '{self.name}' со значением {dice_value}!")
        ctx.enemy.take_damage(dice_value)


class CleaveCard(Card):
    def __init__(self):
        super().__init__(
            name="Размах",
            description="Наносит урон, равный значению кубика × 2.",
            requirement=EvenDice(),
            rarity=Rarity.COMMON,
            card_id="cleave",
        )

    def play(self, ctx: BattleContext, dice_value: int):
        print(f"Вы используете '{self.name}' со значением {dice_value}!")
        ctx.enemy.take_damage(dice_value * 2)


class GuardCard(Card):
    def __init__(self):
        super().__init__(
            name="Глухая оборона",
            description="Даёт броню, равную значению кубика + 2.",
            requirement=EvenDice(),
            rarity=Rarity.COMMON,
            card_id="guard",
        )

    def play(self, ctx: BattleContext, dice_value: int):
        print(f"Вы используете '{self.name}' со значением {dice_value}!")
        ctx.player.add_block(dice_value + 2)


class QuickJabCard(Card):
    def __init__(self):
        super().__init__(
            name="Быстрый выпад",
            description="Наносит урон, равный значению кубика + 1.",
            requirement=MaxDice(3),
            rarity=Rarity.COMMON,
            card_id="quick_jab",
        )

    def play(self, ctx: BattleContext, dice_value: int):
        print(f"Вы используете '{self.name}' со значением {dice_value}!")
        ctx.enemy.take_damage(dice_value + 1)


class FeintCard(Card):
    def __init__(self):
        super().__init__(
            name="Финт",
            description="Даёт 2 брони и наносит 2 урона.",
            requirement=AnyDice(),
            rarity=Rarity.COMMON,
            card_id="feint",
        )

    def play(self, ctx: BattleContext, dice_value: int):
        print(f"Вы используете '{self.name}'!")
        ctx.player.add_block(2)
        ctx.enemy.take_damage(2)


# ============================================================
# 6. КАРТЫ — UNCOMMON
# ============================================================

class HeavyBlowCard(Card):
    def __init__(self):
        super().__init__(
            name="Сокрушение",
            description="Наносит 12 ед. урона.",
            requirement=MinDice(5),
            rarity=Rarity.UNCOMMON,
            card_id="heavy_blow",
        )

    def play(self, ctx: BattleContext, dice_value: int):
        print(f"Вы используете '{self.name}'!")
        ctx.enemy.take_damage(12)


class VulnerableCard(Card):
    def __init__(self):
        super().__init__(
            name="Раскол брони",
            description="Накладывает уязвимость на 2 хода (+50% входящего урона).",
            requirement=OddDice(),
            rarity=Rarity.UNCOMMON,
            card_id="vulnerable",
        )

    def play(self, ctx: BattleContext, dice_value: int):
        print(f"Вы используете '{self.name}'!")
        return [StatusEffect(StatusType.VULNERABLE, duration=2, potency=50)]


class WeakenCard(Card):
    def __init__(self):
        super().__init__(
            name="Оглушение",
            description="Накладывает слабость на 2 хода (−25% урона врага).",
            requirement=ExactDice(6),
            rarity=Rarity.UNCOMMON,
            card_id="weaken",
        )

    def play(self, ctx: BattleContext, dice_value: int):
        print(f"Вы используете '{self.name}'!")
        return [StatusEffect(StatusType.WEAK, duration=2, potency=25)]


class BleedCard(Card):
    def __init__(self):
        super().__init__(
            name="Порез",
            description="Кровотечение на 3 хода: урон в конце хода = значению кубика.",
            requirement=EvenDice(),
            rarity=Rarity.UNCOMMON,
            card_id="bleed",
        )

    def play(self, ctx: BattleContext, dice_value: int):
        print(f"Вы используете '{self.name}'!")
        return [StatusEffect(StatusType.BLEED, duration=3, potency=dice_value)]


class PoisonCard(Card):
    def __init__(self):
        super().__init__(
            name="Отравленный клинок",
            description="Накладывает яд на 3 хода (урон = значению кубика каждый ход).",
            requirement=MinDice(4),
            rarity=Rarity.UNCOMMON,
            card_id="poison",
        )

    def play(self, ctx: BattleContext, dice_value: int):
        print(f"Вы используете '{self.name}'!")
        return [StatusEffect(StatusType.POISON, duration=3, potency=dice_value)]


# ============================================================
# 7. КАРТЫ — RARE
# ============================================================

class RerollCard(Card):
    """Бесплатный реролл одного кубика. Лимит 2 за бой — через ctx.rerolls_left."""
    def __init__(self):
        super().__init__(
            name="Второй шанс",
            description="Перебрасывает один кубик (бесплатно, 2 раза за бой).",
            requirement=AnyDice(),
            rarity=Rarity.RARE,
            card_id="reroll",
        )

    def play(self, ctx: BattleContext, dice_value: int):
        if ctx.rerolls_left <= 0:
            print("Рероллы закончились!")
            return None
        ctx.rerolls_left -= 1
        print(f"Вы используете '{self.name}'! Осталось рероллов: {ctx.rerolls_left}")
        return {"action": "reroll", "spent_dice": dice_value}


class BloodlettingCard(Card):
    def __init__(self):
        super().__init__(
            name="Кровопускание",
            description="Теряете 5 HP, наносите урон = значение × 3.",
            requirement=MinDice(5),
            rarity=Rarity.RARE,
            card_id="bloodletting",
        )

    def play(self, ctx: BattleContext, dice_value: int):
        print(f"Вы используете '{self.name}'!")
        ctx.player.take_damage(5)
        ctx.enemy.take_damage(dice_value * 3)


class RegenCard(Card):
    def __init__(self):
        super().__init__(
            name="Второе дыхание",
            description="Регенерация на 3 хода: +значение HP в конце хода.",
            requirement=MaxDice(3),
            rarity=Rarity.RARE,
            card_id="regen",
        )

    def play(self, ctx: BattleContext, dice_value: int):
        print(f"Вы используете '{self.name}'!")
        return [StatusEffect(StatusType.REGEN, duration=3, potency=dice_value)]


# ============================================================
# 8. КАРТЫ — LEGENDARY (ровно 2)
# ============================================================

class PerfectParryCard(Card):
    def __init__(self):
        super().__init__(
            name="Идеальный блок",
            description="Даёт броню = значение × 2 и наносит 6 урона.",
            requirement=ExactDice(6),
            rarity=Rarity.LEGENDARY,
            card_id="perfect_parry",
        )

    def play(self, ctx: BattleContext, dice_value: int):
        print(f"Вы используете '{self.name}'!")
        ctx.player.add_block(dice_value * 2)
        ctx.enemy.take_damage(6)


class ExecutionCard(Card):
    def __init__(self):
        super().__init__(
            name="Казнь",
            description="Наносит урон = значение × 4.",
            requirement=ExactDice(6),
            rarity=Rarity.LEGENDARY,
            card_id="execution",
        )

    def play(self, ctx: BattleContext, dice_value: int):
        print(f"Вы используете '{self.name}'!")
        ctx.enemy.take_damage(dice_value * 4)


# ============================================================
# 9. РЕЕСТР, ФАБРИКА, НАГРАДЫ
# ============================================================

CARD_REGISTRY: dict[str, type[Card]] = {
    # common
    "puncture":     PunctureCard,
    "cleave":       CleaveCard,
    "guard":        GuardCard,
    "quick_jab":    QuickJabCard,
    "feint":        FeintCard,
    # uncommon
    "heavy_blow":   HeavyBlowCard,
    "vulnerable":   VulnerableCard,
    "weaken":       WeakenCard,
    "bleed":        BleedCard,
    "poison":       PoisonCard,
    # rare
    "reroll":       RerollCard,
    "bloodletting": BloodlettingCard,
    "regen":        RegenCard,
    # legendary
    "perfect_parry": PerfectParryCard,
    "execution":     ExecutionCard,
}

# Пул карт, доступных в наградах (Укол — страховка, в наградах не выпадает)
REWARD_POOL_IDS = [cid for cid in CARD_REGISTRY if cid != "puncture"]


def create_card(card_id: str) -> Card:
    if card_id not in CARD_REGISTRY:
        raise KeyError(f"Неизвестная карта: {card_id}")
    return CARD_REGISTRY[card_id]()


def all_cards(include_puncture: bool = True) -> list[Card]:
    ids = CARD_REGISTRY.keys() if include_puncture else REWARD_POOL_IDS
    return [create_card(cid) for cid in ids]


RARITY_WEIGHTS = {
    Rarity.COMMON:    60,
    Rarity.UNCOMMON:  25,
    Rarity.RARE:      12,
    Rarity.LEGENDARY:  3,
}


def roll_reward_choices(count: int = 3, pool_ids: list[str] | None = None) -> list[Card]:
    """Возвращает count случайных карт с учётом весов редкости, без повторов."""
    pool = [create_card(cid) for cid in (pool_ids or REWARD_POOL_IDS)]
    result: list[Card] = []
    for _ in range(min(count, len(pool))):
        weights = [RARITY_WEIGHTS[c.rarity] for c in pool]
        chosen = random.choices(pool, weights=weights, k=1)[0]
        result.append(chosen)
        pool.remove(chosen)
    return result


# ============================================================
# 10. СТАРТОВАЯ КОЛОДА (на моё усмотрение: 11 карт)
# ============================================================
# Укол НЕ входит в колоду — он всегда в руке отдельным слотом.
# Добор: до 2 карт из этой колоды в начале каждого хода.

STARTING_DECK: list[str] = [
    "cleave",      # ×2
    "cleave",
    "guard",       # ×2
    "guard",
    "quick_jab",   # ×2
    "quick_jab",
    "feint",       # ×2
    "feint",
    "heavy_blow",  # ×1
    "vulnerable",  # ×1
    "bleed",       # ×1
]
# Итого 11 карт.


# ============================================================
# 11. ХЕЛПЕР ДЛЯ СТАРТА БОЯ
# ============================================================

def build_starting_deck() -> list[Card]:
    return [create_card(cid) for cid in STARTING_DECK]


def build_starting_hand(deck: list[Card], hand_size: int = 2) -> list[Card]:
    """
    Возвращает стартовую руку из колоды (без Укола — он отдельный слот).
    Убирает выданные карты из колоды.
    """
    hand: list[Card] = []
    for _ in range(min(hand_size, len(deck))):
        card = deck.pop(0)
        hand.append(card)
    return hand