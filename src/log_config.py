# TV3: Cấu hình ghi log dùng chung cho Adapter và Finance mô phỏng
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
LOG_FORMAT = "%(asctime)s | %(levelname)-7s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


def get_log_dir() -> Path:
    """Thư mục log. Có thể đổi bằng biến môi trường EIP_LOG_DIR."""
    return Path(os.environ.get("EIP_LOG_DIR", PROJECT_ROOT / "logs"))


def get_logger(name: str, filename: str) -> logging.Logger:
    """Trả về logger ghi ra file (logs/<filename>) và ra stderr.

    - Đặt EIP_LOG_CONSOLE=0 để tắt in ra màn hình (dùng khi chạy test).
    - Gọi nhiều lần với cùng name vẫn chỉ gắn handler một lần.
    - Không ghi tên/email sinh viên vào log, chỉ ghi mã sinh viên.
    """
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    logger.propagate = False
    formatter = logging.Formatter(LOG_FORMAT, DATE_FORMAT)

    log_dir = get_log_dir()
    log_dir.mkdir(parents=True, exist_ok=True)
    file_handler = logging.FileHandler(log_dir / filename, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    if os.environ.get("EIP_LOG_CONSOLE", "1") != "0":
        console_handler = logging.StreamHandler(sys.stderr)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
    return logger


def use_utf8_console() -> None:
    """Ép stdout/stderr dùng UTF-8 để in được tiếng Việt trên Windows."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except (AttributeError, ValueError):
            pass
