from cards import StatusEffect, StatusType


STATUS_NAME_MAP = {
    "Уязвимость": StatusType.VULNERABLE,
    "Слабость": StatusType.WEAK,
    "Кровотечение": StatusType.BLEED,
    "Яд": StatusType.POISON,
    "Регенерация": StatusType.REGEN,
}


class Entity:
    def __init__(self, name: str, max_hp: int):
        self.name = name
        self.max_hp = max_hp
        self.hp = max_hp
        self.block = 0
        self.statuses: list[StatusEffect] = []

    def add_status(self, status: StatusEffect) -> None:
        """Навешивает статус на сущность; одинаковые статусы просто стекуются."""
        self.statuses.append(status)

    def apply_status(self, status_name: str, duration: int, potency: int = 0) -> None:
        """Навешивает статус по его строковому названию (используется боссами)."""
        stype = STATUS_NAME_MAP.get(status_name)
        if stype is not None:
            self.add_status(StatusEffect(type=stype, duration=duration, potency=potency))

    def get_status(self, stype: StatusType):
        """Возвращает первый активный статус заданного типа или None."""
        for status in self.statuses:
            if status.type == stype:
                return status
        return None

    def process_turn_statuses(self) -> None:
        """Совместимость с логикой хода врагов (основной тик происходит в engine.py)."""
        pass

    def tick_statuses(self) -> list[str]:
        """Конец раунда: периодические эффекты и списывание длительности."""
        reports = []
        for status in list(self.statuses):
            if status.type in (StatusType.BLEED, StatusType.POISON):
                self.hp = max(0, self.hp - status.potency)
                reports.append(f"{self.name}: {status.type.value} −{status.potency} HP")
            elif status.type == StatusType.REGEN:
                self.heal(status.potency)
                reports.append(f"{self.name}: {status.type.value} +{status.potency} HP")
            status.duration -= 1
            if status.duration <= 0:
                self.statuses.remove(status)
                reports.append(f"{self.name}: {status.type.value} закончился")
        return reports

    def take_damage(self, amount: int) -> int:
        """Получает урон: сначала броня, затем уязвимость усиливает входящий урон.
        Возвращает фактически нанесённый по HP урон.
        """
        vuln = self.get_status(StatusType.VULNERABLE)
        if vuln is not None:
            amount = int(amount * (1 + vuln.potency / 100))
        blocked = min(self.block, amount)
        self.block -= blocked
        remaining_damage = amount - blocked
        self.hp = max(0, self.hp - remaining_damage)
        print(f"  [{self.name}] получает {remaining_damage} урона (заблокировано: {blocked}). Осталось HP: {self.hp}/{self.max_hp}")
        return remaining_damage

    def heal(self, amount: int):
        """Восстанавливает HP, не превышая максимум."""
        self.hp = min(self.max_hp, self.hp + amount)
        print(f"  [{self.name}] восстанавливает {amount} HP. Текущее HP: {self.hp}/{self.max_hp}")

    def add_block(self, amount: int):
        """Добавляет броню."""
        self.block += amount
        print(f"  [{self.name}] получает {amount} брони. Текущая броня: {self.block}")

    def is_alive(self) -> bool:
        """True, если HP больше нуля."""
        return self.hp > 0

    def reset_block(self):
        """Сбрасывает броню в ноль (статусы при этом не трогает)."""
        self.block = 0


class Player(Entity):
    def __init__(self, name: str = "Герой", max_hp: int = 50):
        super().__init__(name, max_hp)
        self.deck = []


class Enemy(Entity):
    def __init__(self, name: str, max_hp: int, base_damage: int):
        super().__init__(name, max_hp)
        self.base_damage = base_damage
        self.turn_count = 0
        self.next_intent = f"Атака ({base_damage})"
        self.last_actions: list[str] = []

    def _deal_attack(self, player: Player, multiplier: float = 1.0) -> int:
        """Рассчитывает урон с учётом множителя и статуса Слабость, бьёт игрока
        и возвращает итоговую силу удара (до брони).
        """
        dmg = int(self.base_damage * multiplier)
        weak = self.get_status(StatusType.WEAK)
        if weak is not None:
            dmg = max(0, int(dmg * (1 - weak.potency / 100)))
        player.take_damage(dmg)
        return dmg

    def take_turn(self, player: Player):
        """Ход обычного врага."""
        self.last_actions.clear()
        self.turn_count += 1
        print(f"\nХод врага {self.name}!")
        self.process_turn_statuses()
        if not self.is_alive():
            return

        if self.turn_count % 3 == 0:
            print(f"  [{self.name}] поднимает костяной щит!")
            self.add_block(5)
            dmg = self._deal_attack(player, 0.7)
            self.last_actions.append(f"{self.name}: +5 брони и удар на {dmg} урона.")
            self.next_intent = f"Атака ({self.base_damage})"
        else:
            dmg = self._deal_attack(player, 1.0)
            self.last_actions.append(f"{self.name} атакует на {dmg} урона.")
            self.next_intent = "Щит + слабый удар" if (self.turn_count + 1) % 3 == 0 else f"Атака ({self.base_damage})"


class CatacombGuardian(Enemy):
    """Босс 1: Танк. Копит броню и наносит тяжёлый удар раз в 3 хода."""
    def __init__(self):
        super().__init__(name="Gravewarden", max_hp=45, base_damage=7)
        self.next_intent = "Удар щитом (7)"

    def take_turn(self, player: Player) -> None:
        self.last_actions.clear()
        self.turn_count += 1
        print(f"\nХод Босса: {self.name}!")
        self.process_turn_statuses()
        if not self.is_alive():
            return

        phase = self.turn_count % 3
        if phase == 1:
            dmg = self._deal_attack(player, 1.0)
            self.last_actions.append(f"{self.name} бьёт щитом на {dmg} урона.")
            self.next_intent = "Глухая стена (+10 брони)"
        elif phase == 2:
            print(f"  [{self.name}] уходит в глухую оборону!")
            self.add_block(10)
            self.last_actions.append(f"{self.name} уходит в оборону (+10 брони).")
            self.next_intent = "Сокрушающий удар (12)"
        else:
            print(f"  [{self.name}] обрушивает молот!")
            dmg = self._deal_attack(player, 1.7)
            self.last_actions.append(f"{self.name} обрушивает молот на {dmg} урона!")
            self.next_intent = "Удар щитом (7)"


class PlagueAlchemist(Enemy):
    """Босс 2: Дебаффер. Накладывает Яд и Слабость на игрока, подлечивается."""
    def __init__(self):
        super().__init__(name="Plaguewright", max_hp=55, base_damage=6)
        self.next_intent = "Ядовитый дротик (6 + Яд)"

    def take_turn(self, player: Player) -> None:
        self.last_actions.clear()
        self.turn_count += 1
        print(f"\nХод Босса: {self.name}!")
        self.process_turn_statuses()
        if not self.is_alive():
            return

        phase = self.turn_count % 3
        if phase == 1:
            dmg = self._deal_attack(player, 1.0)
            player.apply_status("Яд", duration=2, potency=3)
            self.last_actions.append(f"{self.name}: удар на {dmg} урона и Яд (3 на 2 х.).")
            self.next_intent = "Ослабляющий газ (Слабость)"
        elif phase == 2:
            print(f"  [{self.name}] бросает склянку с удушающим газом!")
            player.apply_status("Слабость", duration=2, potency=25)
            self.add_block(4)
            self.last_actions.append(f"{self.name}: +4 брони и Слабость (2 хода).")
            self.next_intent = "Тёмный эликсир (Лечение + удар)"
        else:
            print(f"  [{self.name}] выпивает мутаген!")
            self.heal(6)
            dmg = self._deal_attack(player, 1.2)
            self.last_actions.append(f"{self.name}: лечится на 6 HP и бьёт на {dmg} урона.")
            self.next_intent = "Ядовитый дротик (6 + Яд)"


class BloodBerserker(Enemy):
    """Босс 3: Берсерк. Впадает в ярость при HP < 50% и бьёт сильнее."""
    def __init__(self):
        super().__init__(name="Bloodfrenzy", max_hp=65, base_damage=8)
        self.enraged = False
        self.next_intent = "Яростный выпад (8)"

    def take_turn(self, player: Player) -> None:
        self.last_actions.clear()
        self.turn_count += 1
        print(f"\nХод Босса: {self.name}!")
        self.process_turn_statuses()
        if not self.is_alive():
            return

        if not self.enraged and self.hp <= self.max_hp // 2:
            self.enraged = True
            self.base_damage += 4
            print(f"  [{self.name}] ВПАДАЕТ В ЯРОСТЬ! Базовый урон увеличен до {self.base_damage}!")
            self.last_actions.append(f"{self.name} впадает в ярость (+4 к урону)!")

        if self.turn_count % 2 == 0:
            print(f"  [{self.name}] наносит серию ударов!")
            d1 = self._deal_attack(player, 0.75)
            d2 = self._deal_attack(player, 0.75)
            self.last_actions.append(f"{self.name} наносит двойной удар ({d1} + {d2} урона).")
            self.next_intent = f"Тяжёлый рубящий удар ({self.base_damage})"
        else:
            dmg = self._deal_attack(player, 1.0)
            self.last_actions.append(f"{self.name} наносит рубящий удар на {dmg} урона.")
            self.next_intent = "Двойной удар"


class BoneOverlord(Enemy):
    """Босс 4 (Финальный): Повелитель Костей. Комбинирует Уязвимость, броню и мощные атаки."""
    def __init__(self):
        super().__init__(name="Skeletarch", max_hp=85, base_damage=9)
        self.next_intent = "Проклятие хрупкости (Уязвимость)"

    def take_turn(self, player: Player) -> None:
        self.last_actions.clear()
        self.turn_count += 1
        print(f"\nХод Босса: {self.name}!")
        self.process_turn_statuses()
        if not self.is_alive():
            return

        phase = self.turn_count % 3
        if phase == 1:
            print(f"  [{self.name}] накладывает проклятие хрупкости!")
            player.apply_status("Уязвимость", duration=2, potency=50)
            self.add_block(6)
            self.last_actions.append(f"{self.name}: +6 брони и проклятие Уязвимости (2 х.).")
            self.next_intent = "Костяной шквал (9)"
        elif phase == 2:
            dmg = self._deal_attack(player, 1.0)
            self.last_actions.append(f"{self.name} обрушивает костяной шквал на {dmg} урона.")
            self.next_intent = "Жатва душ (14)"
        else:
            print(f"  [{self.name}] обрушивает Жатву душ!")
            dmg = self._deal_attack(player, 1.55)
            self.last_actions.append(f"{self.name} применяет Жатву душ на {dmg} урона!")
            self.next_intent = "Проклятие хрупкости (Уязвимость)"
