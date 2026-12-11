"""Response schema for the service health endpoint."""

from pydantic import BaseModel

class HealthResponse(BaseModel):
    """Health status and human-readable service message."""

    status: str
    message: str