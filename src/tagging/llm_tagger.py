"""
src/tagging/llm_tagger.py — Tự động gán tag bằng Gemini Flash

Nhận văn bản submission hợp lệ và trả về:
  - Danh sách tags phù hợp (từ tag schema)
  - is_urgent: có cần xử lý gấp không
  - summary: tóm tắt 1 câu nội dung submission
"""

import json
import re
from dataclasses import dataclass, field

from google import genai

from src.tagging.tag_schema import build_tags_description_for_prompt, get_valid_tag_ids
from src.utils.config import get_settings
from src.utils.logger import get_logger
from src.utils.metrics import get_metrics, track_latency

logger = get_logger(__name__)
settings = get_settings()


@dataclass
class TagResult:
    """Kết quả gán tag từ LLM."""
    tags: list[str] = field(default_factory=list)
    confidence: float = 0.0
    is_urgent: bool = False
    summary: str = ""
    model: str = ""
    raw_response: str = ""


_TAG_PROMPT_TEMPLATE = """Bạn là hệ thống phân loại tickets hỗ trợ khách hàng.

Danh sách tags hợp lệ:
{tags_description}

Submission cần phân loại:
---
{text}
---

Hãy phân tích và gán tags phù hợp.

Quy tắc:
- Chỉ dùng tags trong danh sách trên
- Tối đa {max_tags} tags
- is_urgent = true nếu vấn đề ảnh hưởng nghiêm trọng và cần xử lý ngay
- summary: Tóm tắt nội dung chính bằng 1 câu tiếng Việt

Trả lời ĐÚNG format JSON (không thêm gì khác):
{{
  "tags": ["tag1", "tag2"],
  "confidence": 0.90,
  "is_urgent": false,
  "summary": "Người dùng báo lỗi khi đăng nhập bằng Google"
}}"""


def _parse_tagger_json(raw: str) -> dict:
    """Parse JSON từ LLM response."""
    code_block = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    if code_block:
        return json.loads(code_block.group(1))
    json_match = re.search(r"\{.*\}", raw, re.DOTALL)
    if json_match:
        return json.loads(json_match.group(0))
    raise ValueError(f"Không tìm thấy JSON: {raw[:200]}")


class LLMTagger:
    """
    Tự động gán tag cho submissions hợp lệ dùng Gemini Flash.

    Cách dùng:
        tagger = LLMTagger()
        result = tagger.tag("App bị lỗi khi thanh toán, bị trừ tiền 2 lần")
        # result.tags = ["bug", "billing", "urgent"]
    """

    def __init__(self):
        self._client = genai.Client(api_key=settings.gemini_api_key or "placeholder")
        self.model_name = settings.tagging_llm_model
        self.max_tags = settings.max_tags
        self.min_confidence = settings.min_tag_confidence
        self.valid_tag_ids = get_valid_tag_ids()
        self.metrics = get_metrics()

    @track_latency("tagger.llm")
    def tag(self, text: str) -> TagResult:
        """
        Gán tag cho submission.

        Args:
            text: Văn bản đã qua preprocessing

        Returns:
            TagResult với danh sách tags, is_urgent, summary
        """
        tags_description = build_tags_description_for_prompt()
        prompt = _TAG_PROMPT_TEMPLATE.format(
            tags_description=tags_description,
            text=text[:2000],
            max_tags=self.max_tags,
        )

        try:
            response = self._client.models.generate_content(
                model=self.model_name,
                contents=prompt,
            )
            raw_text = response.text
            parsed = _parse_tagger_json(raw_text)

            # Lọc chỉ giữ tags hợp lệ
            raw_tags = parsed.get("tags", [])
            valid_tags = [t for t in raw_tags if t in self.valid_tag_ids][: self.max_tags]

            if not valid_tags:
                valid_tags = ["general"]

            result = TagResult(
                tags=valid_tags,
                confidence=float(parsed.get("confidence", 0.7)),
                is_urgent=bool(parsed.get("is_urgent", False)),
                summary=parsed.get("summary", ""),
                model=self.model_name,
                raw_response=raw_text,
            )

            self.metrics.increment("tagger.success")
            if result.is_urgent:
                self.metrics.increment("tagger.urgent")

            logger.info(
                "Tagger: tags={} urgent={} confidence={:.2f}",
                result.tags, result.is_urgent, result.confidence,
            )
            return result

        except json.JSONDecodeError as e:
            logger.error("Lỗi parse JSON tagger: {}", e)
            return self._fallback_result()
        except Exception as e:
            logger.error("Lỗi gọi LLM tagger: {}", e)
            self.metrics.increment("tagger.error")
            return self._fallback_result()

    def _fallback_result(self) -> TagResult:
        return TagResult(
            tags=["general"],
            confidence=0.0,
            is_urgent=False,
            summary="Lỗi hệ thống — cần review thủ công",
            model=self.model_name,
        )
