
"""Request and response schemas for identity and liveness verification."""

from datetime import date

from pydantic import BaseModel, Field


class BVNVerificationRequest(BaseModel):
    """BVN and identity details submitted for verification."""

    bvn: str = Field(pattern=r"^\d{11}$")
    first_name: str = Field(min_length=2, max_length=100)
    last_name: str = Field(min_length=2, max_length=100)
    date_of_birth: date


class LivenessVerificationRequest(BaseModel):
    """Base64-encoded image submitted for a liveness check."""

    image: str = Field(min_length=100, max_length=10_000_000)


class KYCResponse(BaseModel):
    """Verification outcome and current KYC state."""

    status: str
    message: str
    bvn_status: str
    liveness_status: str
