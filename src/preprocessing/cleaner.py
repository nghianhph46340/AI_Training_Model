"""
src/preprocessing/cleaner.py — Làm sạch văn bản thô

Xử lý:
  - Bỏ HTML tags
  - Chuẩn hóa URL, email, số điện thoại → token placeholder
  - Chuẩn hóa khoảng trắng và xuống dòng
  - Bỏ ký tự đặc biệt lặp quá nhiều
"""

import re
import unicodedata

from src.utils.logger import get_logger

logger = get_logger(__name__)

# ── Regex patterns ──────────────────────────────────────────
_HTML_TAG = re.compile(r"<[^>]+>")
_HTML_ENTITY = re.compile(r"&[a-zA-Z]+;|&#\d+;|&amp;|&lt;|&gt;|&nbsp;|&quot;")
_URL = re.compile(
    r"https?://\S+|www\.\S+|bit\.ly/\S+|tinyurl\.com/\S+|t\.co/\S+|goo\.gl/\S+"
)
_EMAIL = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
_PHONE_VN = re.compile(
    r"(?<!\d)(?:0|\+84|84)(?:3[2-9]|5[6-9]|7[0|6-9]|8[0-9]|9[0-9])\d{7}(?!\d)"
)
_REPEATED_PUNCT = re.compile(r"([!?.]){3,}")  # !!! → !, ??? → ?
_REPEATED_SPACE = re.compile(r"\s{2,}")  # nhiều khoảng trắng → 1


class TextCleaner:
    """
    Làm sạch văn bản trước khi đưa vào pipeline AI.

    Cách dùng:
        cleaner = TextCleaner()
        clean_text = cleaner.clean("Nội dung cần làm sạch...")
    """

    def clean(self, text: str) -> str:
        """
        Pipeline làm sạch đầy đủ.

        Args:
            text: Văn bản thô

        Returns:
            Văn bản đã được làm sạch
        """
        if not text or not isinstance(text, str):
            return ""

        text = self._remove_html(text)
        text = self._normalize_unicode(text)
        text = self._replace_urls(text)
        text = self._replace_emails(text)
        text = self._replace_phones(text)
        text = self._normalize_punctuation(text)
        text = self._normalize_whitespace(text)

        return text.strip()

    # ── Private methods ─────────────────────────────────────

    def _remove_html(self, text: str) -> str:
        """Bỏ HTML tags và HTML entities."""
        text = _HTML_TAG.sub(" ", text)
        text = _HTML_ENTITY.sub(" ", text)
        return text

    def _normalize_unicode(self, text: str) -> str:
        """Chuẩn hóa Unicode (NFC) để xử lý tiếng Việt đúng."""
        return unicodedata.normalize("NFC", text)

    def _replace_urls(self, text: str) -> str:
        """Thay URL bằng token [URL] — giữ context nhưng bỏ nội dung URL."""
        return _URL.sub("[URL]", text)

    def _replace_emails(self, text: str) -> str:
        """Thay email bằng token [EMAIL]."""
        return _EMAIL.sub("[EMAIL]", text)

    def _replace_phones(self, text: str) -> str:
        """Thay số điện thoại VN bằng [PHONE]."""
        return _PHONE_VN.sub("[PHONE]", text)

    def _normalize_punctuation(self, text: str) -> str:
        """Rút gọn dấu câu lặp: !!! → !, ??? → ?"""
        return _REPEATED_PUNCT.sub(r"\1", text)

    def _normalize_whitespace(self, text: str) -> str:
        """Chuẩn hóa khoảng trắng và newline."""
        text = text.replace("\r\n", " ").replace("\n", " ").replace("\t", " ")
        return _REPEATED_SPACE.sub(" ", text)
