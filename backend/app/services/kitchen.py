from dataclasses import dataclass
from datetime import datetime, timezone

from app.models.kitchen import (
    CatalogEntry,
    ConsumeResult,
    CookCandidate,
    CookPlan,
    DietTargets,
    FoodNotification,
    FridgeCreate,
    FridgeItem,
    SetpointRead,
    ShoppingLine,
    ShoppingList,
)
from app.repositories import kitchen as kitchen_repository
from app.services.kitchen_strategies import (
    PACE,
    PortionLimit,
    RemainingMacro,
    RemainingPortions,
    portions_that_fit,
    shopping_strategy,
)

COOK_LIFE = 0.80
WARN_LIFE = 0.95
EXPIRED_LIFE = 1.0
DEFAULT_PROTEIN_G = 50.0
DEFAULT_CARBS_G = 250.0
DEFAULT_FAT_G = 70.0
DEFAULT_MAX_PORTIONS = 4


class FridgeItemNotFound(Exception):
    pass


class PortionsNotAvailable(Exception):
    pass


class SetpointNotFound(Exception):
    pass


@dataclass(frozen=True)
class StockItem:
    id: int
    name: str
    category: str
    portions: float
    purchased_at: datetime
    expires_at: datetime


@dataclass(frozen=True)
class Consumption:
    name: str
    category: str
    portions: float
    consumed_at: datetime


@dataclass(frozen=True)
class SetpointRow:
    id: int
    name: str
    category: str
    portions: float
    status: str


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _now(now: datetime | None) -> datetime:
    if now is None:
        return datetime.now(timezone.utc)
    return _as_utc(now)


def life_used(purchased_at: datetime, expires_at: datetime, now: datetime) -> float:
    start = _as_utc(purchased_at)
    end = _as_utc(expires_at)
    moment = _as_utc(now)
    span = (end - start).total_seconds()
    if span <= 0:
        return EXPIRED_LIFE
    return (moment - start).total_seconds() / span


def sort_fifo(items: list[StockItem]) -> list[StockItem]:
    return sorted(items, key=lambda item: (_as_utc(item.purchased_at), item.id))


class FifoCandidateStrategy:
    """Chooses ingredients in purchase order and leaves recipe empty."""

    def plan(
        self,
        items: list[StockItem],
        catalog: dict[str, dict[str, float]],
        max_portions_per_day: int,
        protein_g: float,
        carbs_g: float,
        fat_g: float,
        now: datetime,
    ) -> CookPlan:
        portion_limit = RemainingPortions(float(max_portions_per_day))
        limits: list[PortionLimit] = [
            portion_limit,
            RemainingMacro("protein_g", protein_g),
            RemainingMacro("carbs_g", carbs_g),
            RemainingMacro("fat_g", fat_g),
        ]
        candidates: list[CookCandidate] = []
        for item in sort_fifo(items):
            used = life_used(item.purchased_at, item.expires_at, now)
            if used < COOK_LIFE or used >= EXPIRED_LIFE:
                continue
            estimate = catalog.get(item.category)
            if estimate is None:
                continue
            fit = portions_that_fit(item.portions, estimate, limits)
            if fit < 0.01:
                continue
            candidates.append(
                CookCandidate(
                    id=item.id,
                    name=item.name,
                    category=item.category,
                    portions=fit,
                    available_portions=item.portions,
                    purchased_at=item.purchased_at,
                    expires_at=item.expires_at,
                    life_used=round(used, 4),
                )
            )
            for limit in limits:
                limit.spend(fit, estimate)
            if portion_limit.exhausted():
                break
        return CookPlan(
            max_portions_per_day=max_portions_per_day,
            portions=round(sum(candidate.portions for candidate in candidates), 2),
            protein_g=round(
                sum(
                    candidate.portions * catalog[candidate.category]["protein_g"]
                    for candidate in candidates
                ),
                2,
            ),
            carbs_g=round(
                sum(
                    candidate.portions * catalog[candidate.category]["carbs_g"]
                    for candidate in candidates
                ),
                2,
            ),
            fat_g=round(
                sum(
                    candidate.portions * catalog[candidate.category]["fat_g"]
                    for candidate in candidates
                ),
                2,
            ),
            candidates=candidates,
        )


cook_strategy = FifoCandidateStrategy()


def select_candidates(
    items: list[StockItem],
    catalog: dict[str, dict[str, float]],
    max_portions_per_day: int,
    protein_g: float,
    carbs_g: float,
    fat_g: float,
    now: datetime,
) -> CookPlan:
    return cook_strategy.plan(
        items,
        catalog,
        max_portions_per_day,
        protein_g,
        carbs_g,
        fat_g,
        now,
    )


def build_notifications(
    items: list[StockItem], now: datetime
) -> list[FoodNotification]:
    notifications: list[FoodNotification] = []
    for item in sort_fifo(items):
        used = life_used(item.purchased_at, item.expires_at, now)
        if used >= EXPIRED_LIFE:
            kind = "throwaway"
        elif used >= WARN_LIFE:
            kind = "expiring"
        else:
            continue
        notifications.append(
            FoodNotification(
                fridge_item_id=item.id,
                name=item.name,
                kind=kind,
                life_used=round(used, 4),
            )
        )
    return notifications


def build_shopping_list(
    period: str,
    now: datetime,
    items: list[StockItem],
    consumption: list[Consumption],
    setpoints: list[SetpointRow],
) -> ShoppingList:
    strategy = shopping_strategy(period)
    moment = _as_utc(now)
    window_start = moment - strategy.window()
    week_start = moment - PACE
    eaten_window: dict[str, float] = {}
    eaten_week: dict[str, float] = {}
    categories: dict[str, str] = {}

    for row in consumption:
        consumed_at = _as_utc(row.consumed_at)
        categories.setdefault(row.name, row.category)
        if consumed_at >= week_start:
            eaten_week[row.name] = eaten_week.get(row.name, 0.0) + row.portions
        if consumed_at >= window_start:
            eaten_window[row.name] = eaten_window.get(row.name, 0.0) + row.portions

    stock: dict[str, float] = {}
    near: dict[str, float] = {}
    for item in items:
        categories.setdefault(item.name, item.category)
        used = life_used(item.purchased_at, item.expires_at, moment)
        if used < EXPIRED_LIFE:
            stock[item.name] = stock.get(item.name, 0.0) + item.portions
        if COOK_LIFE <= used < EXPIRED_LIFE:
            near[item.name] = near.get(item.name, 0.0) + item.portions

    accepted: dict[str, float] = {}
    for setpoint in setpoints:
        categories.setdefault(setpoint.name, setpoint.category)
        if setpoint.status == "accepted":
            accepted[setpoint.name] = setpoint.portions

    trending: set[str] = set()
    for name, quantity in stock.items():
        week = eaten_week.get(name, 0.0)
        if quantity <= 0 or week <= 0:
            continue
        if strategy.projected_use(week) > quantity:
            trending.add(name)

    names = set(eaten_window) | set(near) | trending
    if strategy.includes_accepted_setpoints():
        names |= set(accepted)

    lines: list[ShoppingLine] = []
    for name in sorted(names):
        reasons: list[str] = []
        if eaten_window.get(name, 0.0) > 0:
            reasons.append("consumed")
        if near.get(name, 0.0) > 0:
            reasons.append("near_expiration")
        if name in trending:
            reasons.append("trending")
        if strategy.includes_accepted_setpoints() and name in accepted:
            reasons.append("setpoint")
        if not reasons:
            continue
        need = eaten_window.get(name, 0.0)
        if name in near:
            need = max(need, near[name])
        if name in trending:
            week = eaten_week.get(name, 0.0)
            quantity = stock.get(name, 0.0)
            need = max(need, strategy.projected_use(week) - quantity)
        if strategy.includes_accepted_setpoints() and name in accepted:
            need = accepted[name]
        portions = round(need, 2)
        if portions <= 0:
            continue
        lines.append(
            ShoppingLine(
                name=name,
                category=categories[name],
                portions=portions,
                reasons=reasons,
            )
        )
    return ShoppingList(period=strategy.period, lines=lines)


def _stock_item(row: dict) -> StockItem:
    return StockItem(
        id=row["id"],
        name=row["name"],
        category=row["category"],
        portions=float(row["portions"]),
        purchased_at=row["purchased_at"],
        expires_at=row["expires_at"],
    )


def _catalog_map(rows: list[dict]) -> dict[str, dict[str, float]]:
    return {
        row["category"]: {
            "protein_g": float(row["protein_g"]),
            "carbs_g": float(row["carbs_g"]),
            "fat_g": float(row["fat_g"]),
        }
        for row in rows
    }


def _targets(row: dict | None) -> DietTargets:
    if row is None:
        return DietTargets(
            protein_g=DEFAULT_PROTEIN_G,
            carbs_g=DEFAULT_CARBS_G,
            fat_g=DEFAULT_FAT_G,
            max_portions_per_day=DEFAULT_MAX_PORTIONS,
        )
    return DietTargets.model_validate(row)


def _fridge_item(row: dict, now: datetime) -> FridgeItem:
    item = _stock_item(row)
    return FridgeItem(
        id=item.id,
        name=item.name,
        category=item.category,
        portions=item.portions,
        purchased_at=item.purchased_at,
        expires_at=item.expires_at,
        life_used=round(life_used(item.purchased_at, item.expires_at, now), 4),
    )


class Kitchen:
    @staticmethod
    def list_catalog() -> list[CatalogEntry]:
        return [
            CatalogEntry.model_validate(row)
            for row in kitchen_repository.list_catalog()
        ]

    @staticmethod
    def get_targets(user_id: int) -> DietTargets:
        return _targets(kitchen_repository.get_targets(user_id))

    @staticmethod
    def save_targets(user_id: int, payload: DietTargets) -> DietTargets:
        row = kitchen_repository.save_targets(
            user_id,
            payload.protein_g,
            payload.carbs_g,
            payload.fat_g,
            payload.max_portions_per_day,
        )
        return DietTargets.model_validate(row)

    @staticmethod
    def list_fridge(user_id: int, now: datetime | None = None) -> list[FridgeItem]:
        moment = _now(now)
        return [
            _fridge_item(row, moment)
            for row in kitchen_repository.list_fridge_items(user_id)
        ]

    @staticmethod
    def add_fridge_item(
        user_id: int, payload: FridgeCreate, now: datetime | None = None
    ) -> FridgeItem:
        row = kitchen_repository.create_fridge_item(
            user_id,
            payload.name,
            payload.category,
            payload.portions,
            payload.purchased_at,
            payload.expires_at,
        )
        return _fridge_item(row, _now(now))

    @staticmethod
    def candidates(user_id: int, now: datetime | None = None) -> CookPlan:
        moment = _now(now)
        targets = _targets(kitchen_repository.get_targets(user_id))
        items = [
            _stock_item(row) for row in kitchen_repository.list_fridge_items(user_id)
        ]
        return select_candidates(
            items,
            _catalog_map(kitchen_repository.list_catalog()),
            targets.max_portions_per_day,
            targets.protein_g,
            targets.carbs_g,
            targets.fat_g,
            moment,
        )

    @staticmethod
    def notifications(
        user_id: int, now: datetime | None = None
    ) -> list[FoodNotification]:
        moment = _now(now)
        items = [
            _stock_item(row) for row in kitchen_repository.list_fridge_items(user_id)
        ]
        return build_notifications(items, moment)

    @staticmethod
    def consume(
        user_id: int, item_id: int, portions: float, now: datetime | None = None
    ) -> ConsumeResult:
        result = kitchen_repository.consume_fridge_item(
            user_id, item_id, portions, _now(now)
        )
        if result["status"] == "missing":
            raise FridgeItemNotFound
        if result["status"] == "too_many":
            raise PortionsNotAvailable
        return ConsumeResult(
            name=result["name"],
            portions=result["portions"],
            remaining_portions=result["remaining_portions"],
            removed=result["removed"],
        )

    @staticmethod
    def discard(user_id: int, item_id: int) -> None:
        deleted = kitchen_repository.discard_fridge_item(user_id, item_id)
        if deleted is None:
            raise FridgeItemNotFound

    @staticmethod
    def list_setpoints(user_id: int) -> list[SetpointRead]:
        return [
            SetpointRead.model_validate(row)
            for row in kitchen_repository.list_setpoints(user_id)
        ]

    @staticmethod
    def decide_setpoint(user_id: int, setpoint_id: int, status: str) -> SetpointRead:
        row = kitchen_repository.set_setpoint_status(user_id, setpoint_id, status)
        if row is None:
            raise SetpointNotFound
        return SetpointRead.model_validate(row)

    @staticmethod
    def shopping(
        user_id: int, period: str, now: datetime | None = None
    ) -> ShoppingList:
        moment = _now(now)
        strategy = shopping_strategy(period)
        items = [
            _stock_item(row) for row in kitchen_repository.list_fridge_items(user_id)
        ]
        consumption = [
            Consumption(
                name=row["name"],
                category=row["category"],
                portions=float(row["portions"]),
                consumed_at=row["consumed_at"],
            )
            for row in kitchen_repository.list_consumption(
                user_id, moment - strategy.window()
            )
        ]
        setpoints = [
            SetpointRow(
                id=row["id"],
                name=row["name"],
                category=row["category"],
                portions=float(row["portions"]),
                status=row["status"],
            )
            for row in kitchen_repository.list_setpoints(user_id)
        ]
        return build_shopping_list(period, moment, items, consumption, setpoints)
