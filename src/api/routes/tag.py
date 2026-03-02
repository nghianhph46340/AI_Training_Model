"""
src/api/routes/tag.py — Tag endpoints

POST /api/v1/tag     → Chỉ gán tag (không filter)
POST /api/v1/process → Filter + Tag trong 1 request
"""

import time
import uuid

from fastapi import APIRouter

from src.api.schemas import (
    FilterResponse,
    ProcessRequest,
    ProcessResponse,
    TagRequest,
    TagResponse,
)
from src.filters.filter_pipeline import FilterPipeline
from src.preprocessing.cleaner import TextCleaner
from src.preprocessing.normalizer import TextNormalizer
from src.tagging.llm_tagger import LLMTagger
from src.tagging.tag_writer import TagWriter
from src.utils.logger import get_logger

router = APIRouter(prefix="/api/v1", tags=["Tagging"])
logger = get_logger(__name__)

# Singleton instances
_pipeline = FilterPipeline()
_tagger = LLMTagger()
_tag_writer = TagWriter()
_cleaner = TextCleaner()
_normalizer = TextNormalizer()


@router.post(
    "/tag",
    response_model=TagResponse,
    summary="Gán Tag tự động",
    description="Gán tags cho submission (bỏ qua bước filter)",
)
def tag_submission(request: TagRequest) -> TagResponse:
    """
    Gán tag cho một submission mà không cần filter.

    - **text**: Nội dung cần gán tag
    - **skip_filter**: Luôn True ở endpoint này (đã filter trước nếu cần)
    """
    submission_id = request.submission_id or f"api_{uuid.uuid4().hex[:8]}"
    start = time.time()

    cleaned = _cleaner.clean(request.text)
    normalized = _normalizer.normalize(cleaned)
    tag_result = _tagger.tag(normalized.text or cleaned)

    elapsed_ms = (time.time() - start) * 1000

    return TagResponse(
        submission_id=submission_id,
        tags=tag_result.tags,
        confidence=tag_result.confidence,
        is_urgent=tag_result.is_urgent,
        summary=tag_result.summary,
        processing_time_ms=round(elapsed_ms, 2),
    )


@router.post(
    "/process",
    response_model=ProcessResponse,
    summary="Xử lý đầy đủ (Filter + Tag)",
    description="Filter spam rồi gán tag trong một request duy nhất",
)
def process_submission(request: ProcessRequest) -> ProcessResponse:
    """
    Xử lý toàn bộ pipeline: filter → tag → (ghi tag về API).

    - **write_tags**: Nếu True, sẽ gọi External API để ghi tag sau khi phân loại
    """
    submission_id = request.submission_id or f"api_{uuid.uuid4().hex[:8]}"
    total_start = time.time()

    # Preprocess
    cleaned = _cleaner.clean(request.text)
    normalized = _normalizer.normalize(cleaned)
    text = normalized.text or cleaned

    # ── Bước 1: Filter ──────────────────────────────────────
    filter_result = _pipeline.run(submission_id=submission_id, text=text)

    filter_resp = FilterResponse(
        submission_id=submission_id,
        label=filter_result.label,
        confidence=filter_result.confidence,
        reason=filter_result.reason,
        filter_method=filter_result.filter_method,
        rule_score=filter_result.rule_score,
        rules_matched=filter_result.rule_matched,
        llm_used=filter_result.llm_used,
        processing_time_ms=filter_result.processing_time_ms,
    )

    # ── Spam hoặc uncertain → không tag ─────────────────────
    if filter_result.label in ("spam", "uncertain"):
        action = "rejected" if filter_result.label == "spam" else "needs_review"
        total_ms = (time.time() - total_start) * 1000
        return ProcessResponse(
            submission_id=submission_id,
            action_taken=action,
            filter_result=filter_resp,
            tag_result=None,
            tags_written=False,
            total_processing_time_ms=round(total_ms, 2),
        )

    # ── Bước 2: Tag ─────────────────────────────────────────
    tag_result = _tagger.tag(text)
    tag_resp = TagResponse(
        submission_id=submission_id,
        tags=tag_result.tags,
        confidence=tag_result.confidence,
        is_urgent=tag_result.is_urgent,
        summary=tag_result.summary,
        processing_time_ms=0.0,
    )

    # ── Bước 3: Write tags (tuỳ chọn) ───────────────────────
    tags_written = False
    if request.write_tags:
        write_result = _tag_writer.write(
            submission_id=submission_id,
            tags=tag_result.tags,
            is_urgent=tag_result.is_urgent,
            summary=tag_result.summary,
        )
        tags_written = write_result.success

    total_ms = (time.time() - total_start) * 1000
    return ProcessResponse(
        submission_id=submission_id,
        action_taken="tagged",
        filter_result=filter_resp,
        tag_result=tag_resp,
        tags_written=tags_written,
        total_processing_time_ms=round(total_ms, 2),
    )
