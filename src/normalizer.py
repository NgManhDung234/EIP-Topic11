# TV1: Chuẩn hóa thông điệp Academic về Canonical Data Model
from typing import Any


def normalize_message(message: dict[str, Any]) -> dict[str, Any]:
    # Input: envelope {sample_id, source_format, payload}
    # Output: Canonical Data Model theo models_contract.md
    # Raises: ValueError nếu format không hỗ trợ hoặc trường bắt buộc sai/thiếu.

    # TODO (TV1):
    # 1. Kiểm tra message có sample_id, source_format, payload.
    # 2. Hỗ trợ 3 format:
    #    - academic_flat_v1
    #    - academic_nested_v2
    #    - academic_localized_v1
    # 3. Map về các key canonical:
    #    message_id, source_system, student_id, student_name,
    #    student_email, course_id, credits, registered_at.
    # 4. Gán source_system = "Academic".
    # 5. Nếu student_name/student_email không có, dùng chuỗi rỗng.
    # 6. Kiểm tra message_id, student_id, course_id, registered_at không rỗng.
    # 7. credits phải là int (không nhận bool) và > 0.
    # 8. Không thêm hoặc đổi key ngoài contract.
    raise NotImplementedError("TV1 chưa triển khai normalize_message()")
