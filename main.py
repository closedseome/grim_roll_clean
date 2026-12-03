import pygame
import sys
import random

from entities import Player, Enemy
from cards import build_starting_deck, build_starting_hand, PunctureCard
from engine import (
    BattleEngine,
    GameError,
    NoDiceSelectedError,
    InvalidDiceForCardError,
    GameOverError,
    RewardPendingError,
)
from ui import GraphicalUI


def create_game() -> BattleEngine:
    """Собирает новую партию: игрок со стартовой рукой и список врагов."""
    player = Player(name="Ashwalker", max_hp=50)

    deck = build_starting_deck()
    random.shuffle(deck)

    # "Укол" лежит в руке всегда, остальное добирается из колоды
    hand = [PunctureCard()]
    hand += build_starting_hand(deck, hand_size=3)
    player.deck = hand

    enemies = [
        Enemy(name="Marrow", max_hp=20, base_damage=5),
        Enemy(name="Darkknight", max_hp=30, base_damage=7),
        Enemy(name="Bonelord", max_hp=45, base_damage=9),
    ]

    # остаток колоды уходит в движок как стопка добора
    return BattleEngine(player, enemies, draw_pile=deck)


def main():
    """Главный цикл: события pygame, отрисовка, 60 FPS."""
    ui = GraphicalUI(width=1500, height=900)
    engine = create_game()
    clock = pygame.time.Clock()

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                try:
                    ui.handle_click(event.pos, engine)
                except NoDiceSelectedError as e:
                    engine.status_message = str(e)
                except InvalidDiceForCardError as e:
                    engine.status_message = str(e)
                except GameOverError as e:
                    engine.status_message = str(e)
                except RewardPendingError as e:
                    engine.status_message = str(e)
                except GameError as e:
                    engine.status_message = f"Ошибка: {e}"

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F11:
                    ui.toggle_fullscreen()

                # выбор карты-награды после победы над врагом
                if event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                    idx = {pygame.K_1: 0, pygame.K_2: 1, pygame.K_3: 2}[event.key]
                    engine.pick_reward(idx)

                if event.key == pygame.K_r:
                    if engine.game_state in ("VICTORY", "GAME_OVER"):
                        engine = create_game()

        ui.draw(engine)
        clock.tick(60)


if __name__ == "__main__":
    main()