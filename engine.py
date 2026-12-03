import random
import functools
from entities import Player, Enemy
from cards import (
    BattleContext,
    StatusType,
    REWARD_POOL_IDS,
    build_starting_deck,
    build_starting_hand,
    roll_reward_choices,
    PunctureCard,
)


class GameError(Exception):
    """Базовая ошибка игры."""


class NoDiceSelectedError(GameError):
    """Карта сыграна без выбранного кубика."""

    def __init__(self):
        super().__init__("Сначала кликните по кубику!")


class InvalidDiceForCardError(GameError):
    """Значение кубика не подходит под требование карты."""

    def __init__(self, dice_val: int, condition_desc: str):
        self.dice_val = dice_val
        self.condition_desc = condition_desc
        super().__init__(
            f"Кубик [{dice_val}] не подходит! Нужно: {condition_desc}"
        )


class GameOverError(GameError):
    """Действие после завершения партии."""
    pass


class RewardPendingError(GameError):
    """Игрок пытается действовать, не взяв награду."""

    def __init__(self, message: str):
        super().__init__(message)


def log_calls(func):
    """Печатает в консоль имя метода и аргументы на входе и на выходе."""
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        print(f"[LOG] -> {func.__name__}({args[1:]}, {kwargs})")
        result = func(*args, **kwargs)
        print(f"[LOG] <- {func.__name__} done")
        return result
    return wrapper


class DicePool:
    """Обёртка над списком кубиков с доступом как к обычному списку."""

    def __init__(self):
        self._dice: list[int] = []

    def roll(self, count: int = 3) -> None:
        """Бросает count кубиков, заменяя старые значения."""
        self._dice = [random.randint(1, 6) for _ in range(count)]

    def pop(self, index: int) -> int:
        """Убирает и возвращает кубик по индексу."""
        return self._dice.pop(index)

    def append(self, value: int) -> None:
        """Добавляет кубик (используется при реролле)."""
        self._dice.append(value)

    def is_empty(self) -> bool:
        """True, если кубиков не осталось."""
        return len(self._dice) == 0

    def __len__(self) -> int:
        return len(self._dice)

    def __getitem__(self, index: int) -> int:
        return self._dice[index]

    def __str__(self) -> str:
        return f"Кубики: {self._dice}"

    def __repr__(self) -> str:
        return f"DicePool({self._dice})"


class BattleEngine:
    MAX_HAND = 4  # больше карт не влезает в ширину окна

    def __init__(self, player: Player, enemies: list[Enemy], draw_pile=None):
        self.player = player
        self.enemies = enemies
        self.current_enemy_idx = 0
        self.enemy = self.enemies[self.current_enemy_idx]

        self.draw_pile = list(draw_pile or [])
        self.discard_pile: list = []

        self.dice_pool = DicePool()
        self._selected_dice_idx = None
        self.status_message = "Ваш ход! Выберите кубик и карту."
        self._game_state = "PLAYING"

        self.turn = 0
        self.rerolls_left = 2
        self.reward_choices: list = []  # 3 карты-награды после победы над врагом

        self.start_player_turn()

    @property
    def selected_dice_idx(self):
        """Индекс выбранного кубика или None."""
        return self._selected_dice_idx

    @selected_dice_idx.setter
    def selected_dice_idx(self, value):
        if value is None:
            self._selected_dice_idx = None
        elif 0 <= value < len(self.dice_pool):
            self._selected_dice_idx = value
        else:
            raise ValueError(
                f"Индекс {value} вне диапазона кубиков "
                f"(0-{len(self.dice_pool) - 1})"
            )

    @property
    def game_state(self) -> str:
        """Текущее состояние: PLAYING, VICTORY или GAME_OVER."""
        return self._game_state

    @game_state.setter
    def game_state(self, value: str):
        valid_states = {"PLAYING", "VICTORY", "GAME_OVER"}
        if value not in valid_states:
            raise ValueError(
                f"Недопустимое состояние: {value}. Допустимы: {valid_states}"
            )
        self._game_state = value

    def start_player_turn(self):
        """Начало хода: сброс брони, бросок кубиков, добор карт."""
        self.player.reset_block()
        self.turn += 1
        self.dice_pool.roll(3)
        self.selected_dice_idx = None
        self._draw_cards()
        self.status_message = "Выберите кубик, затем карту."

    def _draw_cards(self):
        """Добирает руку до MAX_HAND; пустой сброс замешивается обратно."""
        while len(self.player.deck) < self.MAX_HAND:
            if not self.draw_pile:
                if not self.discard_pile:
                    break
                self.draw_pile = self.discard_pile
                self.discard_pile = []
                random.shuffle(self.draw_pile)
            self.player.deck.append(self.draw_pile.pop(0))

    def _available_reward_ids(self) -> list[str]:
        """Возвращает ID карт, которых ещё нет у игрока (в руке, доборе и сбросе)."""
        owned_ids = {
            c.card_id
            for c in (self.player.deck + self.draw_pile + self.discard_pile)
        }
        return [cid for cid in REWARD_POOL_IDS if cid not in owned_ids]

    def _reward_text(self) -> str:
        """Строка с вариантами награды для статус-бара."""
        parts = [
            f"{i + 1}: '{c.name}' [{c.rarity.value}]"
            for i, c in enumerate(self.reward_choices)
        ]
        return "Награда — нажмите клавишу: " + " | ".join(parts)

    def pick_reward(self, choice_index: int) -> None:
        """Кладёт выбранную награду в стопку добора и начинает ход."""
        if not self.reward_choices:
            return
        if not 0 <= choice_index < len(self.reward_choices):
            return
        card = self.reward_choices.pop(choice_index)
        self.reward_choices = []
        self.draw_pile.append(card)
        self.start_player_turn()
        self.status_message = (
            f"'{card.name}' [{card.rarity.value}] добавлена в колоду!\n"
            + self.status_message
        )

    @log_calls
    def select_dice(self, index: int):
        """Выбирает кубик по индексу (клик мыши)."""
        if self.reward_choices:
            raise RewardPendingError(self._reward_text())
        if 0 <= index < len(self.dice_pool):
            self.selected_dice_idx = index
            val = self.dice_pool[index]
            self.status_message = (
                f"Выбран кубик [{val}]. Теперь кликните по карте."
            )

    @log_calls
    def try_play_card(self, card_index: int):
        """Играет карту из руки выбранным кубиком.

        Бросает NoDiceSelectedError, InvalidDiceForCardError или
        GameOverError — их ловит main.py и показывает в статус-баре.
        """
        if self.game_state != "PLAYING":
            raise GameOverError("Игра уже завершена!")

        if self.reward_choices:
            raise RewardPendingError(self._reward_text())

        if self.selected_dice_idx is None:
            raise NoDiceSelectedError()

        card = self.player.deck[card_index]
        dice_val = self.dice_pool[self.selected_dice_idx]

        if not card.can_use(dice_val):
            raise InvalidDiceForCardError(dice_val, card.condition_desc)

        # сыгранная карта уходит в сброс, кроме постоянных (Укол)
        if not card.is_permanent:
            self.player.deck.pop(card_index)
            self.discard_pile.append(card)

        ctx = BattleContext(
            dice_pool=list(self.dice_pool),
            spent_dice=[],
            turn=self.turn,
            rerolls_left=self.rerolls_left,
            player=self.player,
            enemy=self.enemy,
        )

        result = card.play(ctx, dice_val)
        self.rerolls_left = ctx.rerolls_left

        self.dice_pool.pop(self.selected_dice_idx)
        self.selected_dice_idx = None

        self.status_message = f"Использована '{card.name}' ({dice_val})!"

        # карта может вернуть спец-действие (реролл) или список статусов
        if isinstance(result, dict) and result.get("action") == "reroll":
            new_val = random.randint(1, 6)
            self.dice_pool.append(new_val)
            self.status_message += f" Реролл: новый кубик [{new_val}]."
        elif isinstance(result, list) and result:
            for status in result:
                # регенерация лечит игрока, остальные статусы висят на враге
                if status.type == StatusType.REGEN:
                    self.player.add_status(status)
                else:
                    self.enemy.add_status(status)
            names = ", ".join(s.type.value for s in result)
            self.status_message += f" Статусы: {names}."

        self._check_enemy_status()

    @log_calls
    def end_player_turn(self):
        """Конец хода: атака врага, тикание статусов, новый ход или поражение."""
        if self.game_state != "PLAYING":
            return

        if self.reward_choices:
            raise RewardPendingError(self._reward_text())

        self.enemy.reset_block()
        self.enemy.take_turn(self.player)

        enemy_events = list(getattr(self.enemy, "last_actions", []))

        if not self.player.is_alive():
            self.game_state = "GAME_OVER"
            lines = enemy_events + ["ВЫ ПОГИБЛИ! Нажмите R или «Заново»."]
            self.status_message = "\n".join(lines)
            return

        # конец раунда: кровотечение/яд кусают, регенерация лечит, сроки тают
        reports = self.enemy.tick_statuses() + self.player.tick_statuses()

        if not self.enemy.is_alive():
            self._check_enemy_status()
            prefix_events = enemy_events + reports
            if prefix_events:
                self.status_message = "\n".join(prefix_events + [self.status_message])
        else:
            self.start_player_turn()
            all_events = enemy_events + reports + [self.status_message]
            self.status_message = "\n".join(all_events)

    def _check_enemy_status(self):
        """Переключает на следующего врага или завершает бой победой."""
        if not self.enemy.is_alive():
            self.current_enemy_idx += 1
            if self.current_enemy_idx < len(self.enemies):
                self.enemy = self.enemies[self.current_enemy_idx]
                # награда: 3 случайные карты, которых ещё нет в колоде
                available_ids = self._available_reward_ids()
                self.reward_choices = roll_reward_choices(3, pool_ids=available_ids)
                if self.reward_choices:
                    self.status_message = (
                        f"Враг повержен! Появился {self.enemy.name}. "
                        + self._reward_text()
                    )
                else:
                    self.start_player_turn()
                    self.status_message = (
                        f"Враг повержен! Появился {self.enemy.name}. Новых карт нет."
                    )
            else:
                self.game_state = "VICTORY"
                self.status_message = "ПОБЕДА! Все враги уничтожены!"

    def reset(self) -> None:
        """Полный сброс боя: здоровье, колода, рука, кубики, статусы, награды.

        Вызывается кнопкой «Заново» из ui.py.
        """
        deck = build_starting_deck()
        random.shuffle(deck)
        self.player.hp = self.player.max_hp
        self.player.block = 0
        self.player.statuses = []
        self.player.deck = [PunctureCard()] + build_starting_hand(deck, hand_size=3)
        self.draw_pile = deck
        self.discard_pile = []
        for e in self.enemies:
            e.hp = e.max_hp
            e.block = 0
            e.statuses = []
            if hasattr(e, "turn_count"):
                e.turn_count = 0
            if hasattr(e, "enraged"):
                e.enraged = False
            if hasattr(e, "last_actions"):
                e.last_actions.clear()
        self.current_enemy_idx = 0
        self.enemy = self.enemies[0]
        self.turn = 0
        self.rerolls_left = 2
        self.reward_choices = []
        self._game_state = "PLAYING"
        self.start_player_turn()
