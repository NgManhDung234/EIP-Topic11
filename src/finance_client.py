# TV3: Gửi thông điệp từ Integration Adapter sang Finance qua HTTP
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from src.finance_service import CHARGES_PATH
from src.log_config import get_logger

logger = get_logger("eip.adapter", "adapter.log")

# Bỏ qua proxy hệ thống: Finance mô phỏng chạy ngay trên máy (localhost).
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class DeliveryError(Exception):
    """Gửi Finance thất bại.

    retryable=True : lỗi tạm thời (Finance tắt, quá thời gian, HTTP 5xx), có thể gửi lại sau.
    retryable=False: Finance từ chối vì dữ liệu sai (HTTP 4xx), gửi lại cũng vô ích.
    """

    def __init__(self, reason: str, retryable: bool, status: int | None = None) -> None:
        super().__init__(reason)
        self.retryable = retryable
        self.status = status


def _read_json(response: Any) -> dict[str, Any]:
    try:
        data = json.loads(response.read().decode("utf-8"))
    except (ValueError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def send_to_finance(
    finance_message: dict[str, Any], base_url: str, timeout: float = 5.0
) -> dict[str, Any]:
    """POST một thông điệp sang Finance.

    Trả về {"http_status", "status"} với status là "accepted" hoặc "duplicate".
    Raise DeliveryError nếu không gửi được hoặc Finance từ chối.
    """
    if not base_url.startswith(("http://", "https://")):
        raise ValueError(f"finance_url phải bắt đầu bằng http:// hoặc https://, nhận được {base_url!r}")

    url = base_url.rstrip("/") + CHARGES_PATH
    body = json.dumps(finance_message, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url, data=body, method="POST",
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    try:
        with _OPENER.open(request, timeout=timeout) as response:  # noqa: S310
            data = _read_json(response)
            return {"http_status": response.status, "status": data.get("status", "accepted")}
    except urllib.error.HTTPError as exc:
        data = _read_json(exc)
        if exc.code == 409:
            return {"http_status": 409, "status": "duplicate"}
        detail = "; ".join(data.get("errors", [])) or data.get("error", exc.reason)
        raise DeliveryError(
            f"Finance từ chối (HTTP {exc.code}): {detail}",
            retryable=exc.code >= 500, status=exc.code,
        ) from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        raise DeliveryError(
            f"Không kết nối được Finance tại {url}: {reason}", retryable=True
        ) from None


def deliver_all(
    messages: list[dict[str, Any]], base_url: str, timeout: float = 5.0
) -> list[dict[str, Any]]:
    """Gửi từng thông điệp sang Finance. Một thông điệp lỗi không làm dừng các thông điệp còn lại."""
    results: list[dict[str, Any]] = []
    for message in messages:
        message_id = message.get("message_id")
        try:
            outcome = send_to_finance(message, base_url, timeout)
        except DeliveryError as exc:
            logger.error("DELIVERY_FAILED msg=%s retryable=%s reason=%s",
                         message_id, exc.retryable, exc)
            results.append({"message_id": message_id, "status": "failed",
                            "retryable": exc.retryable, "reason": str(exc)})
            continue
        logger.info("SENT msg=%s http=%s status=%s", message_id,
                    outcome["http_status"], outcome["status"])
        results.append({"message_id": message_id, **outcome})
    return results
