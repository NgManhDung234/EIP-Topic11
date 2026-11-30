# TV3: Điều phối pipeline Academic -> Adapter -> Finance
import json
import sys
from pathlib import Path
from typing import Any

from src.normalizer import normalize_message
from src.enricher_filter import enrich_message, filter_for_finance

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_PATH = PROJECT_ROOT / "data" / "input_samples.json"
DEFAULT_PRICES_PATH = PROJECT_ROOT / "data" / "course_prices.json"


def load_json_file(file_path: str | Path) -> dict[str, Any] | list[Any]:
    # TODO (TV3):
    # 1. Mở file UTF-8 và dùng json.load().
    # 2. Báo lỗi rõ ràng nếu file không tồn tại hoặc JSON sai cú pháp.
    raise NotImplementedError("TV3 chưa triển khai load_json_file()")


def process_message(
    message: dict[str, Any],
    course_prices: dict[str, Any]
) -> dict[str, Any]:
    # TODO (TV3):
    # 1. canonical = normalize_message(message)
    # 2. enriched = enrich_message(canonical, course_prices)
    # 3. finance_message = filter_for_finance(enriched)
    # 4. Trả về finance_message.
    raise NotImplementedError("TV3 chưa triển khai process_message()")


def run_pipeline(
    input_path: str | Path = DEFAULT_INPUT_PATH,
    prices_path: str | Path = DEFAULT_PRICES_PATH
) -> list[dict[str, Any]]:
    # TODO (TV3):
    # 1. Đọc input JSON và course prices bằng load_json_file().
    # 2. Kiểm tra input là list, prices là dict.
    # 3. Duyệt từng message và gọi process_message().
    # 4. Bắt lỗi theo từng message; in sample_id + nguyên nhân ra stderr.
    # 5. Lưu các kết quả thành công vào list.
    # 6. In list kết quả JSON (ensure_ascii=False, indent=2).
    # 7. Trả về list kết quả thành công.
    raise NotImplementedError("TV3 chưa triển khai run_pipeline()")


if __name__ == "__main__":
    run_pipeline()
