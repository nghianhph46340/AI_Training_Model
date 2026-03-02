"""
src/api/main.py — FastAPI application entry point

Khởi tạo app, đăng ký routers và middleware.
Truy cập API docs: http://localhost:8000/docs
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import filter as filter_router
from src.api.routes import health as health_router
from src.api.routes import tag as tag_router
from src.utils.config import get_settings
from src.utils.logger import get_logger, setup_logger

settings = get_settings()
setup_logger(level=settings.log_level, json_format=False)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Chạy khi server khởi động và tắt."""
    logger.info("🚀 Spam Filter POC API đang khởi động...")
    logger.info("📖 API Docs: http://{}:{}/docs", settings.server_host, settings.server_port)
    logger.info("🔑 Gemini API key: {}...", settings.gemini_api_key[:8] if settings.gemini_api_key else "CHƯA CẤU HÌNH")
    yield
    logger.info("👋 Server đang tắt...")


# Khởi tạo FastAPI app
app = FastAPI(
    title="🛡️ Spam Filter POC",
    description="""
## AI-powered Spam Filter & Auto-Tagger

Hệ thống tự động lọc spam và gán tag cho submissions sử dụng:
- **Rule-based filter**: Keyword blacklist, regex patterns, heuristics
- **LLM filter**: Gemini Flash để phân loại các case phức tạp
- **Auto-tagger**: Gemini Flash gán tag tự động từ tag schema

### Endpoints chính:
- `POST /api/v1/filter` — Chỉ phân loại spam/valid
- `POST /api/v1/tag` — Chỉ gán tag
- `POST /api/v1/process` — Filter + Tag trong 1 request (khuyến nghị)
    """,
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — cho phép call từ bất kỳ origin (điều chỉnh khi production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Đăng ký routers
app.include_router(health_router.router)
app.include_router(filter_router.router)
app.include_router(tag_router.router)
