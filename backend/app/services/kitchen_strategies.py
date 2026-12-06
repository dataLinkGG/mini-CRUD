from abc import ABC, abstractmethod
from datetime import timedelta

PACE = timedelta(days=7)


class PortionLimit(ABC):
    @abstractmethod
    def cap(self, estimate: dict[str, float]) -> float:
        pass

    @abstractmethod
    def spend(self, portions: float, estimate: dict[str, float]) -> None:
        pass


class RemainingPortions(PortionLimit):
    def __init__(self, remaining: float):
        self.remaining = remaining

    def cap(self, estimate: dict[str, float]) -> float:
        return self.remaining

    def spend(self, portions: float, estimate: dict[str, float]) -> None:
        self.remaining = round(self.remaining - portions, 4)

    def exhausted(self) -> bool:
        return self.remaining < 0.01


class RemainingMacro(PortionLimit):
    def __init__(self, nutrient: str, remaining: float):
        self.nutrient = nutrient
        self.remaining = remaining

    def cap(self, estimate: dict[str, float]) -> float:
        each = estimate[self.nutrient]
        if each <= 0:
            return float("inf")
        return self.remaining / each

    def spend(self, portions: float, estimate: dict[str, float]) -> None:
        each = estimate[self.nutrient]
        self.remaining = max(0.0, round(self.remaining - portions * each, 4))


def portions_that_fit(
    available: float, estimate: dict[str, float], limits: list[PortionLimit]
) -> float:
    allowed = min(limit.cap(estimate) for limit in limits)
    return round(max(0.0, min(available, allowed)), 2)


class ShoppingStrategy(ABC):
    period: str

    @abstractmethod
    def window(self) -> timedelta:
        pass

    def projected_use(self, eaten_last_week: float) -> float:
        return eaten_last_week * self.window().days / PACE.days

    def includes_accepted_setpoints(self) -> bool:
        return False


class WeeklyShopping(ShoppingStrategy):
    period = "weekly"

    def window(self) -> timedelta:
        return PACE

    def includes_accepted_setpoints(self) -> bool:
        return True


class MonthlyShopping(ShoppingStrategy):
    period = "monthly"

    def window(self) -> timedelta:
        return timedelta(days=30)


SHOPPING_STRATEGIES: dict[str, ShoppingStrategy] = {
    "weekly": WeeklyShopping(),
    "monthly": MonthlyShopping(),
}


def shopping_strategy(period: str) -> ShoppingStrategy:
    try:
        return SHOPPING_STRATEGIES[period]
    except KeyError as exc:
        raise ValueError("period must be weekly or monthly") from exc
