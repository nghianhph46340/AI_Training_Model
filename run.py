"""
run.py — Entry point khởi động toàn hệ thống

Cách dùng:
  python run.py                  # Mặc định: chạy API server
  python run.py --mode api       # Chỉ chạy API server
  python run.py --mode batch     # Chỉ chạy batch processor (scheduler)
  python run.py --mode all       # Chạy cả API + batch cùng lúc
"""

import argparse
import threading
import uvicorn
from src.utils.logger import get_logger
from src.utils.config import get_settings

logger = get_logger(__name__)
settings = get_settings()


def run_api():
    """Khởi động FastAPI server."""
    logger.info("🚀 Starting API server on {}:{}", settings.server_host, settings.server_port)
    uvicorn.run(
        "src.api.main:app",
        host=settings.server_host,
        port=settings.server_port,
        reload=settings.server_reload,
        log_level=settings.log_level.lower(),
    )


def run_batch():
    """Khởi động batch processor (kéo data định kỳ)."""
    import schedule
    import time
    from src.ingestion.scheduler import run_pipeline

    logger.info(
        "⏰ Starting batch processor, interval: {} minutes",
        settings.fetch_interval_minutes,
    )
    schedule.every(settings.fetch_interval_minutes).minutes.do(run_pipeline)

    # Chạy ngay lần đầu khi khởi động
    run_pipeline()

    while True:
        schedule.run_pending()
        time.sleep(30)


def main():
    parser = argparse.ArgumentParser(description="Spam Filter POC")
    parser.add_argument(
        "--mode",
        choices=["api", "batch", "all"],
        default="api",
        help="Chế độ chạy: api | batch | all (default: api)",
    )
    args = parser.parse_args()

    logger.info("✅ Spam Filter POC — mode: {}", args.mode)

    if args.mode == "api":
        run_api()

    elif args.mode == "batch":
        run_batch()

    elif args.mode == "all":
        # Chạy batch trong thread riêng, API ở main thread
        batch_thread = threading.Thread(target=run_batch, daemon=True)
        batch_thread.start()
        run_api()


if __name__ == "__main__":
    main()
