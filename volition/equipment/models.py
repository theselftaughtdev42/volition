"""What the business owns: each asset and what it cost when bought. Money is held in integer pence, in GBP."""

from datetime import date
from typing import Annotated, Literal

from pydantic import Field

from volition.core.models import Model

Category = Literal["computer", "phone", "furniture", "other"]

CATEGORIES: dict[Category, str] = {
    "computer": "Computer",
    "phone": "Phone",
    "furniture": "Furniture",
    "other": "Other",
}

#: The most a cost can be (just under £1bn), so totals stay well inside SQLite's 64-bit INTEGER.
MAX_PENCE = 99_999_999_999

Pence = Annotated[int, Field(ge=0, le=MAX_PENCE)]


class AssetDetails(Model):
    """Everything the asset form edits."""

    name: Annotated[str, Field(min_length=1)]
    category: Category
    bought_on: date
    #: What it cost to buy, in GBP pence.
    cost: Pence
    supplier: str | None = None
    serial: str | None = None
    notes: str | None = None


class AssetRecord(AssetDetails):
    #: A UUIDv7, as text.
    id: str
