"""
src/filters/rule_filter.py — Lọc spam bằng rule đơn giản

Mỗi rule trả về score 0 hoặc 1.
Tổng score được so sánh với threshold để quyết định kết quả.

Ưu điểm:
  - Cực nhanh (không cần gọi API)
  - Không tốn tiền
  - Dễ debug và giải thích

Dùng để:
  - Loại bỏ spam rõ ràng → không cần tốn tiền gọi LLM
  - Quyết định submission nào cần đưa qua LLM
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

from src.utils.config import get_settings
from src.utils.logger import get_logger
from src.utils.metrics import get_metrics, track_latency

logger = get_logger(__name__)
settings = get_settings()


@dataclass
class RuleFilterResult:
    """Kết quả từ rule-based filter."""
    score: int                       # Tổng số rules bị match
    is_spam: bool                    # True nếu score >= threshold
    matched_rules: list[str] = field(default_factory=list)  # Rules nào đã match
    threshold: int = 3               # Threshold đang dùng


def _load_keywords(path: Path) -> list[str]:
    """Đọc danh sách keywords từ file, bỏ qua comment và dòng trống."""
    if not path.exists():
        logger.warning("Không tìm thấy keywords file: {}", path)
        return []
    keywords = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                keywords.append(line.lower())
    logger.info("Đã load {} spam keywords từ {}", len(keywords), path.name)
    return keywords


class RuleFilter:
    """
    Lọc spam bằng tập hợp rules đơn giản.

    Cách dùng:
        rf = RuleFilter()
        result = rf.filter("Click vào đây kiếm tiền nhanh!!!")
        if result.is_spam:
            print("SPAM!")
    """

    # Regex patterns dùng chung
    _URL_SHORTENER = re.compile(r"bit\.ly|tinyurl\.com|t\.co|goo\.gl|ow\.ly")
    _CAPS_WORDS = re.compile(r"\b[A-ZÀÁÂÃÈÉÊÌÍÒÓÔÕÙÚĂĐĨŨƠƯẠẶ]{3,}\b")
    _REPEATED_PUNCT = re.compile(r"[!?]{3,}")
    _EMOJI = re.compile(
        "[\U0001F600-\U0001F64F"
        "\U0001F300-\U0001F5FF"
        "\U0001F680-\U0001F6FF"
        "\U0001F1E0-\U0001F1FF"
        "\U00002702-\U000027B0"
        "\U000024C2-\U0001F251]+",
        flags=re.UNICODE,
    )

    def __init__(self):
        self.threshold = settings.rule_spam_threshold
        self.keywords = _load_keywords(settings.keywords_blacklist_path)
        self.metrics = get_metrics()

    @track_latency("filter.rule")
    def filter(self, text: str) -> RuleFilterResult:
        """
        Chạy tất cả rules trên text.

        Args:
            text: Văn bản đã qua preprocessing (lowercase, cleaned)

        Returns:
            RuleFilterResult với score và danh sách rules đã match
        """
        score = 0
        matched = []
        text_lower = text.lower()

        # Rule 1: Keyword match
        kw_hits = [kw for kw in self.keywords if kw in text_lower]
        if kw_hits:
            score += len(set(kw_hits))  # +1 mỗi keyword unique bị match
            matched.append(f"keywords:{kw_hits[:3]}")  # Log tối đa 3 kw đầu

        # Rule 2: URL shortener
        if self._URL_SHORTENER.search(text_lower):
            score += 1
            matched.append("url_shortener")

        # Rule 3: Quá nhiều chữ in hoa (spam thường dùng CAPS)
        caps_words = self._CAPS_WORDS.findall(text)
        total_words = len(text.split())
        if total_words > 0 and len(caps_words) / total_words > 0.4:
            score += 1
            matched.append("excessive_caps")

        # Rule 4: Dấu câu lặp nhiều lần (!!!, ???)
        if self._REPEATED_PUNCT.search(text):
            score += 1
            matched.append("repeated_punctuation")

        # Rule 5: Quá nhiều emoji (> 5 emoji)
        emojis = self._EMOJI.findall(text)
        if len(emojis) > 5:
            score += 1
            matched.append(f"too_many_emoji:{len(emojis)}")

        # Rule 6: Text quá ngắn (< 10 ký tự sau khi clean)
        if len(text.strip()) < 10:
            score += 1
            matched.append("too_short")

        is_spam = score >= self.threshold
        result = RuleFilterResult(
            score=score,
            is_spam=is_spam,
            matched_rules=matched,
            threshold=self.threshold,
        )

        # Track metrics
        label = "spam" if is_spam else ("uncertain" if score > 0 else "valid")
        self.metrics.increment(f"rule_filter.{label}")

        return result
