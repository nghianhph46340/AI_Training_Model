"""
src/filters/filter_pipeline.py — Kết hợp rule + LLM filter

Pipeline logic:
  1. Rule filter trước (nhanh, miễn phí)
     - Score cao (>= threshold)  → SPAM ngay (bỏ qua LLM)
     - Score = 0                 → VALID ngay (bỏ qua LLM) *
     - Score nằm giữa            → Đưa qua LLM
  2. LLM filter (chính xác hơn, có phí)
     - Xử lý các case uncertain từ rule filter

* Lưu ý: Score = 0 vẫn CÓ THỂ là spam tinh vi.
  Bạn có thể cấu hình để LUÔN gọi LLM nếu muốn an toàn hơn.
"""

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from src.filters.llm_filter import LLMFilter
from src.filters.rule_filter import RuleFilter
from src.utils.config import get_settings
from src.utils.logger import get_logger
from src.utils.metrics import get_metrics

logger = get_logger(__name__)
settings = get_settings()


@dataclass
class FilterResult:
    """Kết quả cuối cùng từ toàn bộ filter pipeline."""
    submission_id: str
    label: str              # "spam" | "valid" | "uncertain"
    confidence: float       # 0.0 → 1.0
    reason: str
    filter_method: str      # "rule" | "llm" | "rule+llm"
    rule_score: int
    rule_matched: list[str]
    llm_used: bool
    processing_time_ms: float = 0.0


class FilterPipeline:
    """
    Pipeline kết hợp rule-based + LLM filter.

    Cách dùng:
        pipeline = FilterPipeline()
        result = pipeline.run(submission_id="sub_001", text="nội dung...")
    """

    def __init__(self, always_use_llm: bool = False):
        """
        Args:
            always_use_llm: True để luôn qua LLM dù rule đã quyết định.
                            Cho kết quả chính xác hơn nhưng tốn tiền hơn.
        """
        self.rule_filter = RuleFilter()
        self.llm_filter = LLMFilter()
        self.always_use_llm = always_use_llm
        self.metrics = get_metrics()
        self._ensure_log_dirs()

    def run(self, submission_id: str, text: str) -> FilterResult:
        """
        Chạy toàn bộ filter pipeline.

        Args:
            submission_id: ID của submission
            text: Văn bản đã qua preprocessing

        Returns:
            FilterResult với quyết định cuối cùng
        """
        import time
        start = time.time()

        # ── Bước 1: Rule filter ─────────────────────────────
        rule_result = self.rule_filter.filter(text)
        llm_used = False
        llm_result = None

        # ── Bước 2: Quyết định có cần LLM không ────────────
        if rule_result.is_spam and not self.always_use_llm:
            # Rule đã chắc chắn là spam → không cần LLM
            label = "spam"
            confidence = min(0.95, 0.6 + rule_result.score * 0.1)
            reason = f"Rule filter: {', '.join(rule_result.matched_rules)}"
            method = "rule"

        elif rule_result.score == 0 and not self.always_use_llm:
            # Không có rule nào match → valid (nhanh)
            label = "valid"
            confidence = 0.70  # Vừa đủ tự tin, không 100%
            reason = "Không có dấu hiệu spam qua rule filter"
            method = "rule"

        else:
            # Uncertain hoặc always_use_llm → gọi LLM
            llm_result = self.llm_filter.filter(text)
            llm_used = True
            label = llm_result.label
            confidence = llm_result.confidence
            reason = llm_result.reason
            method = "rule+llm" if rule_result.score > 0 else "llm"

        elapsed_ms = (time.time() - start) * 1000

        result = FilterResult(
            submission_id=submission_id,
            label=label,
            confidence=confidence,
            reason=reason,
            filter_method=method,
            rule_score=rule_result.score,
            rule_matched=rule_result.matched_rules,
            llm_used=llm_used,
            processing_time_ms=round(elapsed_ms, 2),
        )

        # ── Ghi audit log ────────────────────────────────────
        self._write_audit_log(result, text)
        self.metrics.increment(f"pipeline.{label}")

        logger.info(
            "Filter: id={} label={} method={} confidence={:.2f} time={:.0f}ms",
            submission_id, label, method, confidence, elapsed_ms,
        )
        return result

    def _write_audit_log(self, result: FilterResult, text: str) -> None:
        """Ghi kết quả vào audit log (JSONL format)."""
        try:
            log_entry = {
                "ts": datetime.now(timezone.utc).isoformat(),
                "id": result.submission_id,
                "text_preview": text[:100],
                "label": result.label,
                "confidence": result.confidence,
                "method": result.filter_method,
                "rule_score": result.rule_score,
                "rules_matched": result.rule_matched,
                "llm_used": result.llm_used,
                "reason": result.reason,
                "processing_time_ms": result.processing_time_ms,
            }
            with open(settings.audit_log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.error("Lỗi ghi audit log: {}", e)

    def _ensure_log_dirs(self) -> None:
        """Tạo thư mục log nếu chưa tồn tại."""
        settings.audit_log_path.parent.mkdir(parents=True, exist_ok=True)
        settings.error_log_path.parent.mkdir(parents=True, exist_ok=True)
