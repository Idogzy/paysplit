"""Request and response schemas for bank beneficiaries."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_serializer


class BeneficiaryCreate(BaseModel):
    """Validated bank account details for creating a beneficiary."""

    full_name: str = Field(min_length=2, max_length=150)
    bank_name: str = Field(min_length=2, max_length=100)
    bank_code: str = Field(min_length=3, max_length=10)
    account_number: str = Field(min_length=10, max_length=20)


class BeneficiaryResponse(BaseModel):
    """Beneficiary data returned to a client with its account masked."""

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
        """Mask an account number, retaining only its final four digits.

        Args:
            value: The unmasked account number stored on the model.

        Returns:
            A masked account number suitable for API responses.
        """
        return f"******{value[-4:]}"


class BeneficiaryUpdate(BaseModel):
    """Fields that may be changed on an existing beneficiary."""

    is_active: bool