
from datetime import datetime
from typing import Any

SOURCE_SYSTEM = "Academic"

CANONICAL_KEYS = (
    "message_id",
    "source_system",
    "student_id",
    "student_name",
    "student_email",
    "course_id",
    "credits",
    "registered_at",
)

REQUIRED_TEXT_FIELDS = ("message_id", "student_id", "course_id", "registered_at")
OPTIONAL_TEXT_FIELDS = ("student_name", "student_email")

FIELD_MAPPINGS: dict[str, dict[str, str]] = {
    "academic_flat_v1": {
        "message_id": "message_id",
        "student_id": "student_id",
        "student_name": "student_name",
        "student_email": "student_email",
        "course_id": "course_id",
        "credits": "credits",
        "registered_at": "registered_at",
    },
    "academic_nested_v2": {
        "message_id": "message_id",
        "student_id": "student.id",
        "student_name": "student.name",
        "student_email": "student.email",
        "course_id": "enrollment.course.code",
        "credits": "enrollment.course.credit_count",
        "registered_at": "enrollment.registered_at",
    },
    "academic_localized_v1": {
        "message_id": "message_id",
        "student_id": "ma_sv",
        "student_name": "ho_ten",
        "student_email": "email_sv",
        "course_id": "ma_hp",
        "credits": "so_tin_chi",
        "registered_at": "ngay_dang_ky",
    },
}

SUPPORTED_FORMATS = tuple(FIELD_MAPPINGS)

_MISSING = object()


def _get_path(payload: dict[str, Any], path: str) -> Any:
    """Lấy giá trị theo đường dẫn 'a.b.c'. Không có thì trả về _MISSING."""
    value: Any = payload
    for key in path.split("."):
        if not isinstance(value, dict) or key not in value:
            return _MISSING
        value = value[key]
    return value


def _check_envelope(message: Any) -> tuple[str, str, dict[str, Any]]:
    """Kiểm tra envelope {sample_id, source_format, payload}."""
    if not isinstance(message, dict):
        raise ValueError("Thông điệp phải là JSON object")

    for key in ("sample_id", "source_format", "payload"):
        if key not in message:
            raise ValueError(f"Envelope thiếu trường '{key}'")

    sample_id = message["sample_id"]
    source_format = message["source_format"]
    payload = message["payload"]

    if not isinstance(sample_id, str) or not sample_id.strip():
        raise ValueError("'sample_id' phải là chuỗi không rỗng")
    if not isinstance(payload, dict):
        raise ValueError(f"[{sample_id}] 'payload' phải là JSON object")
    return sample_id, source_format, payload


def _required_text(value: Any, field: str, path: str, sample_id: str) -> str:
    if value is _MISSING or value is None:
        raise ValueError(f"[{sample_id}] Thiếu trường bắt buộc '{path}' (-> {field})")
    if not isinstance(value, str):
        raise ValueError(f"[{sample_id}] '{path}' phải là chuỗi, nhận được {type(value).__name__}")
    if not value.strip():
        raise ValueError(f"[{sample_id}] Trường bắt buộc '{path}' (-> {field}) đang rỗng")
    return value.strip()


def _optional_text(value: Any, path: str, sample_id: str) -> str:
    if value is _MISSING or value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"[{sample_id}] '{path}' phải là chuỗi, nhận được {type(value).__name__}")
    return value.strip()


def _credits(value: Any, path: str, sample_id: str) -> int:
    if value is _MISSING or value is None:
        raise ValueError(f"[{sample_id}] Thiếu trường bắt buộc '{path}' (-> credits)")
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"[{sample_id}] '{path}' phải là số nguyên, nhận được {value!r}")
    if value <= 0:
        raise ValueError(f"[{sample_id}] '{path}' phải là số nguyên dương, nhận được {value}")
    return value


def _check_iso_8601(value: str, path: str, sample_id: str) -> None:
    try:
        datetime.fromisoformat(value)
    except ValueError:
        raise ValueError(f"[{sample_id}] '{path}' = {value!r} không đúng định dạng ISO 8601") from None


def normalize_message(message: dict[str, Any]) -> dict[str, Any]:
    sample_id, source_format, payload = _check_envelope(message)
    mapping = FIELD_MAPPINGS.get(source_format)
    if mapping is None:
        raise ValueError(
            f"[{sample_id}] source_format {source_format!r} không được hỗ trợ. "
            f"Chỉ hỗ trợ: {', '.join(SUPPORTED_FORMATS)}"
        )


    raw = {field: _get_path(payload, path) for field, path in mapping.items()}

    values: dict[str, Any] = {}
    for field in REQUIRED_TEXT_FIELDS:
        values[field] = _required_text(raw[field], field, mapping[field], sample_id)
    for field in OPTIONAL_TEXT_FIELDS:
        values[field] = _optional_text(raw[field], mapping[field], sample_id)
    values["credits"] = _credits(raw["credits"], mapping["credits"], sample_id)
    _check_iso_8601(values["registered_at"], mapping["registered_at"], sample_id)
    values["source_system"] = SOURCE_SYSTEM


    return {key: values[key] for key in CANONICAL_KEYS}
