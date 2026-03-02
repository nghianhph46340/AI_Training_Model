"""
src/utils/config.py — Đọc và quản lý cấu hình hệ thống

Ưu tiên đọc theo thứ tự:
  1. Biến môi trường (.env)       ← override mọi thứ
  2. config/settings.yaml         ← cấu hình mặc định

Cách dùng:
    from src.utils.config import get_settings
    settings = get_settings()
    print(settings.gemini_api_key)
"""

import os
from functools import lru_cache
from pathlib import Path

import yaml
from dotenv import load_dotenv

# Load .env file khi module được import lần đầu
load_dotenv()

# Đường dẫn gốc của project
PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = PROJECT_ROOT / "config" / "settings.yaml"


class Settings:
    """
    Cấu hình toàn hệ thống.
    Đọc từ .env (ưu tiên) và config/settings.yaml (mặc định).
    """

    def __init__(self):
        # Load YAML config
        yaml_cfg = {}
        if CONFIG_PATH.exists():
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                yaml_cfg = yaml.safe_load(f) or {}

        # ── LLM API Keys ───────────────────────────────────────
        self.gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
        self.openai_api_key: str = os.getenv("OPENAI_API_KEY", "")

        # ── External APIs ──────────────────────────────────────
        self.source_api_base_url: str = os.getenv("SOURCE_API_BASE_URL", "")
        self.source_api_key: str = os.getenv("SOURCE_API_KEY", "")
        self.source_api_version: str = os.getenv("SOURCE_API_VERSION", "v1")
        self.tag_api_base_url: str = os.getenv("TAG_API_BASE_URL", "")
        self.tag_api_key: str = os.getenv("TAG_API_KEY", "")

        # ── Spam Filter ────────────────────────────────────────
        sf = yaml_cfg.get("spam_filter", {})
        self.rule_spam_threshold: int = int(
            os.getenv("RULE_SPAM_THRESHOLD", sf.get("rule_spam_threshold", 3))
        )
        self.llm_spam_threshold: float = float(
            os.getenv("SPAM_THRESHOLD", sf.get("llm_spam_threshold", 0.85))
        )
        self.uncertain_zone_min: float = float(sf.get("uncertain_zone_min", 0.40))
        self.uncertain_zone_max: float = float(sf.get("uncertain_zone_max", 0.60))
        self.filter_llm_model: str = sf.get("llm_model", "gemini-1.5-flash")

        # ── Tagging ────────────────────────────────────────────
        tg = yaml_cfg.get("tagging", {})
        self.tagging_llm_model: str = tg.get("llm_model", "gemini-1.5-flash")
        self.max_tags: int = int(tg.get("max_tags", 3))
        self.min_tag_confidence: float = float(tg.get("min_confidence", 0.70))

        # ── Scheduler ──────────────────────────────────────────
        sc = yaml_cfg.get("scheduler", {})
        self.scheduler_enabled: bool = sc.get("enabled", True)
        self.fetch_interval_minutes: int = int(
            os.getenv("FETCH_INTERVAL_MINUTES", sc.get("interval_minutes", 5))
        )
        self.batch_size: int = int(
            os.getenv("BATCH_SIZE", sc.get("batch_size", 50))
        )

        # ── Server ─────────────────────────────────────────────
        srv = yaml_cfg.get("server", {})
        self.server_host: str = srv.get("host", "0.0.0.0")
        self.server_port: int = int(srv.get("port", 8000))
        self.server_reload: bool = srv.get("reload", True)

        # ── Logging ────────────────────────────────────────────
        lg = yaml_cfg.get("logging", {})
        self.log_level: str = os.getenv("LOG_LEVEL", lg.get("level", "INFO"))
        self.audit_log_path: Path = PROJECT_ROOT / lg.get(
            "audit_log_path", "data/logs/audit.jsonl"
        )
        self.error_log_path: Path = PROJECT_ROOT / lg.get(
            "error_log_path", "data/logs/errors.jsonl"
        )

        # ── Paths ──────────────────────────────────────────────
        self.project_root: Path = PROJECT_ROOT
        self.raw_data_path: Path = PROJECT_ROOT / "data" / "raw"
        self.processed_data_path: Path = PROJECT_ROOT / "data" / "processed"
        self.labeled_data_path: Path = PROJECT_ROOT / "data" / "labeled"
        self.keywords_blacklist_path: Path = PROJECT_ROOT / "config" / "keywords_blacklist.txt"
        self.tags_config_path: Path = PROJECT_ROOT / "config" / "tags.yaml"

    def validate(self) -> list[str]:
        """Kiểm tra cấu hình, trả về danh sách cảnh báo."""
        warnings = []
        if not self.gemini_api_key:
            warnings.append("⚠️  GEMINI_API_KEY chưa được cấu hình trong .env")
        if not self.source_api_base_url:
            warnings.append("⚠️  SOURCE_API_BASE_URL chưa được cấu hình (batch mode sẽ không hoạt động)")
        return warnings


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """
    Singleton: trả về instance Settings duy nhất.
    Dùng lru_cache để không đọc lại file mỗi lần gọi.
    """
    s = Settings()
    warnings = s.validate()
    for w in warnings:
        print(w)  # Print vì logger chưa setup khi module này load
    return s
