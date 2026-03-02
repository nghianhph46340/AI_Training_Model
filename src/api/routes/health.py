"""
src/api/routes/health.py — Health check endpoint

GET /health → Trả về trạng thái server và metrics cơ bản
"""

from fastapi import APIRouter
from src.api.schemas import HealthResponse
from src.utils.config import get_settings
from src.utils.metrics import get_metrics

router = APIRouter(tags=["Health"])
settings = get_settings()


@router.get("/health", response_model=HealthResponse, summary="Health Check")
def health_check():
    """Kiểm tra trạng thái hoạt động của server."""
    return HealthResponse(
        status="ok",
        version="1.0.0",
        environment=settings.log_level,
        metrics=get_metrics().get_summary(),
    )
