# TV2: Content Enricher và Content Filter
from typing import Any



def enrich_message(
    canonical_message: dict[str, Any],
    course_prices: dict[str, Any]
) -> dict[str, Any]:

    # 1. Lay ma hoc phan va so tin chi
    course_id = canonical_message.get("course_id")
    credits = canonical_message.get("credits")

    # 2. Kiem tra ma hoc phan
    if not isinstance(course_id, str) or not course_id.strip():
        raise ValueError("Ma hoc phan khong hop le")

    # 3. Kiem tra so tin chi
    if type(credits) is not int or credits <= 0:
        raise ValueError("So tin chi phai la so nguyen duong")

    # 4. Kiem tra hoc phan co trong bang gia
    if course_id not in course_prices:
        raise ValueError(f"Khong tim thay don gia: {course_id}")

    # 5. Tra cuu thong tin hoc phan
    course_info = course_prices[course_id]

    if not isinstance(course_info, dict):
        raise ValueError(f"Du lieu hoc phan khong hop le: {course_id}")

    course_name = course_info.get("course_name")
    unit_price = course_info.get("unit_price")
    currency = course_info.get("currency")

    # 6. Kiem tra tinh hop le cua du lieu bo sung
    if not isinstance(course_name, str) or not course_name.strip():
        raise ValueError("Ten hoc phan khong hop le")

    if type(unit_price) is not int or unit_price < 0:
        raise ValueError("Don gia phai la so nguyen khong am")

    if currency != "VND":
        raise ValueError("Demo chi ho tro tien te VND")

    # 7. Tinh hoc phi
    tuition_amount = credits * unit_price

    # 8. Sao chep du lieu goc
    enriched_message = canonical_message.copy()

    # 9. Bo sung thong tin
    enriched_message.update({
        "course_name": course_name,
        "unit_price": unit_price,
        "currency": currency,
        "tuition_amount": tuition_amount
    })

    # 10. Tra ve thong diep da duoc bo sung
    return enriched_message



def filter_for_finance(enriched_message: dict[str, Any]) -> dict[str, Any]:

    # 1. Danh sach cac truong can gui sang Finance
    required_fields = [
        "student_id",
        "course_id",
        "course_name",
        "credits",
        "unit_price",
        "currency",
        "tuition_amount",
        "registered_at"
    ]

    # 2. Kiem tra cac truong bat buoc
    for field in ["message_id"] + required_fields:
        if field not in enriched_message:
            raise ValueError(f"Thieu truong bat buoc: {field}")

        value = enriched_message[field]

        if value is None or (
            isinstance(value, str) and not value.strip()
        ):
            raise ValueError(f"Truong du lieu rong: {field}")

    # 3. Tao payload chi chua cac truong Finance can
    payload = {
        field: enriched_message[field]
        for field in required_fields
    }

    # 4. Dong goi thong diep gui sang Finance
    finance_message = {
        "event_type": "tuition.charge_requested",
        "message_id": enriched_message["message_id"],
        "payload": payload
    }

    # 5. Tra ve thong diep Finance
    return finance_message
