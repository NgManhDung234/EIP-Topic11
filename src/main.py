# TV3: Điều phối pipeline Academic -> Adapter -> Finance
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from src.enricher_filter import enrich_message, filter_for_finance
from src.finance_client import deliver_all
from src.log_config import get_logger, use_utf8_console
from src.normalizer import normalize_message

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_PATH = PROJECT_ROOT / "data" / "input_samples.json"
DEFAULT_PRICES_PATH = PROJECT_ROOT / "data" / "course_prices.json"

FINANCE_ENVELOPE_KEYS = {"event_type", "message_id", "payload"}
FORBIDDEN_FINANCE_FIELDS = ("student_name", "student_email", "source_system")

logger = get_logger("eip.adapter", "adapter.log")


class StageError(ValueError):
    """Lỗi xảy ra ở một bước của pipeline. Vẫn là ValueError theo đúng contract."""

    def __init__(self, stage: str, reason: str) -> None:
        super().__init__(reason)
        self.stage = stage
        self.reason = reason


@dataclass
class PipelineReport:
    successes: list[dict[str, Any]] = field(default_factory=list)
    failures: list[dict[str, str]] = field(default_factory=list)  # sample_id, stage, reason


def load_json_file(file_path: str | Path) -> dict[str, Any] | list[Any]:
    path = Path(file_path)
    try:
        # utf-8-sig đọc được cả file có BOM (hay gặp khi lưu bằng Notepad trên Windows)
        with path.open("r", encoding="utf-8-sig") as file:
            return json.load(file)
    except FileNotFoundError:
        raise FileNotFoundError(f"Không tìm thấy file: {path}") from None
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"File {path} sai cú pháp JSON (dòng {exc.lineno}, cột {exc.colno}): {exc.msg}"
        ) from None


def _check_outgoing(finance_message: dict[str, Any], canonical: dict[str, Any]) -> None:
    """Kiểm tra lần cuối thông điệp trước khi gửi Finance (models_contract.md mục 7 và 9)."""
    problems: list[str] = []
    if set(finance_message) != FINANCE_ENVELOPE_KEYS:
        problems.append(f"envelope có key sai: {sorted(finance_message)}")
    payload = finance_message.get("payload", {})
    leaked = [name for name in FORBIDDEN_FINANCE_FIELDS if name in payload or name in finance_message]
    if leaked:
        problems.append(f"lộ trường không được gửi Finance: {', '.join(leaked)}")
    if finance_message.get("message_id") != canonical["message_id"]:
        problems.append("message_id bị thay đổi so với đầu vào")
    if payload.get("tuition_amount") != payload.get("credits", 0) * payload.get("unit_price", 0):
        problems.append("tuition_amount không bằng credits * unit_price")
    if problems:
        raise StageError("OutputCheck", "; ".join(problems))


def process_message(
    message: dict[str, Any],
    course_prices: dict[str, Any]
) -> dict[str, Any]:
    """Normalizer -> Content Enricher -> Content Filter. Lỗi nào cũng là StageError (ValueError)."""
    try:
        canonical = normalize_message(message)
    except ValueError as exc:
        raise StageError("Normalizer", str(exc)) from exc
    logger.info("NORMALIZED msg=%s student=%s course=%s credits=%s",
                canonical["message_id"], canonical["student_id"],
                canonical["course_id"], canonical["credits"])

    try:
        enriched = enrich_message(canonical, course_prices)
    except ValueError as exc:
        raise StageError("Enricher", f"[{canonical['message_id']}] {exc}") from exc
    logger.info("ENRICHED msg=%s unit_price=%s %s tuition=%s",
                canonical["message_id"], enriched["unit_price"],
                enriched["currency"], enriched["tuition_amount"])

    try:
        finance_message = filter_for_finance(enriched)
    except ValueError as exc:
        raise StageError("Filter", f"[{canonical['message_id']}] {exc}") from exc

    _check_outgoing(finance_message, canonical)
    logger.info("FILTERED msg=%s payload_fields=%d", canonical["message_id"],
                len(finance_message["payload"]))
    return finance_message


def _label(message: Any, index: int) -> str:
    if isinstance(message, dict) and isinstance(message.get("sample_id"), str):
        return message["sample_id"]
    return f"#{index}"


def run_pipeline_detailed(
    input_path: str | Path = DEFAULT_INPUT_PATH,
    prices_path: str | Path = DEFAULT_PRICES_PATH
) -> PipelineReport:
    """Xử lý toàn bộ file đầu vào, trả về cả thành công lẫn thất bại (kèm bước lỗi và nguyên nhân)."""
    messages = load_json_file(input_path)
    course_prices = load_json_file(prices_path)
    if not isinstance(messages, list):
        raise ValueError(f"File đầu vào {input_path} phải là JSON array")
    if not isinstance(course_prices, dict):
        raise ValueError(f"File đơn giá {prices_path} phải là JSON object")

    logger.info("START input=%s prices=%s messages=%d", Path(input_path).name,
                Path(prices_path).name, len(messages))
    report = PipelineReport()
    seen_ids: set[str] = set()

    for index, message in enumerate(messages, start=1):
        label = _label(message, index)
        source_format = message.get("source_format") if isinstance(message, dict) else None
        logger.info("RECEIVED sample=%s format=%s", label, source_format)
        try:
            finance_message = process_message(message, course_prices)
            message_id = finance_message["message_id"]
            if message_id in seen_ids:
                raise StageError("DuplicateCheck",
                                 f"message_id {message_id!r} đã được xử lý trước đó trong lần chạy này")
            seen_ids.add(message_id)
        except StageError as exc:
            stage, reason = exc.stage, exc.reason
        except Exception as exc:  # noqa: BLE001 - một thông điệp lỗi không được làm dừng cả lô
            stage, reason = "Unexpected", f"{type(exc).__name__}: {exc}"
        else:
            report.successes.append(finance_message)
            logger.info("OK sample=%s msg=%s", label, message_id)
            continue

        report.failures.append({"sample_id": label, "stage": stage, "reason": reason})
        logger.error("REJECTED sample=%s stage=%s reason=%s", label, stage, reason)

    logger.info("DONE total=%d ok=%d rejected=%d", len(messages),
                len(report.successes), len(report.failures))
    return report


def run_pipeline(
    input_path: str | Path = DEFAULT_INPUT_PATH,
    prices_path: str | Path = DEFAULT_PRICES_PATH
) -> list[dict[str, Any]]:
    """Theo contract: in danh sách kết quả JSON và trả về danh sách thông điệp thành công."""
    report = run_pipeline_detailed(input_path, prices_path)
    print(json.dumps(report.successes, ensure_ascii=False, indent=2))
    return report.successes


def _print_summary(report: PipelineReport, deliveries: list[dict[str, Any]] | None) -> None:
    total = len(report.successes) + len(report.failures)
    lines = ["", "=== TÓM TẮT ===",
             f"Đầu vào: {total} | Chuẩn hóa thành công: {len(report.successes)} "
             f"| Bị từ chối: {len(report.failures)}"]
    for item in report.failures:
        lines.append(f"  - {item['sample_id']} [{item['stage']}] {item['reason']}")
    if deliveries is not None:
        counts = {name: sum(1 for d in deliveries if d["status"] == name)
                  for name in ("accepted", "duplicate", "failed")}
        lines.append(f"Gửi Finance: accepted={counts['accepted']} "
                     f"duplicate={counts['duplicate']} failed={counts['failed']}")
        for item in deliveries:
            if item["status"] == "failed":
                lines.append(f"  - {item['message_id']}: {item['reason']}")
    print("\n".join(lines), file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    use_utf8_console()
    parser = argparse.ArgumentParser(description="Integration Adapter: Academic -> Finance")
    parser.add_argument("--input", default=str(DEFAULT_INPUT_PATH), help="File JSON thông điệp Academic")
    parser.add_argument("--prices", default=str(DEFAULT_PRICES_PATH), help="File JSON đơn giá học phần")
    parser.add_argument("--finance-url", help="Nếu có, gửi kết quả sang Finance, ví dụ http://127.0.0.1:8000")
    parser.add_argument("--timeout", type=float, default=5.0, help="Thời gian chờ Finance (giây)")
    parser.add_argument("--out", help="Nếu có, lưu danh sách thông điệp gửi Finance ra file JSON")
    args = parser.parse_args(argv)

    try:
        report = run_pipeline_detailed(args.input, args.prices)
    except (OSError, ValueError) as exc:
        logger.error("FATAL %s", exc)
        return 1

    print(json.dumps(report.successes, ensure_ascii=False, indent=2))
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(
            json.dumps(report.successes, ensure_ascii=False, indent=2), encoding="utf-8")

    deliveries = None
    if args.finance_url:
        try:
            deliveries = deliver_all(report.successes, args.finance_url, args.timeout)
        except ValueError as exc:
            logger.error("FATAL %s", exc)
            return 1

    _print_summary(report, deliveries)
    return 0


if __name__ == "__main__":
    sys.exit(main())
