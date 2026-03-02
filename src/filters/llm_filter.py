"""
src/filters/llm_filter.py — Lọc spam bằng LLM (Gemini Flash)

Dùng cho những submission mà rule_filter không tự tin:
  - Score nằm trong uncertain zone
  - Không có rule nào match (đảm bảo không bỏ sót spam tinh vi)

Output: label (spam/valid/uncertain), confidence score, reason
"""

import json
import re
from dataclasses import dataclass

from google import genai

from src.utils.config import get_settings
from src.utils.logger import get_logger
from src.utils.metrics import get_metrics, track_latency

logger = get_logger(__name__)
settings = get_settings()


@dataclass
class LLMFilterResult:
    """Kết quả từ LLM filter."""
    label: str          # "spam" | "valid" | "uncertain"
    confidence: float   # 0.0 → 1.0
    reason: str         # Giải thích từ LLM bằng tiếng Việt
    spam_signals: list[str]   # Các dấu hiệu spam LLM phát hiện
    model: str          # Model đã dùng
    raw_response: str = ""    # Response gốc từ LLM (để debug)


_FILTER_PROMPT_TEMPLATE = """Bạn là hệ thống phân tích nội dung chuyên phát hiện spam và nội dung rác trong hệ thống tickets/submissions hỗ trợ khách hàng.

Hãy phân tích nội dung submission sau và phân loại:

---
{text}
---

Quy tắc phân loại:
- **spam**: Quảng cáo, mồi nhử click, trúng thưởng giả, kiếm tiền nhanh, nội dung vô nghĩa lặp lại
- **valid**: Câu hỏi thật, báo cáo lỗi thật, yêu cầu hỗ trợ thật từ người dùng thực
- **uncertain**: Không đủ thông tin để kết luận, có thể là cả hai

Trả lời ĐÚNG format JSON sau (không thêm gì khác ngoài JSON):
{{
  "label": "spam",
  "confidence": 0.95,
  "reason": "Giải thích ngắn gọn bằng tiếng Việt tại sao đây là spam/valid/uncertain",
  "spam_signals": ["dấu hiệu 1", "dấu hiệu 2"]
}}"""


def _parse_llm_json(raw: str) -> dict:
    """
    Parse JSON từ response LLM.
    LLM đôi khi trả về JSON trong code block, hàm này xử lý cả hai trường hợp.
    """
    # Thử tìm JSON trong code block markdown
    code_block = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    if code_block:
        return json.loads(code_block.group(1))

    # Thử tìm JSON raw
    json_match = re.search(r"\{.*\}", raw, re.DOTALL)
    if json_match:
        return json.loads(json_match.group(0))

    raise ValueError(f"Không tìm thấy JSON trong response: {raw[:200]}")


class LLMFilter:
    """
    Lọc spam bằng Gemini Flash.

    Cách dùng:
        llm_filter = LLMFilter()
        result = await llm_filter.filter("Nội dung cần phân tích...")
    """

    def __init__(self):
        if not settings.gemini_api_key:
            logger.warning("GEMINI_API_KEY chưa được cấu hình!")

        self._client = genai.Client(api_key=settings.gemini_api_key or "placeholder")
        self.model_name = settings.filter_llm_model
        self.spam_threshold = settings.llm_spam_threshold
        self.uncertain_min = settings.uncertain_zone_min
        self.uncertain_max = settings.uncertain_zone_max
        self.metrics = get_metrics()

    @track_latency("filter.llm")
    def filter(self, text: str) -> LLMFilterResult:
        """
        Phân loại submission bằng LLM.

        Args:
            text: Văn bản đã qua preprocessing

        Returns:
            LLMFilterResult với label, confidence, reason
        """
        prompt = _FILTER_PROMPT_TEMPLATE.format(text=text[:2000])  # Giới hạn 2000 ký tự

        try:
            response = self._client.models.generate_content(
                model=self.model_name,
                contents=prompt,
            )
            raw_text = response.text
            parsed = _parse_llm_json(raw_text)

            label = parsed.get("label", "uncertain")
            confidence = float(parsed.get("confidence", 0.5))
            reason = parsed.get("reason", "")
            spam_signals = parsed.get("spam_signals", [])

            # Override label dựa trên confidence nếu LLM không nhất quán
            if label == "spam" and confidence < self.uncertain_min:
                label = "uncertain"
            elif label == "valid" and confidence < self.uncertain_min:
                label = "uncertain"

            result = LLMFilterResult(
                label=label,
                confidence=confidence,
                reason=reason,
                spam_signals=spam_signals,
                model=self.model_name,
                raw_response=raw_text,
            )

            self.metrics.increment(f"llm_filter.{label}")
            logger.debug("LLM filter: label={}, confidence={:.2f}", label, confidence)
            return result

        except json.JSONDecodeError as e:
            logger.error("Lỗi parse JSON từ LLM: {}", e)
            return self._fallback_result("Lỗi parse response từ LLM")

        except Exception as e:
            logger.error("Lỗi gọi LLM API: {}", e)
            self.metrics.increment("llm_filter.error")
            return self._fallback_result(str(e))

    def _fallback_result(self, error_msg: str) -> LLMFilterResult:
        """Kết quả fallback khi LLM lỗi — trả về uncertain để human review."""
        return LLMFilterResult(
            label="uncertain",
            confidence=0.5,
            reason=f"Lỗi hệ thống: {error_msg}. Cần human review.",
            spam_signals=[],
            model=self.model_name,
        )
