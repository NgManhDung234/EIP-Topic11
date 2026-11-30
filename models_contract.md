# Contract-First: Chủ đề 11 – EIP Message Transformation

Phiên bản: 1.0. Đây là nguồn quy ước duy nhất cho cả nhóm. Mọi thay đổi key, kiểu dữ liệu hoặc chữ ký hàm phải được cả nhóm thống nhất và cập nhật tại đây trước khi sửa code.

## 1. Quy ước chung
- Encoding UTF-8; định dạng JSON; key dùng `snake_case`.
- Mã sinh viên và mã học phần là `string` (giữ được số 0 ở đầu).
- `credits`, `unit_price`, `tuition_amount` là số nguyên.
- Thời điểm dùng chuỗi ISO 8601, ví dụ `2026-11-30T09:15:00+07:00`.
- Tiền tệ dùng mã ISO 4217; demo dùng `VND`.
- Trường bắt buộc không được thiếu hoặc rỗng. `credits` phải là số nguyên dương.
- `message_id` duy nhất cho mỗi thông điệp.

## 2. Envelope đầu vào
`data/input_samples.json` là một JSON array. Mỗi phần tử có:
| Key | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `sample_id` | string | Có | Mã mẫu kiểm thử |
| `source_format` | string | Có | Định dạng nguồn |
| `payload` | object | Có | Nội dung Academic gửi |

## 3. Ba mẫu đầu vào

### A. `academic_flat_v1`
| Key | Kiểu | Bắt buộc |
|---|---|---|
| `message_id` | string | Có |
| `student_id` | string | Có |
| `student_name` | string | Không |
| `student_email` | string | Không |
| `course_id` | string | Có |
| `credits` | integer > 0 | Có |
| `registered_at` | string ISO 8601 | Có |

### B. `academic_nested_v2`
| Đường dẫn | Kiểu | Bắt buộc |
|---|---|---|
| `message_id` | string | Có |
| `student.id` | string | Có |
| `student.name` | string | Không |
| `student.email` | string | Không |
| `enrollment.course.code` | string | Có |
| `enrollment.course.credit_count` | integer > 0 | Có |
| `enrollment.registered_at` | string ISO 8601 | Có |

### C. `academic_localized_v1`
| Key | Kiểu | Bắt buộc |
|---|---|---|
| `message_id` | string | Có |
| `ma_sv` | string | Có |
| `ho_ten` | string | Không |
| `email_sv` | string | Không |
| `ma_hp` | string | Có |
| `so_tin_chi` | integer > 0 | Có |
| `ngay_dang_ky` | string ISO 8601 | Có |

## 4. Canonical Data Model
Normalizer phải chuyển cả ba định dạng về đúng object sau:

| Key | Kiểu | Bắt buộc | Quy tắc |
|---|---|---|---|
| `message_id` | string | Có | Giữ nguyên ID gốc |
| `source_system` | string | Có | Cố định `Academic` |
| `student_id` | string | Có | Mã sinh viên |
| `student_name` | string | Không | Nếu nguồn thiếu, dùng `""` |
| `student_email` | string | Không | Nếu nguồn thiếu, dùng `""` |
| `course_id` | string | Có | Mã học phần |
| `credits` | integer > 0 | Có | Số tín chỉ |
| `registered_at` | string ISO 8601 | Có | Thời điểm đăng ký |

Ví dụ:

```json
{
  "message_id": "MSG-2026-001",
  "source_system": "Academic",
  "student_id": "20260001",
  "student_name": "Nguyen Van An",
  "student_email": "an.nguyen@example.edu.vn",
  "course_id": "INT101",
  "credits": 3,
  "registered_at": "2026-11-30T09:15:00+07:00"
}
```

## 5. Nguồn dữ liệu phụ: `data/course_prices.json`
JSON object ánh xạ `course_id` tới:
| Key | Kiểu | Bắt buộc |
|---|---|---|
| `course_name` | string | Có |
| `unit_price` | integer >= 0 | Có |
| `currency` | string | Có |

Không tìm thấy `course_id` thì Enricher phải raise `ValueError`, tuyệt đối không tự đặt giá mặc định.

## 6. Dữ liệu sau Content Enricher
Enricher giữ nguyên Canonical Data Model và bổ sung:
- `course_name`: string
- `unit_price`: integer
- `currency`: string
- `tuition_amount`: integer, bằng `credits * unit_price`

## 7. JSON đầu ra gửi Finance
Content Filter tạo đúng envelope:

| Key | Kiểu | Bắt buộc |
|---|---|---|
| `event_type` | string | Có, cố định `tuition.charge_requested` |
| `message_id` | string | Có, giữ nguyên ID gốc |
| `payload` | object | Có |

`payload` chỉ chứa:
| Key | Kiểu | Bắt buộc |
|---|---|---|
| `student_id` | string | Có |
| `course_id` | string | Có |
| `course_name` | string | Có |
| `credits` | integer | Có |
| `unit_price` | integer | Có |
| `currency` | string | Có |
| `tuition_amount` | integer | Có |
| `registered_at` | string ISO 8601 | Có |

Ví dụ:

```json
{
  "event_type": "tuition.charge_requested",
  "message_id": "MSG-2026-001",
  "payload": {
    "student_id": "20260001",
    "course_id": "INT101",
    "course_name": "Nhap mon Tich hop he thong",
    "credits": 3,
    "unit_price": 450000,
    "currency": "VND",
    "tuition_amount": 1350000,
    "registered_at": "2026-11-30T09:15:00+07:00"
  }
}
```

Các trường `student_name`, `student_email`, `source_system` phải bị loại khỏi thông điệp Finance.

## 8. Public function contract

### TV1 – `src/normalizer.py`
`normalize_message(message: dict) -> dict`
- Nhận một envelope đầu vào gồm `sample_id`, `source_format`, `payload`.
- Trả về đúng Canonical Data Model ở mục 4.
- Định dạng không hỗ trợ hoặc thiếu/sai trường bắt buộc: raise `ValueError`.

### TV2 – `src/enricher_filter.py`
`enrich_message(canonical_message: dict, course_prices: dict) -> dict`
- Trả về bản sao Canonical Data Model được bổ sung 4 trường ở mục 6.
- Không tìm thấy giá hoặc dữ liệu giá sai: raise `ValueError`.

`filter_for_finance(enriched_message: dict) -> dict`
- Trả về Finance envelope đúng mục 7.
- Không thêm key ngoài contract.

### TV3 – `src/main.py`
`load_json_file(file_path: str) -> dict | list`
- Đọc JSON từ file.

`process_message(message: dict, course_prices: dict) -> dict`
- Điều phối Normalizer -> Enricher -> Filter.

`run_pipeline(input_path: str, prices_path: str) -> list`
- Đọc dữ liệu, xử lý từng thông điệp.
- Một thông điệp lỗi không được làm dừng các thông điệp còn lại.
- Ghi rõ `sample_id` và nguyên nhân lỗi; trả về danh sách kết quả thành công.

## 9. Kiểm thử tối thiểu
1. Ba mẫu hợp lệ phải ra cùng cấu trúc Canonical.
2. Thiếu `message_id`, `student_id`, `course_id`, `credits` hoặc `registered_at`: từ chối.
3. `credits` không phải số nguyên dương: từ chối.
4. Không tìm thấy đơn giá: từ chối.
5. `tuition_amount == credits * unit_price`.
6. Finance output không chứa `student_name`, `student_email`, `source_system`.
7. `message_id` giữ nguyên từ đầu vào đến đầu ra.

## 10. Git workflow
- TV1: branch `feature/normalizer`.
- TV2: branch `feature/enricher-filter`.
- TV3: branch `feature/pipeline`.
- Không tự ý đổi public function hoặc schema.
- TV3 chỉ gọi public function của TV1/TV2, không viết lại logic của họ.
