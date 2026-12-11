"""Response schema for the authenticated user's profile."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

class UserResponse(BaseModel):
    """Public profile fields returned to a client."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    email: str
    phone_number: str | None
    email_verified: bool
    role: str
    kyc_status: str
    created_at: datetime