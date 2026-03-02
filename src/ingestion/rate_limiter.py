"""
src/ingestion/rate_limiter.py — Giới hạn tốc độ gọi API

Đảm bảo không gọi API quá N lần mỗi giây/phút
để tránh bị block hoặc vi phạm rate limit của API nguồn.

Dùng token bucket algorithm đơn giản.
"""

import time
from threading import Lock

from src.utils.logger import get_logger

logger = get_logger(__name__)


class RateLimiter:
    """
    Token bucket rate limiter.

    Cách dùng:
        limiter = RateLimiter(max_calls=10, period_seconds=1)
        with limiter:
            # Code trong này sẽ không chạy quá 10 lần/giây
            call_api()
    """

    def __init__(self, max_calls: int = 10, period_seconds: float = 1.0):
        """
        Args:
            max_calls: Số lần gọi tối đa trong period
            period_seconds: Khoảng thời gian (giây)
        """
        self.max_calls = max_calls
        self.period = period_seconds
        self._calls: list[float] = []
        self._lock = Lock()

    def __enter__(self):
        self.wait()
        return self

    def __exit__(self, *args):
        pass

    def wait(self) -> None:
        """Chờ nếu cần để không vượt rate limit."""
        with self._lock:
            now = time.time()
            # Xóa timestamps cũ hơn 1 period
            self._calls = [t for t in self._calls if now - t < self.period]

            if len(self._calls) >= self.max_calls:
                # Chờ đến khi token cũ nhất hết hạn
                wait_time = self.period - (now - self._calls[0])
                if wait_time > 0:
                    logger.debug("Rate limit: chờ {:.2f}s", wait_time)
                    time.sleep(wait_time)

            self._calls.append(time.time())
