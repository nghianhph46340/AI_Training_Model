"""
src/utils/logger.py — Logger chuẩn hóa toàn hệ thống

Dùng loguru để có log đẹp, có màu sắc khi development,
và có thể format JSON khi production.
"""

import sys
from loguru import logger


def setup_logger(level: str = "INFO", json_format: bool = False) -> None:
    """
    Cài đặt logger toàn cục cho ứng dụng.

    Args:
        level: Mức log (DEBUG, INFO, WARNING, ERROR)
        json_format: True để xuất JSON (dùng cho production log aggregation)
    """
    logger.remove()  # Xóa handler mặc định

    if json_format:
        # Format cho production: dễ parse bởi log aggregation tools
        fmt = (
            '{{"time":"{time:YYYY-MM-DD HH:mm:ss}", '
            '"level":"{level}", '
            '"module":"{name}", '
            '"message":"{message}"}}'
        )
    else:
        # Format đẹp cho development
        fmt = (
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{line}</cyan> — "
            "<level>{message}</level>"
        )

    logger.add(sys.stderr, format=fmt, level=level, colorize=not json_format)


def get_logger(name: str):
    """
    Trả về logger đã được bind với module name.

    Cách dùng:
        from src.utils.logger import get_logger
        logger = get_logger(__name__)
        logger.info("Hello from this module")
    """
    return logger.bind(name=name)
