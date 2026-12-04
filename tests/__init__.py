"""Bộ kiểm thử Chủ đề 11. Chạy: python -m unittest discover -v

Log của lần chạy test được ghi vào thư mục tạm, không lẫn với logs/ của demo.
"""
import os
import tempfile

os.environ.setdefault("EIP_LOG_DIR", tempfile.mkdtemp(prefix="eip_test_logs_"))
os.environ.setdefault("EIP_LOG_CONSOLE", "0")
