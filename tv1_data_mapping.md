# TV1 – Bảng Data Mapping cho Normalizer

Tài liệu này mô tả cách `normalize_message()` (`src/normalizer.py`) chuyển ba định dạng thông điệp Academic về Canonical Data Model.
Nguồn quy ước: `models_contract.md`, mục 3 (ba mẫu đầu vào) và mục 4 (Canonical Data Model).

## 1. Data Mapping là gì

Data Mapping là bảng ghi rõ **trường nào ở nguồn tương ứng với trường nào ở đích** và **quy tắc biến đổi** khi chuyển.
Ba định dạng đầu vào cùng mang một ý nghĩa ("sinh viên X đăng ký học phần Y, Z tín chỉ") nhưng đặt tên và tổ chức trường khác nhau.
Bảng mapping là bản thiết kế của Normalizer: code chỉ làm đúng theo bảng này.

## 2. Ba định dạng đầu vào

Mỗi thông điệp là một envelope `{sample_id, source_format, payload}`. Normalizer đọc `source_format` để chọn bảng mapping.

| `source_format` | Đặc điểm | Việc Normalizer phải làm |
|---|---|---|
| `academic_flat_v1` | JSON phẳng, tên trường giống Canonical | Thêm `source_system`, điền `""` cho trường tùy chọn bị thiếu, kiểm tra dữ liệu |
| `academic_nested_v2` | JSON lồng nhiều cấp (`student`, `enrollment.course`) | Làm phẳng (flatten): lấy giá trị theo đường dẫn |
| `academic_localized_v1` | Tên trường tiếng Việt (`ma_sv`, `ma_hp`, `so_tin_chi`) | Đổi tên (rename) |

## 3. Bảng Data Mapping

| Key canonical | Bắt buộc | `academic_flat_v1` | `academic_nested_v2` | `academic_localized_v1` | Loại mapping |
|---|---|---|---|---|---|
| `message_id` | Có | `message_id` | `message_id` | `message_id` | Giữ nguyên |
| `source_system` | Có | – | – | – | Hằng số `"Academic"` |
| `student_id` | Có | `student_id` | `student.id` | `ma_sv` | Rename / Flatten |
| `student_name` | Không | `student_name` | `student.name` | `ho_ten` | Rename / Flatten, thiếu thì `""` |
| `student_email` | Không | `student_email` | `student.email` | `email_sv` | Rename / Flatten, thiếu thì `""` |
| `course_id` | Có | `course_id` | `enrollment.course.code` | `ma_hp` | Rename / Flatten |
| `credits` | Có | `credits` | `enrollment.course.credit_count` | `so_tin_chi` | Rename / Flatten |
| `registered_at` | Có | `registered_at` | `enrollment.registered_at` | `ngay_dang_ky` | Rename / Flatten |

Dấu chấm trong đường dẫn nghĩa là trường nằm lồng bên trong, ví dụ `enrollment.course.code` là `payload["enrollment"]["course"]["code"]`.

Các loại mapping dùng trong bảng:

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Rename | Cùng ý nghĩa, khác tên | `ma_sv` → `student_id` |
| Flatten | Lấy trường nằm sâu trong cấu trúc lồng | `enrollment.course.code` → `course_id` |
| Constant | Đích cần giá trị mà nguồn không có | `source_system = "Academic"` |
| Default | Trường tùy chọn bị thiếu thì gán giá trị mặc định | thiếu `ho_ten` → `student_name = ""` |

## 4. Quy tắc kiểm tra giá trị

| Key canonical | Kiểu | Quy tắc | Vi phạm thì |
|---|---|---|---|
| `message_id` | string | Không thiếu, không rỗng; giữ nguyên giá trị gốc | `ValueError` |
| `student_id` | string | Không thiếu, không rỗng; là chuỗi để giữ số 0 ở đầu | `ValueError` |
| `student_name`, `student_email` | string | Tùy chọn; thiếu hoặc `null` thì dùng `""`; có thì phải là chuỗi | `ValueError` nếu không phải chuỗi |
| `course_id` | string | Không thiếu, không rỗng | `ValueError` |
| `credits` | integer | Số nguyên > 0; **không** nhận `true/false`, chuỗi `"3"`, số thực `2.5` | `ValueError` |
| `registered_at` | string | Chuỗi ISO 8601 hợp lệ, ví dụ `2026-11-30T09:15:00+07:00` | `ValueError` |

Ghi chú:
- Normalizer **không tự đổi kiểu dữ liệu**. Ví dụ `so_tin_chi: "3"` bị từ chối, không được đổi thành `3`. Lý do: tự sửa dữ liệu sai sẽ che mất lỗi ở hệ thống nguồn.
- `true` bị từ chối riêng vì trong Python `bool` là lớp con của `int` (`True == 1`).
- Chuỗi được bỏ khoảng trắng thừa ở hai đầu.
- Ngoài ra, envelope thiếu `sample_id`, `source_format` hoặc `payload`, hoặc `source_format` không thuộc ba định dạng trên, cũng bị raise `ValueError`.
- Thông báo lỗi luôn có `sample_id` và đường dẫn trường gốc, ví dụ:
  `[SAMPLE-002] Thiếu trường bắt buộc 'enrollment.course.code' (-> course_id)`.

## 5. Ví dụ chuyển đổi

**Đầu vào `academic_nested_v2`** (`SAMPLE-002` trong `data/input_samples.json`):

```json
{
  "sample_id": "SAMPLE-002",
  "source_format": "academic_nested_v2",
  "payload": {
    "message_id": "MSG-2026-002",
    "student": {"id": "20260002", "name": "Tran Thi Binh", "email": "binh.tran@example.edu.vn"},
    "enrollment": {
      "course": {"code": "DBI202", "credit_count": 4},
      "registered_at": "2026-11-30T10:20:00+07:00"
    }
  }
}
```

**Đầu vào `academic_localized_v1`** (`SAMPLE-003`):

```json
{
  "sample_id": "SAMPLE-003",
  "source_format": "academic_localized_v1",
  "payload": {
    "message_id": "MSG-2026-003",
    "ma_sv": "20260003",
    "ho_ten": "Le Quoc Cuong",
    "email_sv": "cuong.le@example.edu.vn",
    "ma_hp": "NET203",
    "so_tin_chi": 3,
    "ngay_dang_ky": "2026-11-30T13:45:00+07:00"
  }
}
```

**Đầu ra (Canonical Data Model)**: hai định dạng khác nhau cho ra cùng một cấu trúc 8 key:

```json
{
  "message_id": "MSG-2026-002",
  "source_system": "Academic",
  "student_id": "20260002",
  "student_name": "Tran Thi Binh",
  "student_email": "binh.tran@example.edu.vn",
  "course_id": "DBI202",
  "credits": 4,
  "registered_at": "2026-11-30T10:20:00+07:00"
}
```

```json
{
  "message_id": "MSG-2026-003",
  "source_system": "Academic",
  "student_id": "20260003",
  "student_name": "Le Quoc Cuong",
  "student_email": "cuong.le@example.edu.vn",
  "course_id": "NET203",
  "credits": 3,
  "registered_at": "2026-11-30T13:45:00+07:00"
}
```

## 6. Bảng mapping trong code

Trong `src/normalizer.py`, bảng ở mục 3 được viết thẳng thành dữ liệu Python, biến `FIELD_MAPPINGS`:

```python
FIELD_MAPPINGS = {
    "academic_flat_v1":      {"student_id": "student_id", "course_id": "course_id", ...},
    "academic_nested_v2":    {"student_id": "student.id", "course_id": "enrollment.course.code", ...},
    "academic_localized_v1": {"student_id": "ma_sv",      "course_id": "ma_hp", ...},
}
```

Vì vậy bảng trong tài liệu và code luôn khớp nhau. Thêm một định dạng mới chỉ cần (sau khi cả nhóm cập nhật `models_contract.md`) thêm một mục vào `FIELD_MAPPINGS`; Enricher, Filter và pipeline không phải sửa.
