"""
src/preprocessing/normalizer.py — Chuẩn hóa văn bản tiếng Việt

Thực hiện:
  - Lowercase
  - Tách từ tiếng Việt bằng underthesea (word segmentation)
  - Phát hiện ngôn ngữ

Lưu ý: word segmentation là bước quan trọng để PhoBERT
hiểu đúng từ tiếng Việt (sau này ở Tầng 2+).
Ở Tầng 1 (POC với LLM), bước này optional nhưng vẫn nên làm.
"""

from functools import lru_cache

from src.utils.logger import get_logger

logger = get_logger(__name__)


def _try_import_underthesea():
    try:
        from underthesea import word_tokenize
        return word_tokenize
    except ImportError:
        logger.warning("underthesea chưa được cài. Cài bằng: pip install underthesea")
        return None


def _try_import_langdetect():
    try:
        from langdetect import detect, LangDetectException
        return detect, LangDetectException
    except ImportError:
        logger.warning("langdetect chưa được cài. Cài bằng: pip install langdetect")
        return None, None


class TextNormalizer:
    """
    Chuẩn hóa văn bản sau khi đã qua TextCleaner.

    Cách dùng:
        normalizer = TextNormalizer()
        result = normalizer.normalize("App bị lỗi khi đăng nhập bằng Google")
        # result.segmented = "App bị lỗi khi đăng_nhập bằng Google"
        # result.language = "vi"
    """

    def __init__(self, segment_words: bool = True):
        """
        Args:
            segment_words: True để tách từ (cần cho PhoBERT về sau).
                           False để chỉ lowercase (nhanh hơn).
        """
        self.segment_words = segment_words
        self._word_tokenize = _try_import_underthesea() if segment_words else None
        self._detect, self._LangDetectException = _try_import_langdetect()

    def normalize(self, text: str) -> "NormalizeResult":
        """
        Chuẩn hóa văn bản.

        Returns:
            NormalizeResult với các trường: text, segmented, language
        """
        if not text:
            return NormalizeResult(text="", segmented="", language="unknown")

        lowered = text.lower()
        language = self._detect_language(text)
        segmented = self._segment(lowered) if (self.segment_words and language == "vi") else lowered

        return NormalizeResult(
            text=lowered,
            segmented=segmented,
            language=language,
        )

    def _detect_language(self, text: str) -> str:
        """Phát hiện ngôn ngữ văn bản."""
        if not self._detect:
            return "unknown"
        try:
            return self._detect(text[:500])  # Chỉ dùng 500 ký tự đầu để nhanh
        except Exception:
            return "unknown"

    def _segment(self, text: str) -> str:
        """Tách từ tiếng Việt bằng underthesea."""
        if not self._word_tokenize:
            return text
        try:
            return self._word_tokenize(text, format="text")
        except Exception as e:
            logger.warning("Lỗi word segmentation: {}. Dùng text gốc.", e)
            return text


class NormalizeResult:
    """Kết quả sau khi normalize."""

    def __init__(self, text: str, segmented: str, language: str):
        self.text = text               # Text đã lowercase
        self.segmented = segmented     # Text đã tách từ (dùng cho PhoBERT)
        self.language = language       # "vi", "en", "unknown"

    def __repr__(self) -> str:
        return (
            f"NormalizeResult(language={self.language!r}, "
            f"text={self.text[:50]!r}...)"
        )
