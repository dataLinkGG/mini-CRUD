from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Category = Literal["produce", "dairy", "meat", "grain", "pantry"]
SetpointStatus = Literal["proposed", "accepted", "rejected"]
ShoppingPeriod = Literal["weekly", "monthly"]
NotificationKind = Literal["expiring", "throwaway"]


class CatalogEntry(BaseModel):
    category: Category
    protein_g: float
    carbs_g: float
    fat_g: float


class DietTargets(BaseModel):
    protein_g: float = Field(gt=0, le=300)
    carbs_g: float = Field(gt=0, le=800)
    fat_g: float = Field(gt=0, le=300)
    max_portions_per_day: int = Field(ge=1, le=6)


class FridgeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    category: Category
    portions: float = Field(gt=0, le=100)
    purchased_at: datetime
    expires_at: datetime

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip()
        return value

    @model_validator(mode="after")
    def expires_after_purchase(self):
        if self.expires_at <= self.purchased_at:
            raise ValueError("expires_at must be after purchased_at")
        return self


class FridgeItem(BaseModel):
    id: int
    name: str
    category: Category
    portions: float
    purchased_at: datetime
    expires_at: datetime
    life_used: float


class ConsumeRequest(BaseModel):
    portions: float = Field(gt=0, le=100)


class ConsumeResult(BaseModel):
    name: str
    portions: float
    remaining_portions: float
    removed: bool


class CookCandidate(BaseModel):
    id: int
    name: str
    category: Category
    portions: float
    available_portions: float
    purchased_at: datetime
    expires_at: datetime
    life_used: float


class CookPlan(BaseModel):
    max_portions_per_day: int
    portions: float
    protein_g: float
    carbs_g: float
    fat_g: float
    candidates: list[CookCandidate]
    recipe: None = None


class FoodNotification(BaseModel):
    fridge_item_id: int
    name: str
    kind: NotificationKind
    life_used: float


class SetpointRead(BaseModel):
    id: int
    name: str
    category: Category
    portions: float
    status: SetpointStatus


class ShoppingLine(BaseModel):
    name: str
    category: Category
    portions: float
    reasons: list[str]


class ShoppingList(BaseModel):
    period: ShoppingPeriod
    lines: list[ShoppingLine]
