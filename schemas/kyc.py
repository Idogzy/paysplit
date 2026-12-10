
from datetime import date

from pydantic import BaseModel, Field


class BVNVerificationRequest(BaseModel):
    bvn: str = Field(pattern=r"^\d{11}$")
    first_name: str = Field(min_length=2, max_length=100)
    last_name: str = Field(min_length=2, max_length=100)
    date_of_birth: date


class LivenessVerificationRequest(BaseModel):
    image: str = Field(min_length=100, max_length=10_000_000)


class KYCResponse(BaseModel):
    status: str
    message: str
    bvn_status: str
    liveness_status: str
