# TV1 – Bảng Data Mapping cho Normalizer

Nguồn quy ước: `models_contract.md` (mục 3 và 4). Code tương ứng: bảng `FIELD_MAPPINGS` trong `src/normalizer.py`.

| Key canonical | Bắt buộc | `academic_flat_v1` | `academic_nested_v2` | `academic_localized_v1` | Loại mapping | Quy tắc |
|---|---|---|---|---|---|---|
| `message_id` | Có | `message_id` | `message_id` | `message_id` | Giữ nguyên | Không rỗng, giữ nguyên ID gốc |
| `source_system` | Có | – | – | – | Hằng số | Luôn là `"Academic"` |
| `student_id` | Có | `student_id` | `student.id` | `ma_sv` | Rename / Flatten | Chuỗi không rỗng (giữ số 0 ở đầu) |
| `student_name` | Không | `student_name` | `student.name` | `ho_ten` | Rename / Flatten | Thiếu thì dùng `""` |
| `student_email` | Không | `student_email` | `student.email` | `email_sv` | Rename / Flatten | Thiếu thì dùng `""` |
| `course_id` | Có | `course_id` | `enrollment.course.code` | `ma_hp` | Rename / Flatten | Chuỗi không rỗng |
| `credits` | Có | `credits` | `enrollment.course.credit_count` | `so_tin_chi` | Rename / Flatten | Số nguyên > 0, không nhận bool, chuỗi, số thực |
| `registered_at` | Có | `registered_at` | `enrollment.registered_at` | `ngay_dang_ky` | Rename / Flatten | Chuỗi ISO 8601 hợp lệ |

Các chuỗi được bỏ khoảng trắng thừa ở hai đầu. Mọi lỗi đều raise `ValueError`, kèm `sample_id` và đường dẫn trường gốc, ví dụ:

```
[SAMPLE-003] 'so_tin_chi' phải là số nguyên, nhận được '3'
[SAMPLE-002] Thiếu trường bắt buộc 'enrollment.course.code' (-> course_id)
[SAMPLE-001] source_format 'academic_excel_v9' không được hỗ trợ. Chỉ hỗ trợ: academic_flat_v1, academic_nested_v2, academic_localized_v1
```

## Chạy kiểm thử

```bash
python -m unittest tests.test_normalizer -v
```

16 ca kiểm thử, bao phủ các mục 1, 2, 3 và 7 của mục 9 trong contract (phần thuộc Normalizer).

## Dữ liệu giả lập: `data/mock_registrations.json`

15 thông điệp, chia đều cho 3 định dạng, dùng mã sinh viên và học phần giả lập. File này bổ sung cho 3 mẫu trong `data/input_samples.json`, không thay thế file đó.

| Nhóm | Sample | Mục đích | Kết quả ở Normalizer |
|---|---|---|---|
| Hợp lệ | MOCK-001 → 009 | 3 mẫu mỗi định dạng; có mẫu thiếu tên/email (MOCK-002, 005), mã SV có số 0 ở đầu (MOCK-003) | Qua |
| Hợp lệ ở Normalizer, lỗi ở Enricher | MOCK-010 | Mã học phần `AIX999` không có trong `course_prices.json`, để TV2/TV3 kiểm thử "không tra cứu được đơn giá" | Qua |
| Lỗi | MOCK-011 | Thiếu `ma_sv` | `ValueError` |
| Lỗi | MOCK-012 | `credit_count = "bon"` (chữ) | `ValueError` |
| Lỗi | MOCK-013 | `credits = 0` | `ValueError` |
| Lỗi | MOCK-014 | Ngày `03/12/2026 08:40` không phải ISO 8601 | `ValueError` |
| Lỗi | MOCK-015 | `source_format` không hỗ trợ | `ValueError` |

Muốn chạy cả pipeline với dữ liệu này (sau khi TV2, TV3 xong): `run_pipeline("data/mock_registrations.json")`.
