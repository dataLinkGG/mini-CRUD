from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from app.models.kitchen import DietTargets
from app.repositories.kitchen import SQL_LIST_FRIDGE, SQL_UPSERT_SETPOINT
from app.services.kitchen import (
    Consumption,
    SetpointRow,
    StockItem,
    build_notifications,
    build_shopping_list,
    select_candidates,
)
from app.services.kitchen_strategies import shopping_strategy

UTC = timezone.utc
NOW = datetime(2026, 1, 11, tzinfo=UTC)
CATALOG = {
    "produce": {"protein_g": 2.0, "carbs_g": 8.0, "fat_g": 0.0},
    "dairy": {"protein_g": 8.0, "carbs_g": 6.0, "fat_g": 8.0},
    "meat": {"protein_g": 25.0, "carbs_g": 0.0, "fat_g": 12.0},
    "grain": {"protein_g": 4.0, "carbs_g": 30.0, "fat_g": 1.0},
    "pantry": {"protein_g": 3.0, "carbs_g": 15.0, "fat_g": 8.0},
}


def _item(item_id, name, category, portions, life, bought_days_ago=None):
    elapsed_days = 10 * life
    if bought_days_ago is None:
        purchased = NOW - timedelta(days=elapsed_days)
    else:
        purchased = NOW - timedelta(days=bought_days_ago)
        elapsed_days = bought_days_ago
    expires = purchased + timedelta(days=10)
    if bought_days_ago is not None:
        expires = purchased + timedelta(days=bought_days_ago / life)
    return StockItem(item_id, name, category, portions, purchased, expires)


def test_daily_portion_cap_rejects_ten_burgers():
    with pytest.raises(ValidationError):
        DietTargets(protein_g=50, carbs_g=250, fat_g=70, max_portions_per_day=10)


def test_candidates_use_the_oldest_purchase_first():
    older = _item(1, "milk", "dairy", 1, 0.80, bought_days_ago=8)
    newer = _item(2, "yogurt", "dairy", 1, 0.90, bought_days_ago=4)
    plan = select_candidates(
        [newer, older],
        CATALOG,
        max_portions_per_day=1,
        protein_g=100,
        carbs_g=100,
        fat_g=100,
        now=NOW,
    )
    assert [candidate.id for candidate in plan.candidates] == [1]
    assert plan.recipe is None


def test_candidates_stop_at_the_daily_portion_cap():
    burgers = _item(1, "burger", "meat", 10, 0.85)
    plan = select_candidates(
        [burgers],
        CATALOG,
        max_portions_per_day=4,
        protein_g=1000,
        carbs_g=1000,
        fat_g=1000,
        now=NOW,
    )
    assert plan.portions == 4
    assert plan.candidates[0].available_portions == 10


def test_candidates_stop_when_protein_is_used_up():
    burgers = _item(1, "burger", "meat", 10, 0.85)
    plan = select_candidates(
        [burgers],
        CATALOG,
        max_portions_per_day=6,
        protein_g=40,
        carbs_g=1000,
        fat_g=1000,
        now=NOW,
    )
    assert plan.candidates[0].portions == 1.6
    assert plan.protein_g == 40


def test_fresh_and_expired_food_are_not_cook_candidates():
    fresh = _item(1, "apple", "produce", 1, 0.70)
    ready = _item(2, "milk", "dairy", 1, 0.85)
    expired = _item(3, "yogurt", "dairy", 1, 1.10)
    plan = select_candidates(
        [fresh, ready, expired],
        CATALOG,
        max_portions_per_day=4,
        protein_g=100,
        carbs_g=100,
        fat_g=100,
        now=NOW,
    )
    assert [candidate.id for candidate in plan.candidates] == [2]


def test_notifications_warn_at_95_percent_and_throw_away_after_100():
    fresh = _item(1, "apple", "produce", 1, 0.85)
    warning = _item(2, "milk", "dairy", 1, 0.96)
    expired = _item(3, "yogurt", "dairy", 1, 1.05)
    notifications = build_notifications([expired, fresh, warning], NOW)
    assert [(item.fridge_item_id, item.kind) for item in notifications] == [
        (3, "throwaway"),
        (2, "expiring"),
    ]


def test_weekly_list_covers_eaten_close_and_trending_food():
    yogurt = _item(1, "yogurt", "dairy", 1, 0.90)
    bread_stock = _item(2, "bread", "grain", 1, 0.20)
    eaten = [
        Consumption("milk", "dairy", 2, NOW - timedelta(days=1)),
        Consumption("bread", "grain", 4, NOW - timedelta(days=1)),
        Consumption("old cheese", "dairy", 3, NOW - timedelta(days=40)),
    ]
    setpoints = [SetpointRow(7, "cheese", "dairy", 6, "accepted")]
    shopping = build_shopping_list(
        "weekly", NOW, [yogurt, bread_stock], eaten, setpoints
    )
    by_name = {line.name: line for line in shopping.lines}
    assert by_name["milk"].portions == 2
    assert by_name["milk"].reasons == ["consumed"]
    assert by_name["yogurt"].reasons == ["near_expiration"]
    assert by_name["bread"].reasons == ["consumed", "trending"]
    assert by_name["bread"].portions == 4
    assert by_name["cheese"].portions == 6
    assert by_name["cheese"].reasons == ["setpoint"]
    assert "old cheese" not in by_name


def test_monthly_list_projects_the_recent_pace():
    rice_stock = _item(1, "rice", "grain", 2, 0.10)
    eaten = [Consumption("rice", "grain", 1, NOW - timedelta(days=1))]
    shopping = build_shopping_list("monthly", NOW, [rice_stock], eaten, [])
    rice = shopping.lines[0]
    assert rice.reasons == ["consumed", "trending"]
    assert rice.portions == round(1 * 30 / 7 - 2, 2)


def test_fridge_list_is_fifo_for_the_owner():
    assert "user_id = %s" in SQL_LIST_FRIDGE
    assert "purchased_at ASC" in SQL_LIST_FRIDGE


def test_accepted_setpoint_is_left_alone():
    assert "status = 'proposed'" in SQL_UPSERT_SETPOINT


def test_shopping_periods_are_strategies():
    weekly = shopping_strategy("weekly")
    monthly = shopping_strategy("monthly")
    assert weekly.projected_use(7) == 7
    assert monthly.projected_use(7) == 30
    assert weekly.includes_accepted_setpoints()
    assert not monthly.includes_accepted_setpoints()
    with pytest.raises(ValueError):
        shopping_strategy("daily")


def test_kitchen_routes_are_registered(app):
    rules = {rule.rule for rule in app.url_map.iter_rules()}
    assert "/api/kitchen/candidates" in rules
    assert "/api/kitchen/notifications" in rules
    assert "/api/kitchen/shopping-lists/<period>" in rules
    assert "/api/kitchen/setpoints/<int:setpoint_id>/accept" in rules
