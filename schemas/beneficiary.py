from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_serializer


class BeneficiaryCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    bank_name: str = Field(min_length=2, max_length=100)
    bank_code: str = Field(min_length=3, max_length=10)
    account_number: str = Field(min_length=10, max_length=20)


class BeneficiaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    bank_name: str
    bank_code: str
    account_number: str
    is_active: bool
    created_at: datetime

    @field_serializer("account_number")
    def mask_account_number(self, value: str) -> str:
        return f"******{value[-4:]}"


class BeneficiaryUpdate(BaseModel):
    is_active: bool