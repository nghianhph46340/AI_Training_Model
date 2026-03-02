"""
tests/test_rule_filter.py — Unit tests cho RuleFilter

Chạy: python -m pytest tests/test_rule_filter.py -v
"""

import pytest
from src.filters.rule_filter import RuleFilter


@pytest.fixture
def rule_filter():
    return RuleFilter()


class TestRuleFilter:
    """Tests cho rule-based spam filter."""

    def test_obvious_spam_keyword(self, rule_filter):
        """Spam rõ ràng chứa keyword trong blacklist."""
        result = rule_filter.filter("click vào đây để nhận iphone miễn phí")
        assert result.score > 0
        assert any("keyword" in r for r in result.matched_rules)

    def test_valid_submission(self, rule_filter):
        """Submission hợp lệ không match rule nào."""
        result = rule_filter.filter("Ứng dụng của tôi bị lỗi khi đăng nhập")
        # Score thấp → không phải spam
        assert result.score < rule_filter.threshold

    def test_repeated_punctuation(self, rule_filter):
        """Dấu câu lặp nhiều lần → dấu hiệu spam."""
        result = rule_filter.filter("Nhận ngay!!!! Đăng ký ngay????")
        assert "repeated_punctuation" in result.matched_rules

    def test_too_short_text(self, rule_filter):
        """Text quá ngắn → đánh dấu là suspicious."""
        result = rule_filter.filter("ok")
        assert "too_short" in result.matched_rules

    def test_url_shortener(self, rule_filter):
        """URL shortener là dấu hiệu spam phổ biến."""
        result = rule_filter.filter("Xem ngay tại bit.ly/abc123 đừng bỏ lỡ")
        assert "url_shortener" in result.matched_rules

    def test_empty_text(self, rule_filter):
        """Text rỗng không gây crash."""
        result = rule_filter.filter("")
        assert isinstance(result.score, int)

    def test_result_has_required_fields(self, rule_filter):
        """Kết quả đủ các trường cần thiết."""
        result = rule_filter.filter("Test submission")
        assert hasattr(result, "score")
        assert hasattr(result, "is_spam")
        assert hasattr(result, "matched_rules")
        assert isinstance(result.matched_rules, list)
