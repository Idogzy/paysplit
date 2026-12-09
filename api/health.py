from fastapi import APIRouter
from schemas.health import HealthResponse

router = APIRouter()

@router.get("/health", response_model=HealthResponse)
def health_check():
    return {"status": "healthy", "message": "PaySplit API is running"}