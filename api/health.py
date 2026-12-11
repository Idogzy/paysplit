"""HTTP health-check endpoint."""

from fastapi import APIRouter
from schemas.health import HealthResponse

router = APIRouter()

@router.get("/health", response_model=HealthResponse)
def health_check():
    """Return a static healthy status for the API process.

    Returns:
        A health status and human-readable service message.
    """
    return {"status": "healthy", "message": "PaySplit API is running"}