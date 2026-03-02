"""
tests/test_preprocessor.py — Unit tests cho Preprocessing

Chạy: python -m pytest tests/test_preprocessor.py -v
"""

import pytest
from src.preprocessing.cleaner import TextCleaner
from src.preprocessing.deduplicator import Deduplicator
from src.preprocessing.normalizer import TextNormalizer


class TestTextCleaner:
    """Tests cho TextCleaner."""

    def setup_method(self):
        self.cleaner = TextCleaner()

    def test_remove_html_tags(self):
        result = self.cleaner.clean("<p>Nội dung <b>quan trọng</b></p>")
        assert "<p>" not in result
        assert "<b>" not in result
        assert "Nội dung" in result

    def test_replace_url_with_token(self):
        result = self.cleaner.clean("Xem tại https://example.com/page để biết thêm")
        assert "[URL]" in result
        assert "https://example.com" not in result

    def test_replace_phone_with_token(self):
        result = self.cleaner.clean("Liên hệ 0987654321 để được hỗ trợ")
        assert "[PHONE]" in result
        assert "0987654321" not in result

    def test_normalize_excessive_punctuation(self):
        result = self.cleaner.clean("Ưu đãi không!!!!! bỏ lỡ?????")
        assert "!!!!!" not in result
        assert "?????" not in result

    def test_normalize_whitespace(self):
        result = self.cleaner.clean("Nhiều   khoảng   trắng")
        assert "   " not in result

    def test_empty_input(self):
        assert self.cleaner.clean("") == ""
        assert self.cleaner.clean(None) == ""


class TestDeduplicator:
    """Tests cho Deduplicator."""

    def setup_method(self):
        self.dedup = Deduplicator()

    def test_same_id_is_duplicate(self):
        self.dedup.is_duplicate("id_001", "Nội dung bất kỳ")
        assert self.dedup.is_duplicate("id_001", "Nội dung khác") is True

    def test_same_content_is_duplicate(self):
        text = "Cùng nội dung này"
        self.dedup.is_duplicate("id_001", text)
        assert self.dedup.is_duplicate("id_002", text) is True

    def test_different_content_not_duplicate(self):
        self.dedup.is_duplicate("id_001", "Nội dung 1")
        assert self.dedup.is_duplicate("id_002", "Nội dung 2") is False

    def test_reset_clears_cache(self):
        self.dedup.is_duplicate("id_001", "Nội dung")
        self.dedup.reset()
        assert self.dedup.is_duplicate("id_001", "Nội dung") is False


class TestTextNormalizer:
    """Tests cho TextNormalizer."""

    def setup_method(self):
        self.normalizer = TextNormalizer(segment_words=False)  # Skip underthesea

    def test_lowercase(self):
        result = self.normalizer.normalize("NỘI DUNG HOA")
        assert result.text == "nội dung hoa"

    def test_empty_input(self):
        result = self.normalizer.normalize("")
        assert result.text == ""
        assert result.language == "unknown"

    def test_result_has_required_fields(self):
        result = self.normalizer.normalize("Test")
        assert hasattr(result, "text")
        assert hasattr(result, "segmented")
        assert hasattr(result, "language")
