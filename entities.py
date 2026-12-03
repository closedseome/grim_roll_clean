from cards import StatusEffect, StatusType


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

    def get_status(self, stype: StatusType):
        """Возвращает первый активный статус заданного типа или None."""
        for status in self.statuses:
            if status.type == stype:
                return status
        return None

    def tick_statuses(self) -> list[str]:
        """Конец раунда: периодические эффекты и списывание длительности."""
        reports = []
        for status in list(self.statuses):
            if status.type in (StatusType.BLEED, StatusType.POISON):
                # периодический урон бьёт мимо брони, напрямую в HP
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

    def take_damage(self, amount: int):
        """Получает урон: сначала броня, затем уязвимость усилив входящий урон."""
        vuln = self.get_status(StatusType.VULNERABLE)
        if vuln is not None:
            amount = int(amount * (1 + vuln.potency / 100))
        blocked = min(self.block, amount)
        self.block -= blocked
        remaining_damage = amount - blocked
        self.hp = max(0, self.hp - remaining_damage)
        print(f"  [{self.name}] получает {remaining_damage} урона (заблокировано: {blocked}). Осталось HP: {self.hp}/{self.max_hp}")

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

    def take_turn(self, player: Player):
        """Ход врага; слабость уменьшает его урон."""
        print(f"\nХод врага {self.name}!")
        dmg = self.base_damage
        weak = self.get_status(StatusType.WEAK)
        if weak is not None:
            dmg = max(0, int(dmg * (1 - weak.potency / 100)))
        player.take_damage(dmg)