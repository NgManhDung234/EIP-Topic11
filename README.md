# Chủ đề 11 – EIP Integration Adapter

## Mục tiêu
Nhận ba cấu trúc thông điệp Academic, chuẩn hóa về Canonical Data Model, bổ sung đơn giá/học phí, lọc trường và tạo thông điệp gửi Finance.

## Cấu trúc
```text
eip_topic11_scaffold/
├── data/
│   ├── input_samples.json
│   └── course_prices.json
├── src/
│   ├── __init__.py
│   ├── normalizer.py
│   ├── enricher_filter.py
│   └── main.py
├── models_contract.md
└── README.md
```

## Chạy dự án
Yêu cầu Python 3.10 trở lên. Không cần cài thư viện ngoài.
Sau khi hoàn thành các hàm TODO, chạy từ thư mục gốc:
```bash
python -m src.main
```

## Phân công
- TV1: `src/normalizer.py` – chỉ triển khai `normalize_message()`.
- TV2: `src/enricher_filter.py` – triển khai `enrich_message()` và `filter_for_finance()`.
- TV3: `src/main.py` – triển khai đọc file, điều phối và chạy pipeline.

Đây là bộ khung Contract-First; các hàm TODO hiện raise `NotImplementedError`, nên chưa chạy hoàn chỉnh cho đến khi các thành viên triển khai.

## Git workflow
- TV1: `feature/normalizer`
- TV2: `feature/enricher-filter`
- TV3: `feature/pipeline`
- Không tự ý đổi schema, key hoặc chữ ký hàm.
- Nếu cần thay đổi contract, cả nhóm thống nhất và cập nhật `models_contract.md` trước.
