import uuid
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.schemas.common import ORMModel

ItemName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
Category = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Price = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]


class CatalogItemCreate(BaseModel):
    name_ar: ItemName
    name_en: ItemName | None = None
    description: Annotated[str, StringConstraints(max_length=2000)] | None = None
    price: Price
    currency: Currency = "EGP"
    category: Category | None = None
    is_available: bool = True


class CatalogItemUpdate(BaseModel):
    name_ar: ItemName | None = None
    name_en: ItemName | None = None
    description: Annotated[str, StringConstraints(max_length=2000)] | None = None
    price: Price | None = None
    currency: Currency | None = None
    category: Category | None = None
    is_available: bool | None = None


class CatalogItemOut(ORMModel):
    id: uuid.UUID
    name_ar: str
    name_en: str | None
    description: str | None
    price: Decimal
    currency: str
    category: str | None
    is_available: bool
    created_at: datetime
