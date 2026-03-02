"""
src/tagging/tag_schema.py — Định nghĩa và load danh sách tag hợp lệ

Load từ config/tags.yaml và cung cấp helper functions
để LLM và các module khác truy vấn tag schema.
"""

from dataclasses import dataclass
from pathlib import Path
from functools import lru_cache

import yaml

from src.utils.config import get_settings
from src.utils.logger import get_logger

logger = get_logger(__name__)
settings = get_settings()


@dataclass
class Tag:
    """Định nghĩa một tag."""
    id: str
    label: str           # Tên hiển thị
    description: str     # Mô tả khi nào dùng tag này
    examples: list[str]  # Ví dụ


@lru_cache(maxsize=1)
def load_tags() -> list[Tag]:
    """Load danh sách tags từ config/tags.yaml (cached)."""
    path = settings.tags_config_path
    if not path.exists():
        logger.warning("Không tìm thấy tags config: {}", path)
        return []

    with open(path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}

    tags = []
    for item in data.get("tags", []):
        tags.append(Tag(
            id=item["id"],
            label=item.get("label", item["id"]),
            description=item.get("description", ""),
            examples=item.get("examples", []),
        ))

    logger.info("Đã load {} tags từ config", len(tags))
    return tags


def get_valid_tag_ids() -> list[str]:
    """Trả về danh sách ID tags hợp lệ."""
    return [t.id for t in load_tags()]


def build_tags_description_for_prompt() -> str:
    """
    Tạo mô tả ngắn gọn về các tags để đưa vào prompt LLM.

    Ví dụ output:
        - bug: Lỗi, sự cố kỹ thuật (vd: "app bị lỗi", "không đăng nhập được")
        - feature_request: Yêu cầu tính năng mới (vd: "muốn thêm chức năng")
        ...
    """
    lines = []
    for tag in load_tags():
        example_str = ", ".join(f'"{e}"' for e in tag.examples[:2])
        lines.append(f"- {tag.id}: {tag.description} (vd: {example_str})")
    return "\n".join(lines)
