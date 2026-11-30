# TV2: Content Enricher và Content Filter
from typing import Any


def enrich_message(
    canonical_message: dict[str, Any],
    course_prices: dict[str, Any]
) -> dict[str, Any]:
    # Input: Canonical Data Model + object từ data/course_prices.json
    # Output: bản sao canonical được bổ sung course_name, unit_price,
    # currency, tuition_amount.
    # Raises: ValueError nếu không tìm thấy course_id hoặc giá không hợp lệ.

    # TODO (TV2):
    # 1. Kiểm tra course_id có trong course_prices.
    # 2. Lấy course_name, unit_price, currency.
    # 3. unit_price phải là số nguyên >= 0 (không nhận bool).
    # 4. Tính tuition_amount = credits * unit_price.
    # 5. Trả về dict mới, không sửa canonical_message gốc.
    # 6. Không tự đặt đơn giá mặc định khi tra cứu thất bại.
    raise NotImplementedError("TV2 chưa triển khai enrich_message()")


def filter_for_finance(enriched_message: dict[str, Any]) -> dict[str, Any]:
    # Input: Canonical Data Model đã được Enricher bổ sung.
    # Output: Finance envelope đúng models_contract.md.

    # TODO (TV2):
    # 1. Kiểm tra các trường bắt buộc của Finance output.
    # 2. Tạo event_type = "tuition.charge_requested".
    # 3. Giữ message_id ở cấp envelope.
    # 4. payload chỉ gồm student_id, course_id, course_name, credits,
    #    unit_price, currency, tuition_amount, registered_at.
    # 5. Loại student_name, student_email, source_system.
    # 6. Không sửa enriched_message gốc.
    raise NotImplementedError("TV2 chưa triển khai filter_for_finance()")
