"""Request and response schemas for split allocation rules."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class SplitRuleCreate(BaseModel):
    """Validated destination and allocation settings for a new rule."""

    wallet_id: UUID | None = None
    beneficiary_id: UUID | None = None
    allocation_type: str
    fixed_amount_kobo: int | None = Field(default=None, gt=0)
    percentage_basis_points: int | None = Field(default=None, ge=1, le=10000)
    priority: int = Field(ge=1, le=10)

    @model_validator(mode="after")
    def validate_rule(self):
        """Ensure the destination and allocation fields form one valid rule.

        Returns:
            This validated schema instance.

        Raises:
            ValueError: If the destination or allocation configuration is
                inconsistent.
        """
        if (self.wallet_id is None) == (self.beneficiary_id is None):
            raise ValueError("Select exactly one destination")

        if self.allocation_type == "fixed":
            if self.fixed_amount_kobo is None or self.percentage_basis_points is not None:
                raise ValueError("A fixed rule requires only fixed_amount_kobo")

        elif self.allocation_type == "percentage":
            if self.percentage_basis_points is None or self.fixed_amount_kobo is not None:
                raise ValueError("A percentage rule requires only percentage_basis_points")

        else:
            raise ValueError("allocation_type must be fixed or percentage")

        return self


class SplitRuleUpdate(BaseModel):
    """Optional fields that may be changed on an existing split rule."""

    priority: int | None = Field(default=None, ge=1, le=10)
    is_active: bool | None = None


class SplitRuleResponse(BaseModel):
    """Public split rule details and current activation state."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    wallet_id: UUID | None
    beneficiary_id: UUID | None
    allocation_type: str
    fixed_amount_kobo: int | None
    percentage_basis_points: int | None
    priority: int
    is_active: bool
    created_at: datetime