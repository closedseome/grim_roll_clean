import inspect
import os
import pygame
from engine import BattleEngine

BG_COLOR = (20, 22, 30)
CARD_BG = (15, 21, 34)
CARD_BG_HOVER = (24, 34, 54)
CARD_HEADER_BG = (22, 31, 48)
CARD_BORDER = (196, 158, 82)
CARD_BORDER_INNER = (135, 108, 56)
CARD_BORDER_HOVER = (250, 208, 112)
CARD_DIVIDER = (110, 92, 58)

DICE_BG = (232, 224, 200)
DICE_INNER_BG = (242, 236, 216)
DICE_BORDER = (68, 54, 36)
DICE_FILIGREE = (152, 134, 98)
DICE_SELECTED = (255, 222, 118)

TEXT_COLOR = (244, 242, 236)
TEXT_MUTED = (198, 202, 212)
GOLD_TEXT = (236, 198, 116)

ACCENT_RED = (188, 48, 48)
ACCENT_BLUE = (42, 118, 196)
HUD_BG = (14, 18, 28)

BTN_BG = (22, 68, 48)
BTN_BG_HOVER = (30, 92, 65)
BTN_BORDER = (112, 186, 140)

ASSETS_DIR = "assets"


def _pick_serif_font(size: int, bold: bool = False) -> pygame.font.Font:
    """Подбирает шрифт с засечками (как в настольных RPG), с откатом на системный."""
    for name in ("georgia", "palatinolinotype", "bookantiqua", "timesnewroman"):
        if pygame.font.match_font(name):
            return pygame.font.SysFont(name, size, bold=bold)
    return pygame.font.SysFont("serif", size, bold=bold)


class GraphicalUI:
    def __init__(self, width: int = 1000, height: int = 600):
        pygame.init()
        self.width = 1500
        self.height = 900
        self.window_size = (width, height)
        self.fullscreen = False
        self.screen = pygame.display.set_mode(self.window_size)
        self.canvas = pygame.Surface((self.width, self.height))
        pygame.display.set_caption("GRIM ROLL")

        # Состояние экрана: "menu" | "battle"
        self.screen_state = "menu"

        self.font_title = _pick_serif_font(54, bold=True)
        self.font_dice = _pick_serif_font(35, bold=True)
        self.font_med = _pick_serif_font(22, bold=True)
        self.font_btn = _pick_serif_font(22, bold=True)
        self.font_top_btn = _pick_serif_font(18, bold=True)
        self.font_card_title = _pick_serif_font(17, bold=True)
        self.font_hud_title = _pick_serif_font(21, bold=True)
        self.font_hud_stat = pygame.font.SysFont("arial", 16, bold=True)
        self.font_card_cond = _pick_serif_font(12, bold=True)
        self.font_small = pygame.font.SysFont("arial", 13)

        # Крупные спрайты и опущенная линия земли (без тени под ногами)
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

        # Прямоугольник кнопки «Играть» в главном меню
        self.play_btn_rect = pygame.Rect(0, 0, 318, 40)
        self.play_btn_rect.center = (self.width // 2, 382)

        # Кнопки рестарта и выхода в главное меню справа сверху в бою
        self.menu_btn_rect = pygame.Rect(self.width - 156, 16, 132, 42)
        self.restart_btn_rect = pygame.Rect(self.width - 300, 16, 132, 42)

        # Боевые клик-зоны
        self.dice_rects = []
        self.card_rects = []
        self.end_turn_rect = pygame.Rect(0, 0, 210, 44)
        self.end_turn_rect.center = (self.width // 2, self.height - 26)

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        if self.fullscreen:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            self.screen = pygame.display.set_mode(self.window_size)

    def _load_image(
        self,
        filename: str,
        size: tuple[int, int] | None = None,
        convert_alpha: bool = True,
        pixel_art: bool = False,
    ) -> pygame.Surface | None:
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
        key = enemy_name.strip().lower().replace(" ", "_")
        if key not in self.enemy_sprites:
            self.enemy_sprites[key] = self._load_image(
                f"{key}.png", size=self.sprite_size, convert_alpha=True, pixel_art=True
            )
        return self.enemy_sprites[key] or self.default_enemy_sprite

    def _can_call_without_args(self, func) -> bool:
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
        """Безопасно перезапускает бой, не роняя окно при ошибке."""
        self.dice_rects.clear()
        self.card_rects.clear()

        try:
            for method_name in ("reset", "restart", "reset_game"):
                method = getattr(engine, method_name, None)
                if callable(method) and self._can_call_without_args(method):
                    method()
                    break
            else:
                if self._can_call_without_args(BattleEngine.__init__):
                    engine.__init__()
                else:
                    if hasattr(engine, "current_enemy_idx"):
                        engine.current_enemy_idx = 0
                    if hasattr(engine, "dice_pool"):
                        engine.dice_pool = []
                    if hasattr(engine, "player") and hasattr(engine.player, "max_hp"):
                        engine.player.hp = engine.player.max_hp
                        engine.player.block = 0
                    for enemy in getattr(engine, "enemies", []):
                        if hasattr(enemy, "max_hp"):
                            enemy.hp = enemy.max_hp
                        if hasattr(enemy, "block"):
                            enemy.block = 0
                    if hasattr(engine, "status_message"):
                        engine.status_message = "Бой начат заново"

            if hasattr(engine, "selected_dice_idx"):
                engine.selected_dice_idx = None
        except Exception as exc:
            if hasattr(engine, "status_message"):
                engine.status_message = f"Ошибка рестарта: {exc}"

    def draw(self, engine: BattleEngine):
        mouse_pos = self._to_canvas_pos(pygame.mouse.get_pos())
        mouse_down = pygame.mouse.get_pressed()[0]

        if self.screen_state == "menu":
            self._draw_main_menu(mouse_pos, mouse_down)
        else:
            self._draw_battle_screen(engine, mouse_pos, mouse_down)

        out_w, out_h = self.screen.get_size()
        if (out_w, out_h) != (self.width, self.height):
            scaled = pygame.transform.smoothscale(self.canvas, (out_w, out_h))
            self.screen.blit(scaled, (0, 0))
        else:
            self.screen.blit(self.canvas, (0, 0))

        pygame.display.flip()

    def _draw_main_menu(self, mouse_pos: tuple[int, int], mouse_down: bool):
        """Рисует главный экран с фоном меню и аккуратной реакцией кнопки «Играть»."""
        if self.menu_image is not None:
            self.canvas.blit(self.menu_image, (0, 0))
        elif self.bg_image is not None:
            self.canvas.blit(self.bg_image, (0, 0))
            self.canvas.blit(self.menu_dim, (0, 0))
            title_surf = self.font_title.render("GRIM ROLL", True, GOLD_TEXT)
            self.canvas.blit(title_surf, title_surf.get_rect(center=(self.width // 2, 165)))
            board = pygame.Rect(0, 0, 500, 320)
            board.center = (self.width // 2, 455)
            pygame.draw.rect(self.canvas, HUD_BG, board, border_radius=12)
            pygame.draw.rect(self.canvas, CARD_BORDER, board, width=3, border_radius=12)
        else:
            self.canvas.fill(BG_COLOR)

        rect = self.play_btn_rect
        label = "ИГРАТЬ"
        hovered = rect.collidepoint(mouse_pos)
        pressed = hovered and mouse_down
        draw_rect = rect.move(0, 2) if pressed else rect

        if self.menu_image is not None:
            if pressed:
                overlay = pygame.Surface((draw_rect.w, draw_rect.h), pygame.SRCALPHA)
                pygame.draw.rect(overlay, (8, 10, 14, 85), overlay.get_rect(), border_radius=10)
                self.canvas.blit(overlay, draw_rect.topleft)
                pygame.draw.rect(self.canvas, (255, 220, 130), draw_rect, width=2, border_radius=10)
            elif hovered:
                overlay = pygame.Surface((draw_rect.w, draw_rect.h), pygame.SRCALPHA)
                pygame.draw.rect(overlay, (255, 215, 120, 40), overlay.get_rect(), border_radius=10)
                self.canvas.blit(overlay, draw_rect.topleft)
                pygame.draw.rect(self.canvas, (255, 220, 130), draw_rect, width=2, border_radius=10)
        else:
            bg = CARD_BG_HOVER if hovered else CARD_BG
            border = CARD_BORDER_HOVER if (hovered or pressed) else CARD_BORDER
            pygame.draw.rect(self.canvas, bg, draw_rect, border_radius=8)
            pygame.draw.rect(self.canvas, border, draw_rect, width=2, border_radius=8)
            txt = self.font_btn.render(label, True, GOLD_TEXT if hovered else TEXT_COLOR)
            self.canvas.blit(txt, txt.get_rect(center=draw_rect.center))

    def _draw_status_banner(self, message: str, center_y: int = 37):
        """Рисует аккуратную плашку с текстом статуса/события, тенью и золотыми акцентами."""
        if not message:
            return

        lower_msg = message.lower()
        is_event = any(
            word in lower_msg for word in ("повержен", "появился", "победа", "поражение")
        )
        text_color = GOLD_TEXT if is_event else TEXT_COLOR
        border_color = CARD_BORDER_HOVER if is_event else CARD_BORDER_INNER

        text_surf = self.font_med.render(message, True, text_color)
        shadow_surf = self.font_med.render(message, True, (6, 8, 12))

        pad_x = 34
        banner_w = max(320, text_surf.get_width() + pad_x * 2)
        banner_h = 44
        banner_rect = pygame.Rect(0, 0, banner_w, banner_h)
        banner_rect.center = (self.width // 2, center_y)

        banner_bg = pygame.Surface((banner_rect.w, banner_rect.h), pygame.SRCALPHA)
        pygame.draw.rect(banner_bg, (12, 16, 26, 205), banner_bg.get_rect(), border_radius=8)
        self.canvas.blit(banner_bg, banner_rect.topleft)

        pygame.draw.rect(self.canvas, border_color, banner_rect, width=1, border_radius=8)

        for rx in (banner_rect.left + 15, banner_rect.right - 15):
            ry = banner_rect.centery
            pygame.draw.polygon(
                self.canvas,
                border_color,
                [(rx, ry - 5), (rx + 5, ry), (rx, ry + 5), (rx - 5, ry)],
            )

        text_rect = text_surf.get_rect(center=banner_rect.center)
        self.canvas.blit(shadow_surf, text_rect.move(1, 2))
        self.canvas.blit(text_surf, text_rect)

    def _draw_top_button(
        self,
        rect: pygame.Rect,
        label: str,
        mouse_pos: tuple[int, int],
        mouse_down: bool,
    ):
        hovered = rect.collidepoint(mouse_pos)
        pressed = hovered and mouse_down
        draw_rect = rect.move(0, 2) if pressed else rect
        pygame.draw.rect(
            self.canvas,
            CARD_BG_HOVER if hovered else HUD_BG,
            draw_rect,
            border_radius=6,
        )
        pygame.draw.rect(
            self.canvas,
            CARD_BORDER_HOVER if hovered else CARD_BORDER,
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
        if self.bg_image is not None:
            self.canvas.blit(self.bg_image, (0, 0))
            self.canvas.blit(self.bg_dim, (0, 0))
        else:
            self.canvas.fill(BG_COLOR)

        # 1. Верхняя панель: этап слева, баннер по центру, кнопки рестарта и меню справа сверху
        stage_badge = pygame.Rect(24, 16, 162, 42)
        pygame.draw.rect(self.canvas, HUD_BG, stage_badge, border_radius=6)
        pygame.draw.rect(self.canvas, CARD_BORDER, stage_badge, width=2, border_radius=6)
        stage_text = self.font_med.render(
            f"Этап: {engine.current_enemy_idx + 1} / {len(engine.enemies)}", True, GOLD_TEXT
        )
        self.canvas.blit(stage_text, stage_text.get_rect(center=stage_badge.center))

        self._draw_status_banner(engine.status_message, center_y=37)

        self._draw_top_button(self.restart_btn_rect, "Заново", mouse_pos, mouse_down)
        self._draw_top_button(self.menu_btn_rect, "Меню", mouse_pos, mouse_down)

        # 2. Персонажи и плашки HP (сдвинуты к краям, чтобы крупные спрайты не перекрывали центр)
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

        # 3. Кубики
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

        # 4. Карточки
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

        # 5. Кнопка "Конец хода" снизу по центру
        btn_hovered = self.end_turn_rect.collidepoint(mouse_pos)
        btn_pressed = btn_hovered and mouse_down
        btn_draw_rect = self.end_turn_rect.move(0, 2) if btn_pressed else self.end_turn_rect
        btn_color = BTN_BG_HOVER if btn_hovered else BTN_BG
        pygame.draw.rect(self.canvas, btn_color, btn_draw_rect, border_radius=8)
        pygame.draw.rect(self.canvas, BTN_BORDER, btn_draw_rect, width=2, border_radius=8)
        inner_btn = btn_draw_rect.inflate(-6, -6)
        pygame.draw.rect(self.canvas, (64, 128, 92), inner_btn, width=1, border_radius=6)

        btn_text = self.font_btn.render("Конец хода", True, TEXT_COLOR)
        self.canvas.blit(btn_text, btn_text.get_rect(center=btn_draw_rect.center))

    def _blit_centered_glyph(
        self, font: pygame.font.Font, text: str, center: tuple[int, int], color: tuple
    ):
        """Центрирует символ/число по реальному контуру пикселей глифа."""
        surf = font.render(text, True, color)
        bbox = surf.get_bounding_rect()
        if bbox.width > 0 and bbox.height > 0:
            draw_x = center[0] - (bbox.x + bbox.width / 2)
            draw_y = center[1] - (bbox.y + bbox.height / 2)
            self.canvas.blit(surf, (draw_x, draw_y))
        else:
            self.canvas.blit(surf, surf.get_rect(center=center))

    def _draw_ornate_die(self, rect: pygame.Rect, value: int, is_selected: bool):
        """Рисует костяную плитку кубика с двойной рамкой, уголками и цифрой по центру."""
        shadow = rect.move(0, 4)
        pygame.draw.rect(self.canvas, (10, 12, 18), shadow, border_radius=9)

        outer_bg = DICE_SELECTED if is_selected else DICE_BG
        border_col = CARD_BORDER_HOVER if is_selected else DICE_BORDER
        filigree_col = (140, 102, 32) if is_selected else DICE_FILIGREE

        pygame.draw.rect(self.canvas, outer_bg, rect, border_radius=8)
        pygame.draw.rect(self.canvas, border_col, rect, width=3, border_radius=8)

        inner = rect.inflate(-12, -12)
        pygame.draw.rect(self.canvas, DICE_INNER_BG, inner, border_radius=5)
        pygame.draw.rect(self.canvas, filigree_col, inner, width=2, border_radius=5)

        for cx, cy in (
            (rect.left + 7, rect.top + 7),
            (rect.right - 8, rect.top + 7),
            (rect.left + 7, rect.bottom - 8),
            (rect.right - 8, rect.bottom - 8),
        ):
            pygame.draw.circle(self.canvas, filigree_col, (cx, cy), 2)

        val_str = str(value)
        self._blit_centered_glyph(
            self.font_dice, val_str, (rect.centerx + 1, rect.centery + 2), (185, 174, 150)
        )
        self._blit_centered_glyph(self.font_dice, val_str, rect.center, (28, 24, 20))

    def _draw_ornate_card(self, rect: pygame.Rect, card, is_hovered: bool):
        """Рисует карту с двойной золотой рамкой, верхней иконкой и разделителями."""
        draw_rect = rect.move(0, -8) if is_hovered else rect
        bg = CARD_BG_HOVER if is_hovered else CARD_BG
        border = CARD_BORDER_HOVER if is_hovered else CARD_BORDER

        if is_hovered:
            glow = draw_rect.inflate(8, 8)
            pygame.draw.rect(self.canvas, (245, 198, 92), glow, width=2, border_radius=11)

        pygame.draw.rect(self.canvas, bg, draw_rect, border_radius=8)
        pygame.draw.rect(self.canvas, border, draw_rect, width=2, border_radius=8)

        inner_frame = draw_rect.inflate(-7, -7)
        pygame.draw.rect(self.canvas, CARD_BORDER_INNER, inner_frame, width=1, border_radius=5)

        for cx, cy in (
            (inner_frame.left + 4, inner_frame.top + 4),
            (inner_frame.right - 5, inner_frame.top + 4),
            (inner_frame.left + 4, inner_frame.bottom - 5),
            (inner_frame.right - 5, inner_frame.bottom - 5),
        ):
            pygame.draw.circle(self.canvas, border, (cx, cy), 2)

        art_box = pygame.Rect(draw_rect.x + 10, draw_rect.y + 7, draw_rect.w - 20, 31)
        pygame.draw.rect(self.canvas, CARD_HEADER_BG, art_box, border_radius=5)
        pygame.draw.rect(self.canvas, CARD_BORDER_INNER, art_box, width=1, border_radius=5)
        self._draw_card_icon(art_box.center, card, border)

        title_y = art_box.bottom + 3
        title_surf = self.font_card_title.render(card.name, True, TEXT_COLOR)
        self.canvas.blit(title_surf, title_surf.get_rect(centerx=draw_rect.centerx, y=title_y))

        div1_y = title_y + 20
        self._draw_ornate_divider(draw_rect.x + 12, draw_rect.right - 12, div1_y, border)

        cond_label = self.font_card_cond.render("Условия использования", True, GOLD_TEXT)
        self.canvas.blit(cond_label, cond_label.get_rect(centerx=draw_rect.centerx, y=div1_y + 3))

        cond_val = self.font_small.render(f"[{card.condition_desc}]", True, TEXT_MUTED)
        self.canvas.blit(cond_val, cond_val.get_rect(centerx=draw_rect.centerx, y=div1_y + 17))

        div2_y = div1_y + 33
        self._draw_ornate_divider(draw_rect.x + 15, draw_rect.right - 15, div2_y, CARD_DIVIDER)

        self._draw_centered_text(
            card.description,
            center_x=draw_rect.centerx,
            y=div2_y + 5,
            max_width=draw_rect.w - 22,
        )

    def _draw_ornate_divider(self, x1: int, x2: int, y: int, color: tuple):
        mid_x = (x1 + x2) // 2
        pygame.draw.line(self.canvas, color, (x1, y), (mid_x - 6, y), 1)
        pygame.draw.line(self.canvas, color, (mid_x + 6, y), (x2, y), 1)
        pygame.draw.polygon(
            self.canvas,
            color,
            [(mid_x, y - 3), (mid_x + 4, y), (mid_x, y + 3), (mid_x - 4, y)],
        )

    def _draw_card_icon(self, center: tuple[int, int], card, color: tuple):
        """Рисует золотую векторную эмблему по смыслу карты (щит, меч или выпад)."""
        cx, cy = center
        text = f"{card.name} {card.description}".lower()

        if "брон" in text or "оборон" in text or "щит" in text:
            pts = [
                (cx - 10, cy - 10),
                (cx + 10, cy - 10),
                (cx + 10, cy + 1),
                (cx, cy + 11),
                (cx - 10, cy + 1),
            ]
            pygame.draw.polygon(self.canvas, color, pts, width=2)
            pygame.draw.line(self.canvas, color, (cx, cy - 8), (cx, cy + 9), 2)
        elif "удар" in text or "укол" in text or "тычок" in text or "сокруш" in text:
            pygame.draw.line(self.canvas, color, (cx - 11, cy + 10), (cx + 11, cy - 10), 2)
            pygame.draw.line(self.canvas, color, (cx - 9, cy + 2), (cx - 2, cy + 8), 2)
            pygame.draw.line(self.canvas, color, (cx + 3, cy - 11), (cx + 11, cy - 3), 1)
        else:
            pygame.draw.line(self.canvas, color, (cx - 13, cy), (cx + 13, cy), 2)
            pygame.draw.line(self.canvas, color, (cx + 6, cy - 5), (cx + 13, cy), 2)
            pygame.draw.line(self.canvas, color, (cx + 6, cy + 5), (cx + 13, cy), 2)
            pygame.draw.line(self.canvas, color, (cx - 11, cy - 5), (cx + 5, cy - 5), 1)
            pygame.draw.line(self.canvas, color, (cx - 11, cy + 5), (cx + 5, cy + 5), 1)

    def _draw_entity(
        self,
        entity,
        center_x: int,
        hud_y: int,
        bar_color: tuple,
        name_color: tuple,
        sprite: pygame.Surface | None = None,
    ):
        """Плашка с именем и полосой HP сверху, а спрайт стоит ногами на линии земли (ground_y)."""
        hud_w, hud_h = 300, 62
        hud_x = center_x - hud_w // 2
        hud_box = pygame.Rect(hud_x, hud_y, hud_w, hud_h)

        pygame.draw.rect(self.canvas, HUD_BG, hud_box, border_radius=7)
        pygame.draw.rect(self.canvas, bar_color, hud_box, width=2, border_radius=7)
        pygame.draw.rect(
            self.canvas, CARD_BORDER_INNER, hud_box.inflate(-4, -4), width=1, border_radius=5
        )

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
        words = text.split(" ")
        lines = []
        current_line = ""
        for word in words:
            test_line = (current_line + " " + word).strip()
            if self.font_small.size(test_line)[0] <= max_width:
                current_line = test_line
            else:
                if current_line:
                    lines.append(current_line)
                current_line = word
        if current_line:
            lines.append(current_line)

        for i, line in enumerate(lines):
            surf = self.font_small.render(line, True, TEXT_MUTED)
            self.canvas.blit(surf, surf.get_rect(centerx=center_x, y=y + i * 15))

    def _to_canvas_pos(self, pos: tuple[int, int]) -> tuple[int, int]:
        out_w, out_h = self.screen.get_size()
        if out_w == 0 or out_h == 0:
            return pos
        return (
            int(pos[0] * self.width / out_w),
            int(pos[1] * self.height / out_h),
        )

    def handle_click(self, pos: tuple[int, int], engine: BattleEngine):
        mapped_pos = self._to_canvas_pos(pos)

        if self.screen_state == "menu":
            if self.play_btn_rect.collidepoint(mapped_pos):
                self.screen_state = "battle"
            return

        # Экран боя ("battle")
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