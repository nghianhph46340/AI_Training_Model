"""
src/api/schemas.py — Pydantic models cho Request/Response API

Định nghĩa cấu trúc dữ liệu vào/ra cho tất cả endpoints.
FastAPI dùng các model này để:
  - Validate request body tự động
  - Tạo API documentation (Swagger) tự động
"""

from pydantic import BaseModel, Field


# ── Shared ─────────────────────────────────────────────────

class SubmissionInput(BaseModel):
    """Dữ liệu đầu vào cho một submission."""
    text: str = Field(
        ...,
        min_length=1,
        max_length=10_000,
        description="Nội dung submission cần xử lý",
        examples=["App bị lỗi khi tôi cố đăng nhập bằng tài khoản Google"],
    )
    submission_id: str | None = Field(
        default=None,
        description="ID submission trong hệ thống ngoài (tuỳ chọn)",
        examples=["sub_001"],
    )
    metadata: dict = Field(
        default_factory=dict,
        description="Metadata bổ sung (tuỳ chọn)",
    )


# ── Filter Endpoint ─────────────────────────────────────────

class FilterRequest(SubmissionInput):
    """Request body cho POST /api/v1/filter"""
    pass


class FilterResponse(BaseModel):
    """Response cho POST /api/v1/filter"""
    submission_id: str
    label: str = Field(description="spam | valid | uncertain")
    confidence: float = Field(ge=0.0, le=1.0)
    reason: str
    filter_method: str = Field(description="rule | llm | rule+llm")
    rule_score: int
    rules_matched: list[str]
    llm_used: bool
    processing_time_ms: float


# ── Tag Endpoint ────────────────────────────────────────────

class TagRequest(SubmissionInput):
    """Request body cho POST /api/v1/tag"""
    skip_filter: bool = Field(
        default=False,
        description="True: bỏ qua bước filter, tag thẳng",
    )


class TagResponse(BaseModel):
    """Response cho POST /api/v1/tag"""
    submission_id: str
    tags: list[str]
    confidence: float = Field(ge=0.0, le=1.0)
    is_urgent: bool
    summary: str
    processing_time_ms: float


# ── Process Endpoint (Filter + Tag) ─────────────────────────

class ProcessRequest(SubmissionInput):
    """Request body cho POST /api/v1/process (filter + tag cùng lúc)"""
    write_tags: bool = Field(
        default=False,
        description="True: tự động ghi tag về External API sau khi phân loại",
    )


class ProcessResponse(BaseModel):
    """Response cho POST /api/v1/process"""
    submission_id: str
    action_taken: str = Field(description="tagged | rejected | needs_review")
    filter_result: FilterResponse
    tag_result: TagResponse | None = Field(
        default=None,
        description="null nếu submission bị reject là spam",
    )
    tags_written: bool = Field(
        default=False,
        description="True nếu tags đã được ghi về External API",
    )
    total_processing_time_ms: float


# ── Health Endpoint ──────────────────────────────────────────

class HealthResponse(BaseModel):
    """Response cho GET /health"""
    status: str = "ok"
    version: str
    environment: str
    metrics: dict


# ── Error ────────────────────────────────────────────────────

class ErrorResponse(BaseModel):
    """Format lỗi chuẩn hóa."""
    error: str
    detail: str = ""
