# Chủ đề 11 – Chuẩn hóa và chuyển đổi thông điệp bằng Enterprise Integration Patterns

Integration Adapter nhận ba cấu trúc thông điệp đăng ký học phần từ Academic, chuẩn hóa về Canonical Data Model (**Normalizer**), tra đơn giá và tính học phí (**Content Enricher**), loại các trường không cần thiết (**Content Filter**) rồi gửi sang Finance mô phỏng qua HTTP.

![Kiến trúc](docs/architecture.png)

## Yêu cầu
Python 3.10 trở lên. **Không cần cài thư viện ngoài.**

## Cấu trúc
```text
├── data/
│   ├── input_samples.json        3 mẫu hợp lệ (TV1)
│   ├── course_prices.json        nguồn dữ liệu phụ: đơn giá học phần (TV2)
│   ├── finance_output_sample.json  mẫu JSON gửi Finance (TV2)
│   └── test_scenarios.json       11 kịch bản kiểm thử, gồm 9 trường hợp lỗi (TV3)
├── src/
│   ├── normalizer.py             Normalizer (TV1)
│   ├── enricher_filter.py        Content Enricher + Content Filter (TV2)
│   ├── main.py                   Integration Adapter: điều phối pipeline (TV3)
│   ├── finance_service.py        Finance mô phỏng: đầu nhận HTTP (TV3)
│   ├── finance_client.py         gửi thông điệp sang Finance (TV3)
│   └── log_config.py             ghi log (TV3)
├── tests/test_pipeline.py        29 test tự động (TV3)
├── scripts/collect_evidence.py   chạy mọi kịch bản và lưu minh chứng (TV3)
├── docs/                         sơ đồ kiến trúc, sơ đồ tuần tự
├── evidence/                     kết quả chạy các kịch bản (sinh tự động)
├── models_contract.md            hợp đồng dữ liệu chung của nhóm
└── tv1_data_mapping.md           bảng Data Mapping (TV1)
```

## Chạy demo (chạy từ thư mục gốc của dự án)

**1. Chạy không cần Finance** (xem kết quả chuẩn hóa):
```bash
python -m src.main
```

**2. Chạy đầy đủ với Finance mô phỏng** – mở hai cửa sổ terminal:
```bash
# Terminal 1: bật Finance (hệ thống độc lập, lắng nghe cổng 8000)
python -m src.finance_service --port 8000

# Terminal 2: chạy Adapter, gửi kết quả sang Finance
python -m src.main --finance-url http://127.0.0.1:8000
```
Xem các khoản học phí Finance đã ghi nhận: mở `http://127.0.0.1:8000/finance/tuition-charges` trên trình duyệt.

**3. Chạy kịch bản lỗi** (thiếu trường, sai kiểu, không có đơn giá, trùng ID...):
```bash
python -m src.main --input data/test_scenarios.json --finance-url http://127.0.0.1:8000
```

**4. Kịch bản Finance không chạy**: tắt Terminal 1 (Ctrl+C) rồi chạy lại lệnh ở mục 2. Adapter ghi `DELIVERY_FAILED retryable=True` và không bị treo hay văng lỗi.

Tùy chọn của `src.main`: `--input`, `--prices`, `--finance-url`, `--timeout`, `--out <file>` (lưu thông điệp gửi Finance ra file).

## Kiểm thử và minh chứng
```bash
python -m unittest discover -v        # 29 test tự động
python scripts/collect_evidence.py    # chạy mọi kịch bản, lưu kết quả vào evidence/
```
`collect_evidence.py` tự bật và tắt Finance mô phỏng (cổng 8765, đổi bằng `--port`), có thể chạy lại nhiều lần.

Nhật ký xử lý: `logs/adapter.log` và `logs/finance.log` (tạo khi chạy; log không ghi tên hay email sinh viên).

## Phân công và Git workflow
- TV1: `src/normalizer.py`, `tv1_data_mapping.md` – nhánh `feature/normalizer`
- TV2: `src/enricher_filter.py`, `data/course_prices.json`, `data/finance_output_sample.json` – nhánh `feature/enricher-filter`
- TV3: tích hợp, Finance mô phỏng, log, kiểm thử, báo cáo – nhánh `feature/pipeline`
- Không tự ý đổi schema, key hoặc chữ ký hàm. Muốn đổi contract: cả nhóm thống nhất và cập nhật `models_contract.md` trước.
