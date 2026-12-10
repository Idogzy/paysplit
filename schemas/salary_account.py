from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class SalaryAccountCreate(BaseModel):
    bvn: SecretStr = Field(pattern=r"^\d{11}$")


class SalaryAccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    provider: str
    account_number: str
    account_name: str
    bank_name: str
    currency: str
    is_active: bool
    created_at: datetime