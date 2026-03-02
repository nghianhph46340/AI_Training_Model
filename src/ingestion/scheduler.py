"""
src/ingestion/scheduler.py — Chạy pipeline theo lịch định kỳ

Batch processing pipeline:
  1. Fetch submissions từ API
  2. Deduplicate
  3. Preprocess (clean + normalize)
  4. Filter (rule + LLM)
  5. Tag valid submissions
  6. Write tags về API

Hàm run_pipeline() được gọi bởi run.py theo schedule.
"""

from src.filters.filter_pipeline import FilterPipeline
from src.ingestion.api_client import APIClient
from src.preprocessing.cleaner import TextCleaner
from src.preprocessing.deduplicator import Deduplicator
from src.preprocessing.normalizer import TextNormalizer
from src.tagging.llm_tagger import LLMTagger
from src.tagging.tag_writer import TagWriter
from src.utils.logger import get_logger
from src.utils.metrics import get_metrics

logger = get_logger(__name__)
metrics = get_metrics()

# Singleton instances — khởi tạo 1 lần, dùng lại nhiều lần
_api_client = APIClient()
_cleaner = TextCleaner()
_normalizer = TextNormalizer()
_deduplicator = Deduplicator()
_filter_pipeline = FilterPipeline()
_tagger = LLMTagger()
_tag_writer = TagWriter()


def run_pipeline() -> dict:
    """
    Chạy toàn bộ batch pipeline một lần.

    Returns:
        Dict thống kê: {"fetched", "skipped", "spam", "valid", "tagged", "errors"}
    """
    logger.info("=" * 60)
    logger.info("🔄 Bắt đầu batch pipeline...")

    stats = {
        "fetched": 0,
        "skipped_duplicate": 0,
        "spam": 0,
        "valid": 0,
        "uncertain": 0,
        "tagged": 0,
        "tag_write_success": 0,
        "tag_write_failed": 0,
        "errors": 0,
    }

    try:
        # ── Bước 1: Fetch submissions ─────────────────────────
        submissions = _api_client.fetch_pending()
        stats["fetched"] = len(submissions)
        logger.info("📥 Fetched {} submissions", len(submissions))

        for sub in submissions:
            try:
                # ── Bước 2: Deduplicate ─────────────────────
                if _deduplicator.is_duplicate(sub.id, sub.text):
                    stats["skipped_duplicate"] += 1
                    continue

                # ── Bước 3: Preprocess ──────────────────────
                cleaned = _cleaner.clean(sub.text)
                normalized = _normalizer.normalize(cleaned)

                if not normalized.text.strip():
                    logger.debug("Bỏ qua submission rỗng sau clean: {}", sub.id)
                    continue

                # ── Bước 4: Filter ──────────────────────────
                filter_result = _filter_pipeline.run(
                    submission_id=sub.id,
                    text=normalized.text,
                )

                if filter_result.label == "spam":
                    stats["spam"] += 1
                    logger.info("🗑️  SPAM: {}", sub.id)
                    continue

                if filter_result.label == "uncertain":
                    stats["uncertain"] += 1
                    logger.info("❓ UNCERTAIN (cần review): {}", sub.id)
                    continue

                # ── Bước 5: Tag valid submissions ──────────
                stats["valid"] += 1
                tag_result = _tagger.tag(normalized.text)
                stats["tagged"] += 1

                # ── Bước 6: Ghi tag về API ──────────────────
                write_result = _tag_writer.write(
                    submission_id=sub.id,
                    tags=tag_result.tags,
                    is_urgent=tag_result.is_urgent,
                    summary=tag_result.summary,
                )

                if write_result.success:
                    stats["tag_write_success"] += 1
                else:
                    stats["tag_write_failed"] += 1

            except Exception as e:
                logger.error("Lỗi xử lý submission {}: {}", sub.id, e)
                stats["errors"] += 1

    except Exception as e:
        logger.error("Lỗi nghiêm trọng trong pipeline: {}", e)

    # Log thống kê
    logger.info("✅ Pipeline hoàn thành: {}", stats)
    metrics.log_summary()
    return stats
