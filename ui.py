import inspect
import os
import pygame
from engine import BattleEngine
from cards import Rarity

BG_COLOR = (25, 25, 35)
CARD_COLOR = (45, 50, 65)
CARD_HOVER = (65, 72, 95)
DICE_COLOR = (230, 230, 235)
DICE_SELECTED = (255, 200, 50)
TEXT_COLOR = (240, 240, 240)
ACCENT_RED = (200, 60, 60)
ACCENT_BLUE = (60, 140, 220)
BTN_COLOR = (70, 160, 90)
GOLD_TEXT = (236, 198, 116)
GOLD_BORDER = (196, 158, 82)
GOLD_BORDER_HOVER = (250, 208, 112)
PANEL_BG = (14, 18, 28)

RARITY_COLORS = {
    Rarity.COMMON: (200, 200, 210),
    Rarity.UNCOMMON: (110, 200, 120),
    Rarity.RARE: (90, 150, 255),
    Rarity.LEGENDARY: (250, 208, 112),
}

ASSETS_DIR = "assets"


def _pick_serif_font(size: int, bold: bool = False) -> pygame.font.Font:
    """Подбирает шрифт с засечками, с откатом на системный."""
    for name in ("georgia", "palatinolinotype", "bookantiqua", "timesnewroman"):
        if pygame.font.match_font(name):
            return pygame.font.SysFont(name, size, bold=bold)
    return pygame.font.SysFont("serif", size, bold=bold)


class GraphicalUI:
    MAX_LOG_ENTRIES = 4

    def __init__(self, width: int = 1500, height: int = 900):
        pygame.init()
        self.width = width
        self.height = height
        self.window_size = (width, height)
        self.fullscreen = True
        self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        self.canvas = pygame.Surface((self.width, self.height))
        pygame.display.set_caption("GRIM ROLL")

        # Состояние экрана: "menu" | "battle"
        self.screen_state = "menu"

        self.font_title = _pick_serif_font(54, bold=True)
        self.font_dice = _pick_serif_font(35, bold=True)
        self.font_med = _pick_serif_font(22, bold=True)
        self.font_log_active = _pick_serif_font(18, bold=True)
        self.font_log_old = _pick_serif_font(16, bold=False)
        self.font_btn = _pick_serif_font(22, bold=True)
        self.font_top_btn = _pick_serif_font(18, bold=True)
        self.font_card_title = _pick_serif_font(17, bold=True)
        self.font_hud_title = _pick_serif_font(21, bold=True)
        self.font_hud_stat = pygame.font.SysFont("arial", 16, bold=True)
        self.font_card_cond = _pick_serif_font(12, bold=True)
        self.font_small = pygame.font.SysFont("arial", 13)

        self.sprite_size = (520, 520)
        self.ground_y = 696

        self.menu_image = self._load_image(
            "main_menu.png", size=(self.width, self.height), convert_alpha=False
        )
        self.bg_image = self._load_image("bg.png", size=(self.width, self.height), convert_alpha=False)
        self.bg_dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        self.bg_dim.fill((10, 12, 18, 65))
        self.menu_dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        self.menu_dim.fill((8, 10, 16, 130))

        self.player_sprite = self._load_image(
            "player.png", size=self.sprite_size, convert_alpha=True, pixel_art=True
        )
        self.default_enemy_sprite = self._load_image(
            "enemy.png", size=self.sprite_size, convert_alpha=True, pixel_art=True
        )
        self.enemy_sprites: dict[str, pygame.Surface | None] = {}

        self.play_btn_rect = pygame.Rect(0, 0, 318, 40)
        self.play_btn_rect.center = (self.width // 2, 382)
        self.menu_btn_rect = pygame.Rect(self.width - 156, 16, 132, 42)
        self.restart_btn_rect = pygame.Rect(self.width - 300, 16, 132, 42)

        self.dice_rects = []
        self.card_rects = []
        self.reward_rects = []
        self.end_turn_rect = pygame.Rect(0, 0, 210, 44)
        self.end_turn_rect.center = (self.width // 2, self.height - 26)

        # История последних действий для центральной панели
        self.action_log: list[str] = []
        self._last_logged_msg: str | None = None

    def toggle_fullscreen(self):
        """Переключает полноэкранный и оконный режимы."""
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.screen = pygame.display.set_mode(self.window_size, pygame.RESIZABLE)

    def _load_image(
        self,
        filename: str,
        size: tuple[int, int] | None = None,
        convert_alpha: bool = True,
        pixel_art: bool = False,
    ) -> pygame.Surface | None:
        """Загружает изображение из assets/, возвращает None при ошибке."""
        path = os.path.join(ASSETS_DIR, filename)
        if not os.path.isfile(path):
            return None
        try:
            img = pygame.image.load(path)
            img = img.convert_alpha() if convert_alpha else img.convert()
            if size is not None:
                if pixel_art:
                    img = pygame.transform.scale(img, size)
                else:
                    img = pygame.transform.smoothscale(img, size)
            return img
        except pygame.error:
            return None

    def _get_enemy_sprite(self, enemy_name: str) -> pygame.Surface | None:
        """Возвращает спрайт врага по имени (с кэшированием)."""
        key = enemy_name.strip().lower().replace(" ", "_")
        if key not in self.enemy_sprites:
            self.enemy_sprites[key] = self._load_image(
                f"{key}.png", size=self.sprite_size, convert_alpha=True, pixel_art=True
            )
        return self.enemy_sprites[key] or self.default_enemy_sprite

    def _can_call_without_args(self, func) -> bool:
        """Проверяет, можно ли вызвать функцию без аргументов."""
        sig = inspect.signature(func)
        for name, param in sig.parameters.items():
            if name == "self":
                continue
            if param.kind in (
                inspect.Parameter.POSITIONAL_ONLY,
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                inspect.Parameter.KEYWORD_ONLY,
            ) and param.default is inspect.Parameter.empty:
                return False
        return True

    def _restart_battle(self, engine: BattleEngine):
        """Безопасно перезапускает бой через engine.reset()."""
        self.dice_rects.clear()
        self.card_rects.clear()
        self.action_log.clear()
        self._last_logged_msg = None
        try:
            if hasattr(engine, "reset") and self._can_call_without_args(engine.reset):
                engine.reset()
            else:
                engine.status_message = "Метод reset() не найден"
        except Exception as exc:
            if hasattr(engine, "status_message"):
                engine.status_message = f"Ошибка рестарта: {exc}"

    def _sync_action_log(self, message: str):
        """Добавляет новые события в ленту истории боя (разбивая многострочные отчёты)."""
        if not message or message == self._last_logged_msg:
            return
        self._last_logged_msg = message

        lines = [line.strip() for line in message.splitlines() if line.strip()]
        for line in lines:
            if not self.action_log or self.action_log[-1] != line:
                self.action_log.append(line)

        if len(self.action_log) > self.MAX_LOG_ENTRIES:
            self.action_log = self.action_log[-self.MAX_LOG_ENTRIES:]

    def draw(self, engine: BattleEngine):
        """Отрисовывает текущий экран; поверх боя — экран выбора награды."""
        mouse_pos = self._to_canvas_pos(pygame.mouse.get_pos())
        mouse_down = pygame.mouse.get_pressed()[0]

        if self.screen_state == "menu":
            self._draw_main_menu(mouse_pos, mouse_down)
        else:
            self._draw_battle_screen(engine, mouse_pos, mouse_down)
            if getattr(engine, "reward_choices", None):
                self._draw_reward_overlay(engine, mouse_pos)

        out_w, out_h = self.screen.get_size()
        if (out_w, out_h) != (self.width, self.height):
            scaled = pygame.transform.smoothscale(self.canvas, (out_w, out_h))
            self.screen.blit(scaled, (0, 0))
        else:
            self.screen.blit(self.canvas, (0, 0))

        pygame.display.flip()

    def _draw_main_menu(self, mouse_pos: tuple[int, int], mouse_down: bool):
        """Рисует главное меню с кнопкой игры."""
        if self.menu_image is not None:
            self.canvas.blit(self.menu_image, (0, 0))
        elif self.bg_image is not None:
            self.canvas.blit(self.bg_image, (0, 0))
            self.canvas.blit(self.menu_dim, (0, 0))
            title_surf = self.font_title.render("GRIM ROLL", True, GOLD_TEXT)
            self.canvas.blit(title_surf, title_surf.get_rect(center=(self.width // 2, 165)))
        else:
            self.canvas.fill(BG_COLOR)

        rect = self.play_btn_rect
        hovered = rect.collidepoint(mouse_pos)
        pressed = hovered and mouse_down
        draw_rect = rect.move(0, 2) if pressed else rect

        if self.menu_image is not None:
            if pressed:
                overlay = pygame.Surface((draw_rect.w, draw_rect.h), pygame.SRCALPHA)
                overlay.fill((8, 10, 14, 110))
                self.canvas.blit(overlay, draw_rect.topleft)
                pygame.draw.rect(self.canvas, (255, 220, 130), draw_rect, width=2, border_radius=10)
            elif hovered:
                overlay = pygame.Surface((draw_rect.w, draw_rect.h), pygame.SRCALPHA)
                overlay.fill((255, 215, 120, 40))
                self.canvas.blit(overlay, draw_rect.topleft)
                pygame.draw.rect(self.canvas, (255, 220, 130), draw_rect, width=2, border_radius=10)
        else:
            bg = CARD_HOVER if hovered else CARD_COLOR
            border = GOLD_BORDER_HOVER if (hovered or pressed) else GOLD_BORDER
            pygame.draw.rect(self.canvas, bg, draw_rect, border_radius=8)
            pygame.draw.rect(self.canvas, border, draw_rect, width=2, border_radius=8)
            txt = self.font_btn.render("ИГРАТЬ", True, GOLD_TEXT if hovered else TEXT_COLOR)
            self.canvas.blit(txt, txt.get_rect(center=draw_rect.center))

    def _draw_reward_overlay(self, engine: BattleEngine, mouse_pos: tuple[int, int]):
        """Экран выбора награды: три карты поверх затемнённого боя."""
        dim = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        dim.fill((5, 6, 10, 190))
        self.canvas.blit(dim, (0, 0))

        title = self.font_title.render("ВЫБЕРИТЕ НАГРАДУ", True, GOLD_TEXT)
        self.canvas.blit(title, title.get_rect(center=(self.width // 2, 170)))
        hint = self.font_small.render(
            "Кликните по карте или нажмите клавишу 1 / 2 / 3", True, TEXT_COLOR
        )
        self.canvas.blit(hint, hint.get_rect(center=(self.width // 2, 228)))

        self.reward_rects.clear()
        card_w, card_h = 220, 260
        spacing = 40
        count = len(engine.reward_choices)
        total_w = count * card_w + (count - 1) * spacing
        start_x = (self.width - total_w) // 2
        cards_y = 300

        for i, card in enumerate(engine.reward_choices):
            rect = pygame.Rect(start_x + i * (card_w + spacing), cards_y, card_w, card_h)
            self.reward_rects.append(rect)
            self._draw_ornate_card(rect, card, is_hovered=rect.collidepoint(mouse_pos))

            num = self.font_med.render(str(i + 1), True, GOLD_TEXT)
            self.canvas.blit(num, num.get_rect(center=(rect.centerx, rect.y - 22)))

            rarity_surf = self.font_small.render(
                card.rarity.value, True, RARITY_COLORS.get(card.rarity, TEXT_COLOR)
            )
            self.canvas.blit(
                rarity_surf, rarity_surf.get_rect(center=(rect.centerx, rect.bottom - 18))
            )

    def _draw_center_action_panel(self, message: str, turn: int):
        """Рисует аккуратную центральную панель с лентой из 4 последних действий."""
        self._sync_action_log(message)
        if not self.action_log:
            return

        panel_w = 560
        panel_h = 196
        panel_rect = pygame.Rect(0, 0, panel_w, panel_h)
        panel_rect.center = (self.width // 2, 318)

        # Полупрозрачная подложка
        panel_bg = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        pygame.draw.rect(panel_bg, (12, 16, 26, 215), panel_bg.get_rect(), border_radius=10)
        self.canvas.blit(panel_bg, panel_rect.topleft)

        # Двойная золотая рамка в стиле карт
        pygame.draw.rect(self.canvas, GOLD_BORDER, panel_rect, width=2, border_radius=10)
        inner_rect = panel_rect.inflate(-8, -8)
        pygame.draw.rect(self.canvas, (95, 78, 46), inner_rect, width=1, border_radius=7)

        # Заголовок панели и тонкий разделитель
        header_surf = self.font_card_cond.render(
            f"ХРОНИКА БОЯ  •  ХОД {turn}", True, GOLD_TEXT
        )
        self.canvas.blit(
            header_surf,
            header_surf.get_rect(centerx=panel_rect.centerx, y=panel_rect.y + 11),
        )
        sep_y = panel_rect.y + 32
        pygame.draw.line(
            self.canvas,
            (95, 78, 46),
            (panel_rect.x + 24, sep_y),
            (panel_rect.right - 24, sep_y),
            width=1,
        )

        # Отрисовка записей сверху вниз (последняя — самая яркая)
        max_text_w = panel_w - 48
        entries = self.action_log[-self.MAX_LOG_ENTRIES:]
        rendered_blocks = []

        for idx, entry in enumerate(entries):
            is_latest = idx == len(entries) - 1
            font = self.font_log_active if is_latest else self.font_log_old
            prefix = "▸ " if is_latest else "• "
            if is_latest:
                color = TEXT_COLOR
            else:
                age = len(entries) - 1 - idx
                shade = max(125, 195 - age * 25)
                color = (shade, shade + 4, shade + 12)

            wrapped = self._wrap_lines(prefix + entry, font, max_text_w)
            rendered_blocks.append((wrapped, font, color, is_latest))

        # Оставляем столько последних строк, сколько помещается по высоте
        avail_h = panel_rect.bottom - (sep_y + 12)
        visible_lines = []
        used_h = 0
        for wrapped, font, color, is_latest in reversed(rendered_blocks):
            line_h = 22 if is_latest else 19
            block_h = len(wrapped) * line_h + 4
            if used_h + block_h > avail_h and visible_lines:
                break
            used_h += block_h
            for line in reversed(wrapped):
                visible_lines.append((line, font, color, line_h))

        visible_lines.reverse()

        cur_y = sep_y + 10
        for line, font, color, line_h in visible_lines:
            surf = font.render(line, True, color)
            self.canvas.blit(surf, (panel_rect.x + 24, cur_y))
            cur_y += line_h

    def _wrap_lines(self, text: str, font: pygame.font.Font, max_width: int) -> list[str]:
        """Разбивает текст на строки по ширине max_width."""
        words = text.split(" ")
        lines = []
        current_line = ""
        for word in words:
            test_line = (current_line + " " + word).strip()
            if font.size(test_line)[0] <= max_width:
                current_line = test_line
            else:
                if current_line:
                    lines.append(current_line)
                current_line = word
        if current_line:
            lines.append(current_line)
        return lines

    def _draw_top_button(
        self,
        rect: pygame.Rect,
        label: str,
        mouse_pos: tuple[int, int],
        mouse_down: bool,
    ):
        """Рисует кнопку в верхней панели."""
        hovered = rect.collidepoint(mouse_pos)
        pressed = hovered and mouse_down
        draw_rect = rect.move(0, 2) if pressed else rect
        pygame.draw.rect(
            self.canvas,
            CARD_HOVER if hovered else PANEL_BG,
            draw_rect,
            border_radius=6,
        )
        pygame.draw.rect(
            self.canvas,
            GOLD_BORDER_HOVER if hovered else GOLD_BORDER,
            draw_rect,
            width=2,
            border_radius=6,
        )
        label_surf = self.font_top_btn.render(
            label, True, GOLD_TEXT if hovered else TEXT_COLOR
        )
        self.canvas.blit(label_surf, label_surf.get_rect(center=draw_rect.center))

    def _draw_battle_screen(
        self, engine: BattleEngine, mouse_pos: tuple[int, int], mouse_down: bool
    ):
        """Рисует экран боя."""
        if self.bg_image is not None:
            self.canvas.blit(self.bg_image, (0, 0))
            self.canvas.blit(self.bg_dim, (0, 0))
        else:
            self.canvas.fill(BG_COLOR)

        stage_badge = pygame.Rect(24, 16, 162, 42)
        pygame.draw.rect(self.canvas, PANEL_BG, stage_badge, border_radius=6)
        pygame.draw.rect(self.canvas, GOLD_BORDER, stage_badge, width=2, border_radius=6)
        stage_text = self.font_med.render(
            f"Этап: {engine.current_enemy_idx + 1} / {len(engine.enemies)}", True, GOLD_TEXT
        )
        self.canvas.blit(stage_text, stage_text.get_rect(center=stage_badge.center))

        self._draw_top_button(self.restart_btn_rect, "Заново", mouse_pos, mouse_down)
        self._draw_top_button(self.menu_btn_rect, "Меню", mouse_pos, mouse_down)

        enemy_sprite = self._get_enemy_sprite(engine.enemy.name)
        player_center_x = int(self.width * 0.165)
        enemy_center_x = int(self.width * 0.835)
        hud_top_y = 82

        self._draw_entity(
            engine.player,
            center_x=player_center_x,
            hud_y=hud_top_y,
            bar_color=ACCENT_BLUE,
            name_color=(140, 195, 250),
            sprite=self.player_sprite,
        )
        self._draw_entity(
            engine.enemy,
            center_x=enemy_center_x,
            hud_y=hud_top_y,
            bar_color=ACCENT_RED,
            name_color=(240, 120, 120),
            sprite=enemy_sprite,
        )

        # Аккуратная центральная панель с хронологией действий
        self._draw_center_action_panel(engine.status_message, engine.turn)

        self.dice_rects.clear()
        dice_size = 68
        dice_gap = 18
        dice_count = len(engine.dice_pool)
        if dice_count > 0:
            total_dice_w = dice_count * dice_size + (dice_count - 1) * dice_gap
            start_dice_x = (self.width - total_dice_w) // 2
            dice_y = 548

            for i, val in enumerate(engine.dice_pool):
                rect = pygame.Rect(
                    start_dice_x + i * (dice_size + dice_gap),
                    dice_y,
                    dice_size,
                    dice_size,
                )
                self.dice_rects.append(rect)
                self._draw_ornate_die(rect, val, is_selected=(i == engine.selected_dice_idx))

        self.card_rects.clear()
        card_w, card_h = 178, 174
        spacing = 12
        deck_len = len(engine.player.deck)
        if deck_len > 0:
            total_w = deck_len * card_w + (deck_len - 1) * spacing
            start_card_x = (self.width - total_w) // 2
            cards_y = 626

            for i, card in enumerate(engine.player.deck):
                rect = pygame.Rect(
                    start_card_x + i * (card_w + spacing),
                    cards_y,
                    card_w,
                    card_h,
                )
                self.card_rects.append(rect)
                self._draw_ornate_card(rect, card, is_hovered=rect.collidepoint(mouse_pos))

        btn_hovered = self.end_turn_rect.collidepoint(mouse_pos)
        btn_pressed = btn_hovered and mouse_down
        btn_draw_rect = self.end_turn_rect.move(0, 2) if btn_pressed else self.end_turn_rect
        btn_color = (30, 92, 65) if btn_hovered else (22, 68, 48)
        pygame.draw.rect(self.canvas, btn_color, btn_draw_rect, border_radius=8)
        pygame.draw.rect(self.canvas, (112, 186, 140), btn_draw_rect, width=2, border_radius=8)

        btn_text = self.font_btn.render("Конец хода", True, TEXT_COLOR)
        self.canvas.blit(btn_text, btn_text.get_rect(center=btn_draw_rect.center))

    def _draw_ornate_die(self, rect: pygame.Rect, value: int, is_selected: bool):
        """Рисует кубик с двойной рамкой."""
        shadow = rect.move(0, 4)
        pygame.draw.rect(self.canvas, (10, 12, 18), shadow, border_radius=9)

        outer_bg = DICE_SELECTED if is_selected else (232, 224, 200)
        border_col = GOLD_BORDER_HOVER if is_selected else (68, 54, 36)

        pygame.draw.rect(self.canvas, outer_bg, rect, border_radius=8)
        pygame.draw.rect(self.canvas, border_col, rect, width=3, border_radius=8)

        inner = rect.inflate(-12, -12)
        pygame.draw.rect(self.canvas, (242, 236, 216), inner, border_radius=5)

        val_surf = self.font_dice.render(str(value), True, (28, 24, 20))
        self.canvas.blit(val_surf, val_surf.get_rect(center=rect.center))

    def _draw_ornate_card(self, rect: pygame.Rect, card, is_hovered: bool):
        """Рисует карту с двойной золотой рамкой."""
        draw_rect = rect.move(0, -8) if is_hovered else rect
        bg = CARD_HOVER if is_hovered else CARD_COLOR
        border = GOLD_BORDER_HOVER if is_hovered else GOLD_BORDER

        if is_hovered:
            glow = draw_rect.inflate(8, 8)
            pygame.draw.rect(self.canvas, (245, 198, 92), glow, width=2, border_radius=11)

        pygame.draw.rect(self.canvas, bg, draw_rect, border_radius=8)
        pygame.draw.rect(self.canvas, border, draw_rect, width=2, border_radius=8)

        title_surf = self.font_card_title.render(card.name, True, TEXT_COLOR)
        self.canvas.blit(title_surf, title_surf.get_rect(centerx=draw_rect.centerx, y=draw_rect.y + 15))

        cond_val = self.font_small.render(f"[{card.condition_desc}]", True, (198, 202, 212))
        self.canvas.blit(cond_val, cond_val.get_rect(centerx=draw_rect.centerx, y=draw_rect.y + 45))

        self._draw_centered_text(
            card.description,
            center_x=draw_rect.centerx,
            y=draw_rect.y + 75,
            max_width=draw_rect.w - 22,
        )

    def _draw_entity(
        self,
        entity,
        center_x: int,
        hud_y: int,
        bar_color: tuple,
        name_color: tuple,
        sprite: pygame.Surface | None = None,
    ):
        """Рисует плашку HP и спрайт персонажа."""
        hud_w, hud_h = 300, 62
        hud_x = center_x - hud_w // 2
        hud_box = pygame.Rect(hud_x, hud_y, hud_w, hud_h)

        pygame.draw.rect(self.canvas, PANEL_BG, hud_box, border_radius=7)
        pygame.draw.rect(self.canvas, bar_color, hud_box, width=2, border_radius=7)

        name_surf = self.font_hud_title.render(entity.name, True, name_color)
        self.canvas.blit(name_surf, name_surf.get_rect(centerx=hud_box.centerx, y=hud_y + 5))

        bar_x = hud_x + 12
        bar_y = hud_y + 33
        bar_w = hud_w - 24
        bar_h = 20
        hp_bar_bg = pygame.Rect(bar_x, bar_y, bar_w, bar_h)
        pygame.draw.rect(self.canvas, (28, 32, 42), hp_bar_bg, border_radius=4)

        hp_ratio = max(0.0, min(1.0, entity.hp / max(1, entity.max_hp)))
        fill_w = int(bar_w * hp_ratio)
        if fill_w > 0:
            pygame.draw.rect(
                self.canvas, bar_color, pygame.Rect(bar_x, bar_y, fill_w, bar_h), border_radius=4
            )

        stat_label = f"HP: {entity.hp} / {entity.max_hp}"
        if entity.block > 0:
            stat_label += f"  |  Броня: {entity.block}"
        hp_surf = self.font_hud_stat.render(stat_label, True, TEXT_COLOR)
        self.canvas.blit(hp_surf, hp_surf.get_rect(center=hp_bar_bg.center))

        if sprite is not None:
            sprite_w, sprite_h = self.sprite_size
            sprite_x = center_x - sprite_w // 2
            sprite_y = self.ground_y - sprite_h
            self.canvas.blit(sprite, (sprite_x, sprite_y))

    def _draw_centered_text(self, text: str, center_x: int, y: int, max_width: int):
        """Переносит текст по словам и рисует по центру."""
        lines = self._wrap_lines(text, self.font_small, max_width)
        for i, line in enumerate(lines):
            surf = self.font_small.render(line, True, (198, 202, 212))
            self.canvas.blit(surf, surf.get_rect(centerx=center_x, y=y + i * 15))

    def _to_canvas_pos(self, pos: tuple[int, int]) -> tuple[int, int]:
        """Переводит координаты экрана в координаты канваса."""
        out_w, out_h = self.screen.get_size()
        if out_w == 0 or out_h == 0:
            return pos
        return (
            int(pos[0] * self.width / out_w),
            int(pos[1] * self.height / out_h),
        )

    def handle_click(self, pos: tuple[int, int], engine: BattleEngine):
        """Обрабатывает клик мыши с учётом текущего экрана и награды."""
        mapped_pos = self._to_canvas_pos(pos)

        if self.screen_state == "menu":
            if self.play_btn_rect.collidepoint(mapped_pos):
                self.screen_state = "battle"
            return

        # Экран награды: пока карта не выбрана, остальные клики игнорируются
        if getattr(engine, "reward_choices", None):
            for i, rect in enumerate(self.reward_rects):
                if rect.collidepoint(mapped_pos):
                    engine.pick_reward(i)
                    return
            return

        if self.restart_btn_rect.collidepoint(mapped_pos):
            self._restart_battle(engine)
            return

        if self.menu_btn_rect.collidepoint(mapped_pos):
            self.screen_state = "menu"
            return

        for i, rect in enumerate(self.dice_rects):
            if rect.collidepoint(mapped_pos):
                engine.select_dice(i)
                return

        for i, rect in enumerate(self.card_rects):
            if rect.collidepoint(mapped_pos):
                engine.try_play_card(i)
                return

        if self.end_turn_rect.collidepoint(mapped_pos):
            engine.end_player_turn()
