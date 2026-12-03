from __future__ import annotations
import random


class Entity:
    def __init__(self, name: str, max_hp: int):
        self.name = name
        self.max_hp = max_hp
        self.hp = max_hp
        self.block = 0
        # Словарь активных статусов: {название_статуса: {"duration": int, "potency": int}}
        self.statuses: dict[str, dict[str, int]] = {}

    def apply_status(self, status_name: str, duration: int, potency: int = 0) -> None:
        """Накладывает или обновляет статус-эффект на сущности."""
        if status_name in self.statuses:
            # Продлеваем длительность и берём максимальную силу эффекта
            self.statuses[status_name]["duration"] = max(
                self.statuses[status_name]["duration"], duration
            )
            self.statuses[status_name]["potency"] = max(
                self.statuses[status_name]["potency"], potency
            )
        else:
            self.statuses[status_name] = {
                "duration": duration,
                "potency": potency,
            }
        print(f"  [{self.name}] получает статус '{status_name}' ({duration} ход.)")

    def has_status(self, status_name: str) -> bool:
        return status_name in self.statuses and self.statuses[status_name]["duration"] > 0

    def calculate_outgoing_damage(self, base_amount: int) -> int:
        """Учитывает статус 'Слабость' (-potency% исходящего урона)."""
        damage = float(base_amount)
        if self.has_status("Слабость"):
            reduction = self.statuses["Слабость"]["potency"] / 100.0
            damage *= (1.0 - reduction)
        return max(0, int(round(damage)))

    def take_damage(self, amount: int) -> None:
        """Получение урона с учётом 'Уязвимости' (+potency% урона) и брони."""
        final_amount = float(amount)
        if self.has_status("Уязвимость"):
            bonus = self.statuses["Уязвимость"]["potency"] / 100.0
            final_amount *= (1.0 + bonus)

        damage_to_take = max(0, int(round(final_amount)))

        # Сначала урон поглощается броней (блоком)
        blocked = min(self.block, damage_to_take)
        self.block -= blocked
        remaining_damage = damage_to_take - blocked
        self.hp = max(0, self.hp - remaining_damage)

        vuln_note = " [УЯЗВИМОСТЬ!]" if self.has_status("Уязвимость") else ""
        print(
            f"  [{self.name}]{vuln_note} получает {remaining_damage} урона "
            f"(заблокировано: {blocked}). Осталось HP: {self.hp}/{self.max_hp}"
        )

    def heal(self, amount: int) -> None:
        old_hp = self.hp
        self.hp = min(self.max_hp, self.hp + amount)
        healed = self.hp - old_hp
        print(f"  [{self.name}] восстанавливает {healed} HP. Текущее HP: {self.hp}/{self.max_hp}")

    def add_block(self, amount: int) -> None:
        self.block += amount
        print(f"  [{self.name}] получает {amount} брони. Текущая броня: {self.block}")

    def is_alive(self) -> bool:
        return self.hp > 0

    def reset_block(self) -> None:
        self.block = 0

    def process_turn_statuses(self) -> None:
        """
        Обрабатывает периодические эффекты (Яд, Кровотечение, Регенерация)
        и уменьшает длительность всех статусов на 1 ход.
        """
        if not self.statuses:
            return

        expired = []
        for status_name, data in list(self.statuses.items()):
            potency = data["potency"]

            if status_name == "Яд":
                # Яд бьёт напрямую по HP в обход брони
                self.hp = max(0, self.hp - potency)
                print(f"  [{self.name}] получает {potency} урона от Яда! HP: {self.hp}/{self.max_hp}")

            elif status_name == "Кровотечение":
                print(f"  [{self.name}] истекает кровью:")
                self.take_damage(potency)

            elif status_name == "Регенерация":
                self.heal(potency)

            data["duration"] -= 1
            if data["duration"] <= 0:
                expired.append(status_name)

        for status_name in expired:
            del self.statuses[status_name]
            print(f"  [{self.name}] эффект '{status_name}' закончился.")

    def get_status_summary(self) -> str:
        """Возвращает строку активных статусов для отображения в UI."""
        if not self.statuses:
            return ""
        parts = [f"{k}({v['duration']})" for k, v in self.statuses.items()]
        return " | ".join(parts)


class Player(Entity):
    def __init__(self, name: str = "Ashwalker", max_hp: int = 50):
        super().__init__(name, max_hp)
        self.deck = []  # Рука/колода карт игрока


class Enemy(Entity):
    def __init__(self, name: str, max_hp: int, base_damage: int):
        super().__init__(name, max_hp)
        self.base_damage = base_damage
        self.turn_count = 0
        self.next_intent = f"Атака ({self.base_damage})"

    def _deal_attack(self, player: Player, multiplier: float = 1.0) -> None:
        raw_damage = int(round(self.base_damage * multiplier))
        final_damage = self.calculate_outgoing_damage(raw_damage)
        player.take_damage(final_damage)

    def take_turn(self, player: Player) -> None:
        """Базовая логика хода врага."""
        self.turn_count += 1
        print(f"\nХод врага {self.name} (ход #{self.turn_count})!")
        self.process_turn_statuses()
        if not self.is_alive():
            return
        self._deal_attack(player)


# ============================================================
# СПЕЦИАЛИЗИРОВАННЫЕ ВРАГИ И БОССЫ (4 ЭТАПА ИГРЫ)
# ============================================================

class SkeletonWarrior(Enemy):
    """Обычный враг: чередует атаку и защиту."""
    def __init__(self, name: str = "Marrow", max_hp: int = 24, base_damage: int = 6):
        super().__init__(name, max_hp, base_damage)

    def take_turn(self, player: Player) -> None:
        self.turn_count += 1
        print(f"\nХод врага {self.name}!")
        self.process_turn_statuses()
        if not self.is_alive():
            return

        if self.turn_count % 3 == 0:
            print(f"  [{self.name}] поднимает костяной щит!")
            self.add_block(5)
            self._deal_attack(player, 0.7)
            self.next_intent = f"Атака ({self.base_damage})"
        else:
            self._deal_attack(player, 1.0)
            self.next_intent = "Щит + слабый удар" if (self.turn_count + 1) % 3 == 0 else f"Атака ({self.base_damage})"


class CatacombGuardian(Enemy):
    """Босс 1: Танк. Копит броню и наносит тяжёлый удар раз в 3 хода."""
    def __init__(self):
        super().__init__(name="Gravewarden", max_hp=45, base_damage=7)
        self.next_intent = "Удар щитом (7)"

    def take_turn(self, player: Player) -> None:
        self.turn_count += 1
        print(f"\nХод Босса: {self.name}!")
        self.process_turn_statuses()
        if not self.is_alive():
            return

        phase = self.turn_count % 3
        if phase == 1:
            self._deal_attack(player, 1.0)
            self.next_intent = "Глухая стена (+10 брони)"
        elif phase == 2:
            print(f"  [{self.name}] уходит в глухую оборону!")
            self.add_block(10)
            self.next_intent = "Сокрушающий удар (12)"
        else:
            print(f"  [{self.name}] обрушивает молот!")
            self._deal_attack(player, 1.7)
            self.next_intent = "Удар щитом (7)"


class PlagueAlchemist(Enemy):
    """Босс 2: Дебаффер. Накладывает Яд и Слабость на игрока, подлечивается."""
    def __init__(self):
        super().__init__(name="Plaguewright", max_hp=55, base_damage=6)
        self.next_intent = "Ядовитый дротик (6 + Яд)"

    def take_turn(self, player: Player) -> None:
        self.turn_count += 1
        print(f"\nХод Босса: {self.name}!")
        self.process_turn_statuses()
        if not self.is_alive():
            return

        phase = self.turn_count % 3
        if phase == 1:
            self._deal_attack(player, 1.0)
            player.apply_status("Яд", duration=2, potency=3)
            self.next_intent = "Ослабляющий газ (Слабость)"
        elif phase == 2:
            print(f"  [{self.name}] бросает склянку с удушающим газом!")
            player.apply_status("Слабость", duration=2, potency=25)
            self.add_block(4)
            self.next_intent = "Тёмный эликсир (Лечение + удар)"
        else:
            print(f"  [{self.name}] выпивает мутаген!")
            self.heal(6)
            self._deal_attack(player, 1.2)
            self.next_intent = "Ядовитый дротик (6 + Яд)"


class BloodBerserker(Enemy):
    """Босс 3: Берсерк. Впадает в ярость при HP < 50% и бьёт сильнее."""
    def __init__(self):
        super().__init__(name="Bloodfrenzy", max_hp=65, base_damage=8)
        self.enraged = False
        self.next_intent = "Яростный выпад (8)"

    def take_turn(self, player: Player) -> None:
        self.turn_count += 1
        print(f"\nХод Босса: {self.name}!")
        self.process_turn_statuses()
        if not self.is_alive():
            return

        if not self.enraged and self.hp <= self.max_hp // 2:
            self.enraged = True
            self.base_damage += 4
            print(f"  🔥 [{self.name}] ВПАДАЕТ В ЯРОСТЬ! Базовый урон увеличен до {self.base_damage}!")

        if self.turn_count % 2 == 0:
            print(f"  [{self.name}] наносит серию ударов!")
            self._deal_attack(player, 0.75)
            self._deal_attack(player, 0.75)
            self.next_intent = f"Тяжёлый рубящий удар ({self.base_damage})"
        else:
            self._deal_attack(player, 1.0)
            self.next_intent = "Двойной удар"


class BoneOverlord(Enemy):
    """Босс 4 (Финальный): Повелитель Костей. Комбинирует Уязвимость, броню и мощные атаки."""
    def __init__(self):
        super().__init__(name="Skeletarch", max_hp=85, base_damage=9)
        self.next_intent = "Проклятие хрупкости (Уязвимость)"

