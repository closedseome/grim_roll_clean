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
    Rarity.COMMON: (190, 198, 210),
    Rarity.UNCOMMON: (95, 215, 130),
    Rarity.RARE: (85, 160, 255),
    Rarity.LEGENDARY: (255, 205, 85),
}

RARITY_CARD_THEMES = {
    Rarity.COMMON: {
        "bg": (38, 42, 54),
        "bg_hover": (52, 58, 74),
        "header": (54, 60, 76),
        "border": (150, 158, 172),
        "border_hover": (210, 218, 232),
        "glow": (180, 190, 205),
        "gem": (185, 195, 210),
    },
    Rarity.UNCOMMON: {
        "bg": (28, 48, 42),
        "bg_hover": (38, 66, 56),
        "header": (38, 72, 58),
        "border": (82, 185, 118),
        "border_hover": (125, 235, 160),
        "glow": (95, 215, 130),
        "gem": (105, 230, 145),
    },
    Rarity.RARE: {
        "bg": (26, 38, 64),
        "bg_hover": (36, 54, 88),
        "header": (36, 58, 98),
        "border": (78, 145, 240),
        "border_hover": (130, 190, 255),
        "glow": (85, 160, 255),
        "gem": (100, 175, 255),
    },
    Rarity.LEGENDARY: {
        "bg": (54, 40, 24),
        "bg_hover": (74, 54, 30),
        "header": (82, 58, 28),
        "border": (225, 175, 65),
        "border_hover": (255, 222, 115),
        "glow": (255, 205, 85),
        "gem": (255, 215, 95),
    },
}

ASSETS_DIR = "assets"
MAX_LOG_ENTRIES = 4


def _pick_serif_font(size: int, bold: bool = False) -> pygame.font.Font:
    """Подбирает шрифт с засечками, с откатом на системный."""
    for name in ("georgia", "palatinolinotype", "bookantiqua", "timesnewroman"):
        if pygame.font.match_font(name):
            return pygame.font.SysFont(name, size, bold=bold)
    return pygame.font.SysFont("serif", size, bold=bold)


class GraphicalUI:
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
        self.font_log_current = _pick_serif_font(18, bold=True)
        self.font_log_old = _pick_serif_font(15, bold=False)
        self.font_btn = _pick_serif_font(22, bold=True)
        self.font_top_btn = _pick_serif_font(18, bold=True)
        self.font_card_title = _pick_serif_font(17, bold=True)
        self.font_hud_title = _pick_serif_font(21, bold=True)
        self.font_hud_stat = pygame.font.SysFont("arial", 16, bold=True)
        self.font_card_cond = _pick_serif_font(12, bold=True)
        self.font_small = pygame.font.SysFont("arial", 13)
        self.font_rarity = pygame.font.SysFont("arial", 11, bold=True)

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

        # История последних действий боя
        self.action_log: list[str] = []
        self._last_logged_msg: str = ""
        self._tracked_engine_id: int | None = None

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
        self._last_logged_msg = ""
        try:
            if hasattr(engine, "reset") and self._can_call_without_args(engine.reset):
                engine.reset()
            else:
                engine.status_message = "Метод reset() не найден"
        except Exception as exc:
            if hasattr(engine, "status_message"):
                engine.status_message = f"Ошибка рестарта: {exc}"

    def _sync_action_log(self, engine: BattleEngine):
        """Добавляет новое сообщение движка в ленту последних действий."""
        if self._tracked_engine_id != id(engine):
            self._tracked_engine_id = id(engine)
            self.action_log.clear()
            self._last_logged_msg = ""

        msg = (getattr(engine, "status_message", "") or "").strip()
        if not msg or msg == self._last_logged_msg:
            return

        self._last_logged_msg = msg
        lines = [line.strip() for line in msg.splitlines() if line.strip()]
        for line in lines:
            if not self.action_log or self.action_log[-1] != line:
                self.action_log.append(line)
        if len(self.action_log) > MAX_LOG_ENTRIES:
            self.action_log = self.action_log[-MAX_LOG_ENTRIES:]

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
        card_w, card_h = 220, 265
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

    def _wrap_text(self, text: str, font: pygame.font.Font, max_width: int) -> list[str]:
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

    def _draw_center_action_panel(self, engine: BattleEngine):
        """Рисует аккуратную центральную панель с лентой последних действий."""
        self._sync_action_log(engine)

        panel_w = 560
        panel_h = 186
        panel_rect = pygame.Rect(0, 0, panel_w, panel_h)
        panel_rect.center = (self.width // 2, 315)

        panel_surf = pygame.Surface((panel_rect.w, panel_rect.h), pygame.SRCALPHA)
        pygame.draw.rect(panel_surf, (12, 16, 26, 215), panel_surf.get_rect(), border_radius=12)
        self.canvas.blit(panel_surf, panel_rect.topleft)

        pygame.draw.rect(self.canvas, GOLD_BORDER, panel_rect, width=2, border_radius=12)
        inner_rect = panel_rect.inflate(-10, -10)
        pygame.draw.rect(self.canvas, (92, 76, 44), inner_rect, width=1, border_radius=8)

        turn_num = getattr(engine, "turn", 1)
        header_surf = self.font_small.render(f"ХРОНИКА БОЯ  •  ХОД {turn_num}", True, GOLD_TEXT)
        header_rect = header_surf.get_rect(centerx=panel_rect.centerx, y=panel_rect.y + 10)
        self.canvas.blit(header_surf, header_rect)

        div_y = header_rect.bottom + 6
        pygame.draw.line(
            self.canvas,
            (92, 76, 44),
            (panel_rect.x + 28, div_y),
            (panel_rect.right - 28, div_y),
            1,
        )

        if not self.action_log:
            return

        max_text_w = panel_w - 44
        entries = self.action_log[-MAX_LOG_ENTRIES:]
        rendered_blocks: list[tuple[list[str], pygame.font.Font, tuple[int, int, int], bool]] = []

        total_entries = len(entries)
        for idx, entry in enumerate(entries):
            is_latest = idx == total_entries - 1
            if is_latest:
                font = self.font_log_current
                color = TEXT_COLOR
                prefix = "▸ "
            else:
                font = self.font_log_old
                fade = total_entries - 1 - idx
                shade = max(125, 195 - fade * 25)
                color = (shade, shade + 4, shade + 12)
                prefix = "• "

            wrapped = self._wrap_text(prefix + entry, font, max_text_w)
            rendered_blocks.append((wrapped, font, color, is_latest))

        available_h = panel_rect.bottom - 12 - (div_y + 8)
        while len(rendered_blocks) > 1:
            needed_h = sum(
                len(lines) * (font.get_linesize() + 1) + 4
                for lines, font, _, _ in rendered_blocks
            )
            if needed_h <= available_h:
                break
            rendered_blocks.pop(0)

        curr_y = div_y + 8
        for lines, font, color, is_latest in rendered_blocks:
            line_step = font.get_linesize() + 1
            block_h = len(lines) * line_step
            if is_latest:
                highlight = pygame.Rect(
                    panel_rect.x + 16,
                    curr_y - 2,
                    panel_w - 32,
                    block_h + 4,
                )
                hl_surf = pygame.Surface((highlight.w, highlight.h), pygame.SRCALPHA)
                pygame.draw.rect(hl_surf, (196, 158, 82, 34), hl_surf.get_rect(), border_radius=6)
                self.canvas.blit(hl_surf, highlight.topleft)

            for line in lines:
                surf = font.render(line, True, color)
                self.canvas.blit(surf, surf.get_rect(centerx=panel_rect.centerx, y=curr_y))
                curr_y += line_step
            curr_y += 4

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

        self._draw_center_action_panel(engine)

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

        self.dice_rects.clear()
        dice_size = 68
        dice_gap = 18
        dice_count = len(engine.dice_pool)
        if dice_count > 0:
            total_dice_w = dice_count * dice_size + (dice_count - 1) * dice_gap
            start_dice_x = (self.width - total_dice_w) // 2
            dice_y = 544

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
        card_w, card_h = 178, 178
        spacing = 12
        deck_len = len(engine.player.deck)
        if deck_len > 0:
            total_w = deck_len * card_w + (deck_len - 1) * spacing
            start_card_x = (self.width - total_w) // 2
            cards_y = 622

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

    def _draw_rarity_emblem(self, center: tuple[int, int], rarity: Rarity, color: tuple[int, int, int]):
        """Рисует уникальный геометрический знак редкости сверху карты."""
        cx, cy = center
        if rarity == Rarity.COMMON:
            # Простой аккуратный кружок
            pygame.draw.circle(self.canvas, color, (cx, cy), 4)
        elif rarity == Rarity.UNCOMMON:
            # Ромб
            pts = [(cx, cy - 6), (cx + 6, cy), (cx, cy + 6), (cx - 6, cy)]
            pygame.draw.polygon(self.canvas, color, pts)
        elif rarity == Rarity.RARE:
            # Двойной кристалл (три ромба в ряд)
            for dx, r in ((-12, 4), (0, 6), (12, 4)):
                pts = [(cx + dx, cy - r), (cx + dx + r, cy), (cx + dx, cy + r), (cx + dx - r, cy)]
                pygame.draw.polygon(self.canvas, color, pts)
        else:
            # Корона / звезда для легендарной карты
            pts = [
                (cx - 12, cy + 4),
                (cx - 10, cy - 5),
                (cx - 4, cy),
                (cx, cy - 7),
                (cx + 4, cy),
                (cx + 10, cy - 5),
                (cx + 12, cy + 4),
            ]
            pygame.draw.polygon(self.canvas, color, pts)

    def _draw_ornate_card(self, rect: pygame.Rect, card, is_hovered: bool):
        """Рисует карту с индивидуальным оформлением под её редкость."""
        rarity = getattr(card, "rarity", Rarity.COMMON)
        theme = RARITY_CARD_THEMES.get(rarity, RARITY_CARD_THEMES[Rarity.COMMON])
        rarity_text_col = RARITY_COLORS.get(rarity, TEXT_COLOR)

        draw_rect = rect.move(0, -8) if is_hovered else rect
        bg = theme["bg_hover"] if is_hovered else theme["bg"]
        border = theme["border_hover"] if is_hovered else theme["border"]

        # Свечение при наведении (а для редких и легендарных — лёгкий постоянный ореол)
        if is_hovered:
            glow = draw_rect.inflate(8, 8)
            pygame.draw.rect(self.canvas, theme["glow"], glow, width=2, border_radius=12)
        elif rarity in (Rarity.RARE, Rarity.LEGENDARY):
            subtle_glow = draw_rect.inflate(4, 4)
            pygame.draw.rect(self.canvas, theme["border"], subtle_glow, width=1, border_radius=10)

        # Основной фон карты
        pygame.draw.rect(self.canvas, bg, draw_rect, border_radius=9)

        # Цветная верхняя шапка карты
        header_h = 44
        header_rect = pygame.Rect(draw_rect.x + 2, draw_rect.y + 2, draw_rect.w - 4, header_h)
        pygame.draw.rect(
            self.canvas,
            theme["header"],
            header_rect,
            border_top_left_radius=7,
            border_top_right_radius=7,
        )

        # Декоративные уголки для редких и легендарных карт
        if rarity in (Rarity.RARE, Rarity.LEGENDARY):
            corner_len = 12 if rarity == Rarity.LEGENDARY else 8
            c_col = theme["gem"]
            # Верхний левый и правый уголки
            pygame.draw.line(self.canvas, c_col, (draw_rect.x + 5, draw_rect.y + 5), (draw_rect.x + 5 + corner_len, draw_rect.y + 5), 2)
            pygame.draw.line(self.canvas, c_col, (draw_rect.x + 5, draw_rect.y + 5), (draw_rect.x + 5, draw_rect.y + 5 + corner_len), 2)
            pygame.draw.line(self.canvas, c_col, (draw_rect.right - 6, draw_rect.y + 5), (draw_rect.right - 6 - corner_len, draw_rect.y + 5), 2)
            pygame.draw.line(self.canvas, c_col, (draw_rect.right - 6, draw_rect.y + 5), (draw_rect.right - 6, draw_rect.y + 5 + corner_len), 2)
            # Нижний левый и правый уголки
            pygame.draw.line(self.canvas, c_col, (draw_rect.x + 5, draw_rect.bottom - 6), (draw_rect.x + 5 + corner_len, draw_rect.bottom - 6), 2)
            pygame.draw.line(self.canvas, c_col, (draw_rect.x + 5, draw_rect.bottom - 6), (draw_rect.x + 5, draw_rect.bottom - 6 - corner_len), 2)
            pygame.draw.line(self.canvas, c_col, (draw_rect.right - 6, draw_rect.bottom - 6), (draw_rect.right - 6 - corner_len, draw_rect.bottom - 6), 2)
            pygame.draw.line(self.canvas, c_col, (draw_rect.right - 6, draw_rect.bottom - 6), (draw_rect.right - 6, draw_rect.bottom - 6 - corner_len), 2)

        # Внешняя и внутренняя рамка карты
        border_w = 3 if rarity == Rarity.LEGENDARY else 2
        pygame.draw.rect(self.canvas, border, draw_rect, width=border_w, border_radius=9)
        if rarity != Rarity.COMMON:
            inner = draw_rect.inflate(-6, -6)
            pygame.draw.rect(self.canvas, theme["header"], inner, width=1, border_radius=7)

        # Значок редкости сверху шапки + название карты
        self._draw_rarity_emblem((draw_rect.centerx, draw_rect.y + 10), rarity, theme["gem"])

        title_color = GOLD_TEXT if rarity == Rarity.LEGENDARY else TEXT_COLOR
        title_surf = self.font_card_title.render(card.name, True, title_color)
        self.canvas.blit(title_surf, title_surf.get_rect(centerx=draw_rect.centerx, y=draw_rect.y + 20))

        # Плашка условия кубика
        cond_surf = self.font_small.render(f"[{card.condition_desc}]", True, rarity_text_col)
        cond_pill = cond_surf.get_rect(centerx=draw_rect.centerx, y=draw_rect.y + 52).inflate(12, 4)
        pygame.draw.rect(self.canvas, (16, 20, 30), cond_pill, border_radius=5)
        pygame.draw.rect(self.canvas, theme["border"], cond_pill, width=1, border_radius=5)
        self.canvas.blit(cond_surf, cond_surf.get_rect(center=cond_pill.center))

        # Описание эффекта
        self._draw_centered_text(
            card.description,
            center_x=draw_rect.centerx,
            y=draw_rect.y + 82,
            max_width=draw_rect.w - 22,
        )

        # Нижняя лента с подписью редкости
        rarity_label = rarity.value.upper()
        r_surf = self.font_rarity.render(rarity_label, True, rarity_text_col)
        r_rect = r_surf.get_rect(centerx=draw_rect.centerx, bottom=draw_rect.bottom - 7)
        line_y = r_rect.y - 3
        pygame.draw.line(
            self.canvas,
            theme["header"],
            (draw_rect.x + 18, line_y),
            (draw_rect.right - 18, line_y),
            1,
        )
        self.canvas.blit(r_surf, r_rect)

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
        lines = self._wrap_text(text, self.font_small, max_width)
        for i, line in enumerate(lines):
            surf = self.font_small.render(line, True, (212, 216, 226))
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
