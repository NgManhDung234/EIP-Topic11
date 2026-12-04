# TV3: Finance mô phỏng - đầu nhận thông điệp học phí qua HTTP
#
# Chạy riêng như một hệ thống độc lập:
#     python -m src.finance_service --port 8000
#
# Endpoint:
#     POST /finance/tuition-charges   nhận thông điệp tuition.charge_requested
#     GET  /finance/tuition-charges   xem các khoản học phí đã ghi nhận
#     GET  /health                    kiểm tra Finance đang chạy
#
# Finance KHÔNG tin Adapter: mọi thông điệp đều được kiểm tra lại theo
# models_contract.md mục 7 trước khi ghi nhận.
from __future__ import annotations

import argparse
import json
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from src.log_config import get_logger, use_utf8_console

logger = get_logger("eip.finance", "finance.log")

CHARGES_PATH = "/finance/tuition-charges"
HEALTH_PATH = "/health"
EVENT_TYPE = "tuition.charge_requested"
MAX_BODY_BYTES = 64 * 1024

ENVELOPE_KEYS = {"event_type", "message_id", "payload"}
PAYLOAD_FIELDS: dict[str, type] = {
    "student_id": str,
    "course_id": str,
    "course_name": str,
    "credits": int,
    "unit_price": int,
    "currency": str,
    "tuition_amount": int,
    "registered_at": str,
}


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_finance_message(message: Any) -> list[str]:
    """Kiểm tra thông điệp theo contract mục 7. Trả về danh sách lỗi (rỗng = hợp lệ)."""
    if not isinstance(message, dict):
        return ["Thông điệp phải là JSON object"]

    errors: list[str] = []
    missing = ENVELOPE_KEYS - message.keys()
    extra = message.keys() - ENVELOPE_KEYS
    if missing:
        errors.append(f"Thiếu trường: {', '.join(sorted(missing))}")
    if extra:
        errors.append(f"Có trường ngoài contract: {', '.join(sorted(extra))}")

    if "event_type" in message and message["event_type"] != EVENT_TYPE:
        errors.append(f"event_type phải là '{EVENT_TYPE}', nhận được {message['event_type']!r}")

    if "message_id" in message:
        message_id = message["message_id"]
        if not isinstance(message_id, str) or not message_id.strip():
            errors.append("message_id phải là chuỗi không rỗng")

    payload = message.get("payload")
    if "payload" not in message:
        return errors
    if not isinstance(payload, dict):
        return errors + ["payload phải là JSON object"]

    payload_missing = PAYLOAD_FIELDS.keys() - payload.keys()
    payload_extra = payload.keys() - PAYLOAD_FIELDS.keys()
    if payload_missing:
        errors.append(f"payload thiếu trường: {', '.join(sorted(payload_missing))}")
    if payload_extra:
        errors.append(f"payload có trường không được phép: {', '.join(sorted(payload_extra))}")

    for field, expected in PAYLOAD_FIELDS.items():
        if field not in payload:
            continue
        value = payload[field]
        if expected is int and not _is_int(value):
            errors.append(f"payload.{field} phải là số nguyên, nhận được {value!r}")
        elif expected is str and (not isinstance(value, str) or not value.strip()):
            errors.append(f"payload.{field} phải là chuỗi không rỗng")

    if not errors:
        if payload["credits"] <= 0:
            errors.append("payload.credits phải > 0")
        if payload["unit_price"] < 0:
            errors.append("payload.unit_price phải >= 0")
        if payload["tuition_amount"] != payload["credits"] * payload["unit_price"]:
            errors.append(
                "payload.tuition_amount không bằng credits * unit_price "
                f"({payload['tuition_amount']} != {payload['credits']} * {payload['unit_price']})"
            )
        if len(payload["currency"]) != 3 or not payload["currency"].isupper():
            errors.append("payload.currency phải là mã ISO 4217 gồm 3 chữ in hoa")
        try:
            datetime.fromisoformat(payload["registered_at"])
        except ValueError:
            errors.append("payload.registered_at không đúng định dạng ISO 8601")
    return errors


class FinanceLedger:
    """Sổ ghi nhận học phí trong bộ nhớ. Khởi động lại Finance thì sổ bị xóa."""

    def __init__(self) -> None:
        self._items: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    def add(self, message: dict[str, Any]) -> bool:
        """Ghi nhận khoản học phí. Trả về False nếu message_id đã có (trùng)."""
        message_id = message["message_id"]
        with self._lock:
            if message_id in self._items:
                return False
            self._items[message_id] = {
                "received_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "message": message,
            }
            return True

    def items(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._items.values())


class FinanceServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address: tuple[str, int]) -> None:
        super().__init__(address, FinanceHandler)
        self.ledger = FinanceLedger()


class FinanceHandler(BaseHTTPRequestHandler):
    server_version = "FinanceSimulator/1.0"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        pass  # Dùng logger riêng bên dưới thay cho log mặc định của http.server

    def _send_json(self, status: int, body: dict[str, Any]) -> None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        ledger: FinanceLedger = self.server.ledger  # type: ignore[attr-defined]
        if self.path == HEALTH_PATH:
            self._send_json(200, {"status": "up"})
        elif self.path == CHARGES_PATH:
            items = ledger.items()
            self._send_json(200, {"count": len(items), "items": items})
        else:
            self._send_json(404, {"status": "error", "error": "Không có endpoint này"})

    def do_POST(self) -> None:  # noqa: N802
        if self.path != CHARGES_PATH:
            self._send_json(404, {"status": "error", "error": "Không có endpoint này"})
            return

        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0:
            self._send_json(400, {"status": "error", "error": "Body rỗng"})
            return
        if length > MAX_BODY_BYTES:
            self._send_json(413, {"status": "error", "error": "Body quá lớn"})
            return

        raw = self.rfile.read(length)
        try:
            message = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            logger.error("REJECTED reason=body không phải JSON hợp lệ (%s)", exc)
            self._send_json(400, {"status": "error", "error": "Body không phải JSON hợp lệ"})
            return

        message_id = message.get("message_id") if isinstance(message, dict) else None
        logger.info("RECEIVED msg=%s", message_id)

        errors = validate_finance_message(message)
        if errors:
            logger.error("REJECTED msg=%s errors=%s", message_id, "; ".join(errors))
            self._send_json(422, {"status": "rejected", "message_id": message_id, "errors": errors})
            return

        ledger: FinanceLedger = self.server.ledger  # type: ignore[attr-defined]
        payload = message["payload"]
        if not ledger.add(message):
            logger.warning("DUPLICATE msg=%s (đã ghi nhận trước đó, bỏ qua)", message_id)
            self._send_json(409, {"status": "duplicate", "message_id": message_id})
            return

        logger.info(
            "ACCEPTED msg=%s student=%s course=%s tuition=%s %s",
            message_id, payload["student_id"], payload["course_id"],
            payload["tuition_amount"], payload["currency"],
        )
        self._send_json(201, {"status": "accepted", "message_id": message_id})


def create_server(host: str = "127.0.0.1", port: int = 8000) -> FinanceServer:
    """Tạo server (port=0 để hệ điều hành chọn cổng trống, dùng cho test)."""
    return FinanceServer((host, port))


def main(argv: list[str] | None = None) -> int:
    use_utf8_console()
    parser = argparse.ArgumentParser(description="Finance mô phỏng - nhận học phí qua HTTP")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)

    server = create_server(args.host, args.port)
    logger.info("Finance mô phỏng đang chạy tại http://%s:%d%s (Ctrl+C để dừng)",
                args.host, server.server_address[1], CHARGES_PATH)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Finance mô phỏng dừng. Đã ghi nhận %d khoản học phí.", len(server.ledger.items()))
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
