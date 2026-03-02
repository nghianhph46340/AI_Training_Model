"""
src/api/routes/filter.py — Filter endpoint

POST /api/v1/filter → Phân loại submission (spam/valid/uncertain)
"""

import time
import uuid

from fastapi import APIRouter

from src.api.schemas import FilterRequest, FilterResponse
from src.filters.filter_pipeline import FilterPipeline
from src.preprocessing.cleaner import TextCleaner
from src.preprocessing.normalizer import TextNormalizer
from src.utils.logger import get_logger

router = APIRouter(prefix="/api/v1", tags=["Filter"])
logger = get_logger(__name__)

# Singleton instances
_pipeline = FilterPipeline()
_cleaner = TextCleaner()
_normalizer = TextNormalizer()


@router.post(
    "/filter",
    response_model=FilterResponse,
    summary="Phân loại Spam",
    description="Nhận nội dung submission và phân loại: spam | valid | uncertain",
)
def filter_submission(request: FilterRequest) -> FilterResponse:
    """
    Phân loại một submission.

    - **text**: Nội dung cần phân tích (bắt buộc)
    - **submission_id**: ID từ hệ thống ngoài (tuỳ chọn, tự sinh nếu không có)
    """
    submission_id = request.submission_id or f"api_{uuid.uuid4().hex[:8]}"
    start = time.time()

    # Preprocess
    cleaned = _cleaner.clean(request.text)
    normalized = _normalizer.normalize(cleaned)

    # Filter
    result = _pipeline.run(
        submission_id=submission_id,
        text=normalized.text or cleaned,
    )

    elapsed_ms = (time.time() - start) * 1000

    return FilterResponse(
        submission_id=submission_id,
        label=result.label,
        confidence=result.confidence,
        reason=result.reason,
        filter_method=result.filter_method,
        rule_score=result.rule_score,
        rules_matched=result.rule_matched,
        llm_used=result.llm_used,
        processing_time_ms=round(elapsed_ms, 2),
    )
