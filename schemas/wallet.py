"""Request and response schemas for wallet operations."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class WalletCreate(BaseModel):
    """Validated name and currency for creating a wallet."""

    name: str = Field(min_length=2, max_length=100)
    currency: str = Field(default="NGN", min_length=3, max_length=3)


class WalletResponse(BaseModel):
    """Wallet details and its current balance."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    currency: str
    balance_kobo: int = 0
    is_active: bool
    created_at: datetime


class WalletUpdate(BaseModel):
    """Optional fields that may be updated on a wallet."""

    name: str | None = Field(default=None, min_length=2, max_length=100)
    is_active: bool | None = None