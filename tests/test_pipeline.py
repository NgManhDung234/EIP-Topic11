"""Kiểm thử tích hợp Chủ đề 11 (TV3).

Bám theo models_contract.md mục 9 (kiểm thử tối thiểu) và thêm các kịch bản tích hợp
Adapter <-> Finance qua HTTP thật (Finance chạy trong một thread, cổng do hệ điều hành chọn).
"""
import copy
import json
import tempfile
import threading
import unittest
from pathlib import Path

from src import main as adapter
from src.finance_client import DeliveryError, deliver_all, send_to_finance
from src.finance_service import CHARGES_PATH, create_server, validate_finance_message
from src.main import StageError, process_message, run_pipeline_detailed

ROOT = Path(__file__).resolve().parents[1]
INPUT_SAMPLES = ROOT / "data" / "input_samples.json"
PRICES = ROOT / "data" / "course_prices.json"
SCENARIOS = ROOT / "data" / "test_scenarios.json"

CANONICAL_KEYS = {"message_id", "source_system", "student_id", "student_name",
                  "student_email", "course_id", "credits", "registered_at"}
OMIT = object()

# Đường dẫn từng trường trong mỗi định dạng. Viết lại độc lập với code của TV1
# để làm "đáp án" khi kiểm thử.
PATHS = {
    "academic_flat_v1": {
        "message_id": "message_id", "student_id": "student_id", "student_name": "student_name",
        "student_email": "student_email", "course_id": "course_id", "credits": "credits",
        "registered_at": "registered_at"},
    "academic_nested_v2": {
        "message_id": "message_id", "student_id": "student.id", "student_name": "student.name",
        "student_email": "student.email", "course_id": "enrollment.course.code",
        "credits": "enrollment.course.credit_count", "registered_at": "enrollment.registered_at"},
    "academic_localized_v1": {
        "message_id": "message_id", "student_id": "ma_sv", "student_name": "ho_ten",
        "student_email": "email_sv", "course_id": "ma_hp", "credits": "so_tin_chi",
        "registered_at": "ngay_dang_ky"},
}
REQUIRED = ("message_id", "student_id", "course_id", "credits", "registered_at")


def build(source_format, **overrides):
    """Tạo envelope đầu vào hợp lệ; truyền field=OMIT để bỏ trường đó."""
    values = {"message_id": "MSG-T-1", "student_id": "20269999", "student_name": "Test User",
              "student_email": "test@example.edu.vn", "course_id": "INT101", "credits": 3,
              "registered_at": "2026-11-30T09:15:00+07:00"}
    values.update(overrides)
    payload = {}
    for field, path in PATHS[source_format].items():
        if values[field] is OMIT:
            continue
        node = payload
        *parents, leaf = path.split(".")
        for key in parents:
            node = node.setdefault(key, {})
        node[leaf] = values[field]
    return {"sample_id": "T-1", "source_format": source_format, "payload": payload}


def load(path):
    with open(path, encoding="utf-8") as file:
        return json.load(file)


class TestCanonicalAndRequiredFields(unittest.TestCase):
    """Contract mục 9: điểm 1, 2, 3, 7."""

    def test_three_formats_give_same_canonical_structure(self):
        for sample in load(INPUT_SAMPLES):
            with self.subTest(sample["sample_id"]):
                finance = process_message(sample, load(PRICES))
                self.assertEqual(set(finance), {"event_type", "message_id", "payload"})

    def test_missing_required_field_is_rejected_at_normalizer(self):
        for fmt in PATHS:
            for field in REQUIRED:
                with self.subTest(format=fmt, missing=field):
                    with self.assertRaises(StageError) as ctx:
                        process_message(build(fmt, **{field: OMIT}), load(PRICES))
                    self.assertEqual(ctx.exception.stage, "Normalizer")

    def test_empty_required_field_is_rejected(self):
        for field in ("message_id", "student_id", "course_id", "registered_at"):
            with self.subTest(field=field):
                with self.assertRaises(StageError):
                    process_message(build("academic_flat_v1", **{field: "   "}), load(PRICES))

    def test_invalid_credits_are_rejected(self):
        for bad in (0, -1, "3", 2.5, True, None):
            for fmt in PATHS:
                with self.subTest(format=fmt, credits=bad):
                    with self.assertRaises(StageError):
                        process_message(build(fmt, credits=bad), load(PRICES))

    def test_bad_date_and_unsupported_format_are_rejected(self):
        with self.assertRaises(StageError):
            process_message(build("academic_flat_v1", registered_at="01/12/2026"), load(PRICES))
        message = build("academic_flat_v1")
        message["source_format"] = "academic_xml_v1"
        with self.assertRaises(StageError):
            process_message(message, load(PRICES))

    def test_message_id_is_preserved_end_to_end(self):
        for fmt in PATHS:
            with self.subTest(format=fmt):
                finance = process_message(build(fmt, message_id="MSG-KEEP-ME"), load(PRICES))
                self.assertEqual(finance["message_id"], "MSG-KEEP-ME")

    def test_optional_name_and_email_may_be_missing(self):
        for fmt in PATHS:
            with self.subTest(format=fmt):
                message = build(fmt, student_name=OMIT, student_email=OMIT)
                self.assertEqual(process_message(message, load(PRICES))["event_type"],
                                 "tuition.charge_requested")


class TestEnrichAndFilter(unittest.TestCase):
    """Contract mục 9: điểm 4, 5, 6."""

    def test_unknown_course_is_rejected_at_enricher(self):
        with self.assertRaises(StageError) as ctx:
            process_message(build("academic_flat_v1", course_id="ABC999"), load(PRICES))
        self.assertEqual(ctx.exception.stage, "Enricher")
        self.assertIn("ABC999", ctx.exception.reason)

    def test_no_default_price_when_lookup_fails(self):
        with self.assertRaises(StageError):
            process_message(build("academic_flat_v1"), {})  # bảng giá rỗng

    def test_tuition_equals_credits_times_unit_price(self):
        for sample in load(INPUT_SAMPLES):
            with self.subTest(sample["sample_id"]):
                payload = process_message(sample, load(PRICES))["payload"]
                self.assertEqual(payload["tuition_amount"], payload["credits"] * payload["unit_price"])

    def test_known_amounts(self):
        expected = {"MSG-2026-001": 1_350_000, "MSG-2026-002": 2_080_000, "MSG-2026-003": 1_440_000}
        for sample in load(INPUT_SAMPLES):
            finance = process_message(sample, load(PRICES))
            self.assertEqual(finance["payload"]["tuition_amount"], expected[finance["message_id"]])

    def test_finance_message_has_no_personal_or_internal_fields(self):
        for sample in load(INPUT_SAMPLES):
            finance = process_message(sample, load(PRICES))
            flat = json.dumps(finance)
            for name in ("student_name", "student_email", "source_system"):
                self.assertNotIn(name, flat)
            self.assertNotIn("example.edu.vn", flat)

    def test_input_is_not_modified(self):
        sample = load(INPUT_SAMPLES)[0]
        before = copy.deepcopy(sample)
        process_message(sample, load(PRICES))
        self.assertEqual(sample, before)

    def test_output_check_catches_tampered_message(self):
        canonical = {"message_id": "MSG-1"}
        bad = {"event_type": "tuition.charge_requested", "message_id": "MSG-1",
               "payload": {"credits": 3, "unit_price": 10, "tuition_amount": 99, "student_name": "X"}}
        with self.assertRaises(StageError) as ctx:
            adapter._check_outgoing(bad, canonical)
        self.assertEqual(ctx.exception.stage, "OutputCheck")


class TestPipeline(unittest.TestCase):
    # Kết quả mong đợi của data/test_scenarios.json: sample_id -> bước bị từ chối (None = thành công)
    EXPECTED = {
        "TC-01-VALID-FLAT": None,
        "TC-02-MISSING-STUDENT-ID": "Normalizer",
        "TC-03-MISSING-COURSE-CODE": "Normalizer",
        "TC-04-CREDITS-ZERO": "Normalizer",
        "TC-05-CREDITS-STRING": "Normalizer",
        "TC-06-COURSE-NOT-IN-PRICE-LIST": "Enricher",
        "TC-07-UNSUPPORTED-FORMAT": "Normalizer",
        "TC-08-BAD-DATE": "Normalizer",
        "TC-09-MISSING-MESSAGE-ID": "Normalizer",
        "TC-10-VALID-NESTED-NO-NAME-EMAIL": None,
        "TC-11-DUPLICATE-OF-TC-01": "DuplicateCheck",
    }

    def test_default_samples_all_succeed(self):
        report = run_pipeline_detailed(INPUT_SAMPLES, PRICES)
        self.assertEqual(len(report.successes), 3)
        self.assertEqual(report.failures, [])

    def test_scenarios_each_fail_at_the_expected_stage(self):
        report = run_pipeline_detailed(SCENARIOS, PRICES)
        failed = {item["sample_id"]: item["stage"] for item in report.failures}
        expected_failed = {key: stage for key, stage in self.EXPECTED.items() if stage}
        self.assertEqual(failed, expected_failed)
        self.assertEqual({m["message_id"] for m in report.successes}, {"MSG-TC-01", "MSG-TC-10"})

    def test_bad_message_does_not_stop_the_rest(self):
        good, bad = load(INPUT_SAMPLES)[0], {"not": "an envelope"}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "mixed.json"
            path.write_text(json.dumps([bad, good, "chuoi", None, load(INPUT_SAMPLES)[1]]), encoding="utf-8")
            report = run_pipeline_detailed(path, PRICES)
        self.assertEqual(len(report.successes), 2)
        self.assertEqual(len(report.failures), 3)

    def test_load_json_file_errors_are_clear(self):
        with self.assertRaisesRegex(FileNotFoundError, "Không tìm thấy"):
            adapter.load_json_file(ROOT / "data" / "khong_ton_tai.json")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "broken.json"
            path.write_text("[ {", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "sai cú pháp JSON"):
                adapter.load_json_file(path)

    def test_input_must_be_a_list_and_prices_an_object(self):
        with tempfile.TemporaryDirectory() as folder:
            obj = Path(folder) / "obj.json"
            obj.write_text("{}", encoding="utf-8")
            arr = Path(folder) / "arr.json"
            arr.write_text("[]", encoding="utf-8")
            with self.assertRaises(ValueError):
                run_pipeline_detailed(obj, PRICES)
            with self.assertRaises(ValueError):
                run_pipeline_detailed(INPUT_SAMPLES, arr)


class TestFinanceOverHttp(unittest.TestCase):
    """Adapter <-> Finance mô phỏng qua HTTP thật."""

    def setUp(self):
        self.server = create_server("127.0.0.1", 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def good_messages(self):
        return run_pipeline_detailed(INPUT_SAMPLES, PRICES).successes

    def test_three_messages_are_accepted_and_stored(self):
        results = deliver_all(self.good_messages(), self.url)
        self.assertEqual([r["status"] for r in results], ["accepted"] * 3)
        self.assertEqual([r["http_status"] for r in results], [201] * 3)
        stored = {i["message"]["message_id"]: i["message"] for i in self.server.ledger.items()}
        self.assertEqual(set(stored), {"MSG-2026-001", "MSG-2026-002", "MSG-2026-003"})
        self.assertEqual(stored["MSG-2026-002"]["payload"]["tuition_amount"], 2_080_000)

    def test_sending_twice_is_reported_as_duplicate_and_not_stored_twice(self):
        messages = self.good_messages()
        deliver_all(messages, self.url)
        results = deliver_all(messages, self.url)
        self.assertEqual([r["status"] for r in results], ["duplicate"] * 3)
        self.assertEqual(len(self.server.ledger.items()), 3)

    def test_finance_rejects_inconsistent_amount(self):
        message = self.good_messages()[0]
        message["payload"]["tuition_amount"] += 1
        with self.assertRaises(DeliveryError) as ctx:
            send_to_finance(message, self.url)
        self.assertEqual(ctx.exception.status, 422)
        self.assertFalse(ctx.exception.retryable)
        self.assertEqual(len(self.server.ledger.items()), 0)

    def test_finance_rejects_leaked_personal_field(self):
        message = self.good_messages()[0]
        message["payload"]["student_email"] = "an.nguyen@example.edu.vn"
        with self.assertRaises(DeliveryError) as ctx:
            send_to_finance(message, self.url)
        self.assertEqual(ctx.exception.status, 422)
        self.assertIn("student_email", str(ctx.exception))

    def test_finance_rejects_missing_field_and_wrong_event_type(self):
        for mutate in (lambda m: m["payload"].pop("currency"),
                       lambda m: m.update(event_type="something.else")):
            message = self.good_messages()[0]
            mutate(message)
            with self.subTest(errors=validate_finance_message(message)):
                with self.assertRaises(DeliveryError) as ctx:
                    send_to_finance(message, self.url)
                self.assertEqual(ctx.exception.status, 422)

    def test_malformed_body_and_unknown_path(self):
        import urllib.error
        import urllib.request
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        bad_json = urllib.request.Request(self.url + CHARGES_PATH, data=b"{khong phai json",
                                          method="POST")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            opener.open(bad_json, timeout=5)
        self.assertEqual(ctx.exception.code, 400)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            opener.open(self.url + "/khong-co", timeout=5)
        self.assertEqual(ctx.exception.code, 404)

    def test_health_endpoint(self):
        import urllib.request
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(self.url + "/health", timeout=5) as response:
            self.assertEqual(json.load(response), {"status": "up"})


class TestFinanceUnavailable(unittest.TestCase):
    def closed_port_url(self):
        server = create_server("127.0.0.1", 0)
        port = server.server_address[1]
        server.server_close()  # đóng ngay: cổng này không còn ai lắng nghe
        return f"http://127.0.0.1:{port}"

    def test_connection_refused_is_retryable_delivery_error(self):
        message = run_pipeline_detailed(INPUT_SAMPLES, PRICES).successes[0]
        with self.assertRaises(DeliveryError) as ctx:
            send_to_finance(message, self.closed_port_url(), timeout=2)
        self.assertTrue(ctx.exception.retryable)
        self.assertIn("Không kết nối được Finance", str(ctx.exception))

    def test_deliver_all_reports_every_failure_without_crashing(self):
        messages = run_pipeline_detailed(INPUT_SAMPLES, PRICES).successes
        results = deliver_all(messages, self.closed_port_url(), timeout=2)
        self.assertEqual([r["status"] for r in results], ["failed"] * 3)
        self.assertTrue(all(r["retryable"] for r in results))

    def test_rejects_non_http_url(self):
        message = run_pipeline_detailed(INPUT_SAMPLES, PRICES).successes[0]
        with self.assertRaises(ValueError):
            send_to_finance(message, "ftp://127.0.0.1")


if __name__ == "__main__":
    unittest.main()
