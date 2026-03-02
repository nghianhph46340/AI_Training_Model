"""
src/tagging/tag_writer.py — Ghi tags ngược lại External API

Sau khi LLMTagger đã xác định tags, module này
gọi API ngoài để cập nhật submission với tags đó.

Hỗ trợ:
  - Single write
  - Batch write (nhiều submissions cùng lúc)
  - Retry khi lỗi
"""

import time
from dataclasses import dataclass

import httpx

from src.utils.config import get_settings
from src.utils.logger import get_logger
from src.utils.metrics import get_metrics

logger = get_logger(__name__)
settings = get_settings()

MAX_RETRIES = 3
RETRY_DELAY_SECONDS = 2


@dataclass
class WriteResult:
    """Kết quả ghi tag vào external API."""
    submission_id: str
    success: bool
    status_code: int = 0
    error_message: str = ""
    retries: int = 0


class TagWriter:
    """
    Ghi tag vào external API sau khi đã phân loại.

    Cách dùng:
        writer = TagWriter()
        result = writer.write(submission_id="sub_001", tags=["bug", "urgent"], is_urgent=True)
    """

    def __init__(self):
        self.base_url = settings.tag_api_base_url
        self.api_key = settings.tag_api_key
        self.metrics = get_metrics()

        if not self.base_url:
            logger.warning("TAG_API_BASE_URL chưa được cấu hình — write sẽ skip!")

    def write(
        self,
        submission_id: str,
        tags: list[str],
        is_urgent: bool = False,
        summary: str = "",
    ) -> WriteResult:
        """
        Ghi tags cho một submission.

        Args:
            submission_id: ID submission trong hệ thống ngoài
            tags: Danh sách tags cần gán
            is_urgent: Có cần escalate không
            summary: Tóm tắt từ LLM

        Returns:
            WriteResult với trạng thái thành công/thất bại
        """
        if not self.base_url:
            logger.info("Tag write skipped — no API URL configured (submission: {})", submission_id)
            return WriteResult(submission_id=submission_id, success=True, status_code=0)

        payload = {
            "submission_id": submission_id,
            "tags": tags,
            "is_urgent": is_urgent,
            "ai_summary": summary,
            "processed_by": "spam-filter-poc",
        }

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                with httpx.Client(timeout=10.0) as client:
                    response = client.patch(
                        f"{self.base_url}/submissions/{submission_id}/tags",
                        json=payload,
                        headers={
                            "Authorization": f"Bearer {self.api_key}",
                            "Content-Type": "application/json",
                        },
                    )

                if response.status_code in (200, 201, 204):
                    self.metrics.increment("tag_writer.success")
                    logger.info(
                        "Tags written: submission={} tags={} status={}",
                        submission_id, tags, response.status_code,
                    )
                    return WriteResult(
                        submission_id=submission_id,
                        success=True,
                        status_code=response.status_code,
                        retries=attempt - 1,
                    )
                else:
                    logger.warning(
                        "Tag write failed (attempt {}/{}): status={} body={}",
                        attempt, MAX_RETRIES, response.status_code, response.text[:200],
                    )

            except httpx.TimeoutException:
                logger.warning("Tag write timeout (attempt {}/{}): {}", attempt, MAX_RETRIES, submission_id)
            except Exception as e:
                logger.error("Tag write error (attempt {}/{}): {}", attempt, MAX_RETRIES, e)

            if attempt < MAX_RETRIES:
                time.sleep(RETRY_DELAY_SECONDS * attempt)  # Exponential backoff

        # Hết retry
        self.metrics.increment("tag_writer.failed")
        return WriteResult(
            submission_id=submission_id,
            success=False,
            error_message=f"Thất bại sau {MAX_RETRIES} lần thử",
            retries=MAX_RETRIES,
        )

    def write_batch(
        self,
        items: list[dict],
    ) -> list[WriteResult]:
        """
        Ghi tags cho nhiều submissions.

        Args:
            items: List dicts với keys: submission_id, tags, is_urgent, summary

        Returns:
            List WriteResult tương ứng
        """
        results = []
        for item in items:
            result = self.write(
                submission_id=item["submission_id"],
                tags=item.get("tags", []),
                is_urgent=item.get("is_urgent", False),
                summary=item.get("summary", ""),
            )
            results.append(result)
        return results
