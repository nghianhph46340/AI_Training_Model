"""
src/ingestion/api_client.py — Kéo submissions từ External API

Chức năng:
  - Gọi GET API để lấy danh sách submissions mới (có pagination)
  - Retry tự động khi lỗi
  - Lưu raw data vào data/raw/
  - Tôn trọng rate limit

Bạn cần điều chỉnh:
  - Endpoint URL trong _build_url()
  - Format response trong _parse_response() cho phù hợp với API thật
"""

import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import httpx

from src.ingestion.rate_limiter import RateLimiter
from src.utils.config import get_settings
from src.utils.logger import get_logger
from src.utils.metrics import get_metrics

logger = get_logger(__name__)
settings = get_settings()

MAX_RETRIES = 3
RETRY_DELAY = 2.0


@dataclass
class Submission:
    """Đại diện cho một submission từ API ngoài."""
    id: str
    text: str
    user_id: str = ""
    created_at: str = ""
    metadata: dict = field(default_factory=dict)
    raw: dict = field(default_factory=dict)  # Raw data từ API


class APIClient:
    """
    Client kéo submissions từ External API.

    Cách dùng:
        client = APIClient()
        submissions = client.fetch_pending(limit=50)
        for sub in submissions:
            print(sub.id, sub.text)
    """

    def __init__(self):
        self.base_url = settings.source_api_base_url.rstrip("/")
        self.api_key = settings.source_api_key
        self.batch_size = settings.batch_size
        self.raw_path = settings.raw_data_path
        self.raw_path.mkdir(parents=True, exist_ok=True)
        self.rate_limiter = RateLimiter(max_calls=5, period_seconds=1.0)
        self.metrics = get_metrics()

    def fetch_pending(
        self,
        limit: int | None = None,
        since_id: str | None = None,
    ) -> list[Submission]:
        """
        Lấy submissions chưa được xử lý.

        Args:
            limit: Số submissions tối đa (default: batch_size từ config)
            since_id: Chỉ lấy submissions sau ID này (pagination)

        Returns:
            Danh sách Submission objects
        """
        if not self.base_url:
            logger.warning("SOURCE_API_BASE_URL chưa cấu hình — returning empty list")
            return []

        limit = limit or self.batch_size
        params = {"status": "pending", "limit": limit}
        if since_id:
            params["since_id"] = since_id

        raw_data = self._get_with_retry(
            endpoint="/submissions",
            params=params,
        )

        if not raw_data:
            return []

        # Lưu raw response
        self._save_raw(raw_data)

        # Parse thành Submission objects
        # ⚠️ Điều chỉnh _parse_response() cho phù hợp với API thật của bạn
        submissions = self._parse_response(raw_data)
        logger.info("Fetched {} submissions từ API", len(submissions))
        self.metrics.increment("ingestion.fetched", len(submissions))
        return submissions

    def _get_with_retry(
        self, endpoint: str, params: dict
    ) -> dict | None:
        """Gọi GET request với retry logic."""
        url = f"{self.base_url}/{settings.source_api_version}{endpoint}"

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                with self.rate_limiter:
                    with httpx.Client(timeout=30.0) as client:
                        response = client.get(
                            url,
                            params=params,
                            headers={
                                "Authorization": f"Bearer {self.api_key}",
                                "Accept": "application/json",
                            },
                        )

                if response.status_code == 200:
                    return response.json()

                logger.warning(
                    "API error (attempt {}/{}): status={}", attempt, MAX_RETRIES, response.status_code
                )

            except httpx.TimeoutException:
                logger.warning("Timeout (attempt {}/{})", attempt, MAX_RETRIES)
            except Exception as e:
                logger.error("Request error (attempt {}/{}): {}", attempt, MAX_RETRIES, e)

            if attempt < MAX_RETRIES:
                import time
                time.sleep(RETRY_DELAY * attempt)

        self.metrics.increment("ingestion.fetch_error")
        return None

    def _parse_response(self, raw: dict) -> list[Submission]:
        """
        Parse API response thành list Submission.

        ⚠️ QUAN TRỌNG: Điều chỉnh hàm này cho phù hợp với
        cấu trúc JSON thật của API bạn đang dùng.

        Giả sử API trả về format:
        {
            "data": [
                {"id": "...", "content": "...", "author_id": "...", "created_at": "..."},
                ...
            ],
            "meta": {"total": 100, "next_cursor": "..."}
        }
        """
        submissions = []
        items = raw.get("data", raw.get("submissions", raw.get("items", [])))

        for item in items:
            try:
                sub = Submission(
                    id=str(item.get("id", "")),
                    text=str(item.get("content", item.get("text", item.get("body", "")))),
                    user_id=str(item.get("author_id", item.get("user_id", ""))),
                    created_at=str(item.get("created_at", "")),
                    metadata={k: v for k, v in item.items()
                               if k not in ("id", "content", "text", "body", "author_id")},
                    raw=item,
                )
                if sub.id and sub.text:
                    submissions.append(sub)
            except Exception as e:
                logger.warning("Lỗi parse submission item: {}", e)

        return submissions

    def _save_raw(self, data: dict) -> None:
        """Lưu raw API response vào file."""
        try:
            ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            path = self.raw_path / f"raw_{ts}.json"
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning("Lỗi lưu raw data: {}", e)
