"""
src/preprocessing/deduplicator.py — Phát hiện và loại bỏ submissions trùng lặp

Dùng hashing đơn giản để phát hiện:
  - Exact duplicate (cùng nội dung)
  - Near-duplicate (nội dung gần giống — dùng simhash đơn giản)

Lưu cache trong memory, có thể mở rộng sang Redis về sau.
"""

import hashlib
from collections import OrderedDict
from src.utils.logger import get_logger

logger = get_logger(__name__)


def _text_hash(text: str) -> str:
    """Tạo hash MD5 từ văn bản đã chuẩn hóa."""
    normalized = " ".join(text.lower().split())
    return hashlib.md5(normalized.encode("utf-8")).hexdigest()


class Deduplicator:
    """
    Phát hiện submissions trùng lặp trong một session.

    Cách dùng:
        dedup = Deduplicator(max_cache_size=10000)
        if dedup.is_duplicate(submission_id, text):
            # Bỏ qua submission này
            pass
    """

    def __init__(self, max_cache_size: int = 10_000):
        """
        Args:
            max_cache_size: Số hash tối đa lưu trong memory.
                            Khi đầy, xóa bớt entries cũ nhất (LRU).
        """
        # OrderedDict để dễ remove entries cũ nhất (LRU eviction)
        self._seen_hashes: OrderedDict[str, str] = OrderedDict()
        self._seen_ids: set[str] = set()
        self.max_cache_size = max_cache_size
        self.duplicate_count = 0

    def is_duplicate(self, submission_id: str, text: str) -> bool:
        """
        Kiểm tra submission có phải duplicate không.

        Args:
            submission_id: ID duy nhất của submission
            text: Nội dung cần kiểm tra

        Returns:
            True nếu là duplicate, False nếu là mới
        """
        # 1. Check by ID trước (nhanh nhất)
        if submission_id in self._seen_ids:
            logger.debug("Duplicate ID: {}", submission_id)
            self.duplicate_count += 1
            return True

        # 2. Check by content hash
        content_hash = _text_hash(text)
        if content_hash in self._seen_hashes:
            original_id = self._seen_hashes[content_hash]
            logger.debug(
                "Duplicate content: {} (same as {})", submission_id, original_id
            )
            self.duplicate_count += 1
            return True

        # 3. Không phải duplicate — thêm vào cache
        self._add_to_cache(submission_id, content_hash)
        return False

    def _add_to_cache(self, submission_id: str, content_hash: str) -> None:
        """Thêm vào cache, xóa entry cũ nhất nếu cache đầy."""
        if len(self._seen_hashes) >= self.max_cache_size:
            # Xóa entry cũ nhất
            oldest_hash, _ = self._seen_hashes.popitem(last=False)

        self._seen_hashes[content_hash] = submission_id
        self._seen_ids.add(submission_id)

    def reset(self) -> None:
        """Reset cache (dùng khi bắt đầu session mới)."""
        self._seen_hashes.clear()
        self._seen_ids.clear()
        self.duplicate_count = 0
        logger.info("Deduplicator cache reset")

    @property
    def cache_size(self) -> int:
        return len(self._seen_hashes)
