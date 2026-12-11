"""Request and response schemas for reserved salary accounts."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, SecretStr, field_validator


class SalaryAccountCreate(BaseModel):
    """Sensitive BVN used when requesting a salary account."""

    bvn: SecretStr

    @field_validator("bvn")
    @classmethod
    def validate_bvn(cls, value: SecretStr) -> SecretStr:
        """Require the supplied BVN to contain exactly eleven digits.

        Args:
            value: Secret-wrapped BVN supplied in the request.

        Returns:
            The validated secret value.

        Raises:
            ValueError: If the BVN is not exactly eleven digits.
        """
        if not value.get_secret_value().isdigit() or len(value.get_secret_value()) != 11:
            raise ValueError("BVN must contain exactly 11 digits")
        return value


class SalaryAccountResponse(BaseModel):
    """Public details of a reserved salary account."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    provider: str
    account_number: str
    account_name: str
    bank_name: str
    currency: str
    is_active: bool
    created_at: datetime