"""
src/utils/metrics.py — Theo dõi metrics và statistics của hệ thống

Đếm số spam, valid, uncertain mỗi session và mỗi giờ.
Sau này có thể tích hợp Prometheus / Grafana nếu cần.
"""

import json
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from threading import Lock

from src.utils.logger import get_logger

logger = get_logger(__name__)


class Metrics:
    """
    Bộ đếm metrics đơn giản dùng trong memory.
    Thread-safe với Lock.
    """

    def __init__(self):
        self._lock = Lock()
        self._counters: dict = defaultdict(int)
        self._latencies: dict = defaultdict(list)
        self._start_time = time.time()

    def increment(self, key: str, value: int = 1) -> None:
        """Tăng counter."""
        with self._lock:
            self._counters[key] += value

    def record_latency(self, key: str, latency_ms: float) -> None:
        """Ghi lại latency (ms) cho một operation."""
        with self._lock:
            self._latencies[key].append(latency_ms)

    def get_summary(self) -> dict:
        """Trả về summary metrics."""
        with self._lock:
            uptime_seconds = int(time.time() - self._start_time)
            summary = {
                "uptime_seconds": uptime_seconds,
                "counters": dict(self._counters),
                "latency_avg_ms": {
                    k: round(sum(v) / len(v), 2) if v else 0
                    for k, v in self._latencies.items()
                },
            }
        return summary

    def log_summary(self) -> None:
        """In summary ra log."""
        summary = self.get_summary()
        logger.info("📊 Metrics summary: {}", json.dumps(summary, ensure_ascii=False))


# ── Singleton instance ─────────────────────────────────────
_metrics_instance: Metrics | None = None


def get_metrics() -> Metrics:
    """Trả về Metrics singleton."""
    global _metrics_instance
    if _metrics_instance is None:
        _metrics_instance = Metrics()
    return _metrics_instance


# ── Decorator tiện ích ─────────────────────────────────────
def track_latency(metric_key: str):
    """
    Decorator để tự động đo latency của một function.

    Ví dụ:
        @track_latency("filter.rule")
        def rule_filter(text):
            ...
    """
    import functools

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            start = time.time()
            result = func(*args, **kwargs)
            elapsed_ms = (time.time() - start) * 1000
            get_metrics().record_latency(metric_key, elapsed_ms)
            return result
        return wrapper
    return decorator
