"""Chạy toàn bộ kịch bản demo/kiểm thử và lưu kết quả vào thư mục evidence/ (TV3).

    python scripts/collect_evidence.py            # cổng Finance mặc định 8765
    python scripts/collect_evidence.py --port 9000

Chạy lại bao nhiêu lần cũng được: thư mục evidence/ được xóa và tạo lại mỗi lần.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"
PY = sys.executable
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def run(title: str, cmd: list[str], out_file: str, env: dict[str, str]) -> int:
    """Chạy một lệnh, lưu lệnh + toàn bộ output (stdout và stderr xen kẽ) vào evidence/<out_file>."""
    shown = " ".join(["python"] + cmd[1:])
    print(f"-> {title}")
    done = subprocess.run(cmd, cwd=ROOT, env=env, text=True, encoding="utf-8",
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (EVIDENCE / out_file).write_text(
        f"# {title}\n# Lệnh: {shown}\n# Exit code: {done.returncode}\n\n{done.stdout}", encoding="utf-8")
    return done.returncode


def http(method: str, url: str, body: dict | None = None) -> tuple[int, str]:
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with OPENER.open(req, timeout=5) as resp:
            return resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8")


def wait_until_up(base: str) -> None:
    for _ in range(50):
        try:
            if http("GET", base + "/health")[0] == 200:
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("Finance mô phỏng không khởi động được")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    port = parser.parse_args().port
    base = f"http://127.0.0.1:{port}"

    if EVIDENCE.exists():
        shutil.rmtree(EVIDENCE)
    (EVIDENCE / "logs").mkdir(parents=True)
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "EIP_LOG_DIR": str(EVIDENCE / "logs")}

    # 1. Chạy offline (không cần Finance): 3 mẫu hợp lệ
    run("Kịch bản 1 - Ba mẫu hợp lệ, chạy không gửi Finance",
        [PY, "-m", "src.main", "--out", str(EVIDENCE / "finance_messages.json")],
        "01_offline_ba_mau_hop_le.txt", env)

    # 2. Bật Finance mô phỏng (tiến trình riêng), gửi qua HTTP
    finance = subprocess.Popen([PY, "-m", "src.finance_service", "--port", str(port)],
                               cwd=ROOT, env=env, text=True, encoding="utf-8",
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait_until_up(base)
        run("Kịch bản 2a - Ba mẫu hợp lệ gửi sang Finance qua HTTP",
            [PY, "-m", "src.main", "--finance-url", base], "02a_gui_finance_http.txt", env)
        run("Kịch bản 2b - Chạy lại lần 2: Finance báo trùng, không ghi hai lần",
            [PY, "-m", "src.main", "--finance-url", base], "02b_chay_lai_bao_trung.txt", env)
        status, body = http("GET", base + "/finance/tuition-charges")
        (EVIDENCE / "02c_so_ghi_nhan_cua_finance.txt").write_text(
            f"# Sổ ghi nhận của Finance sau kịch bản 2a và 2b\n# GET {base}/finance/tuition-charges\n"
            f"# HTTP {status}\n\n{json.dumps(json.loads(body), ensure_ascii=False, indent=2)}\n",
            encoding="utf-8")

        run("Kịch bản 3 - Dữ liệu lỗi: thiếu trường, sai kiểu, không có đơn giá, trùng ID",
            [PY, "-m", "src.main", "--input", "data/test_scenarios.json", "--finance-url", base],
            "03_du_lieu_loi.txt", env)

        # 4. Finance tự kiểm tra lại: gửi thẳng thông điệp sai hợp đồng, bỏ qua Adapter
        good = json.loads((EVIDENCE / "finance_messages.json").read_text(encoding="utf-8"))[0]
        good["message_id"] = "MSG-DEMO-REJECT"
        lines = ["# Kịch bản 4 - Gửi thẳng sang Finance những thông điệp sai hợp đồng (bỏ qua Adapter)",
                 f"# POST {base}/finance/tuition-charges", ""]
        cases = {
            "4a. tuition_amount sai (cộng thêm 1 đồng)":
                lambda m: m["payload"].update(tuition_amount=m["payload"]["tuition_amount"] + 1),
            "4b. lọt trường student_email vào payload":
                lambda m: m["payload"].update(student_email="an@example.edu.vn"),
            "4c. thiếu trường currency":
                lambda m: m["payload"].pop("currency"),
            "4d. event_type sai":
                lambda m: m.update(event_type="something.else"),
        }
        for name, mutate in cases.items():
            message = json.loads(json.dumps(good))
            mutate(message)
            status, body = http("POST", base + "/finance/tuition-charges", message)
            lines += [f"## {name}", f"HTTP {status}: {body}", ""]
        status, body = http("POST", base + "/finance/tuition-charges", good)
        lines += ["## 4e. Thông điệp đúng (đối chứng)", f"HTTP {status}: {body}", ""]
        (EVIDENCE / "04_finance_tu_choi_sai_hop_dong.txt").write_text("\n".join(lines), encoding="utf-8")
    finally:
        finance.terminate()
        finance.wait(timeout=10)

    # 5. Finance đã tắt: Adapter phải báo lỗi gửi, không bị treo hay văng lỗi
    run("Kịch bản 5 - Finance không chạy: Adapter ghi nhận lỗi gửi (lỗi tạm thời)",
        [PY, "-m", "src.main", "--finance-url", base, "--timeout", "2"],
        "05_finance_khong_chay.txt", env)

    # 6. Bộ kiểm thử tự động
    code = run("Kịch bản 6 - Bộ kiểm thử tự động (unittest)",
               [PY, "-m", "unittest", "discover", "-v"], "06_kiem_thu_tu_dong.txt",
               {**env, "EIP_LOG_DIR": str(EVIDENCE / "logs_unittest"), "EIP_LOG_CONSOLE": "0"})

    shutil.rmtree(EVIDENCE / "logs_unittest", ignore_errors=True)
    (EVIDENCE / "README.txt").write_text(
        f"Minh chứng sinh tự động bởi scripts/collect_evidence.py lúc "
        f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"Python {sys.version.split()[0]}\n\n"
        "01  Ba mẫu hợp lệ, chạy offline\n02a Gửi Finance qua HTTP\n02b Chạy lại: báo trùng\n"
        "02c Sổ ghi nhận của Finance\n03  Dữ liệu lỗi (thiếu trường, sai kiểu, không có đơn giá, trùng ID)\n"
        "04  Finance từ chối thông điệp sai hợp đồng\n05  Finance không chạy\n06  Kiểm thử tự động\n"
        "logs/adapter.log, logs/finance.log  Nhật ký xử lý của Adapter và Finance\n",
        encoding="utf-8")
    print(f"Xong. Xem thư mục {EVIDENCE}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
