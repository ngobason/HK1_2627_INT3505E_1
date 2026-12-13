# Lab 2 – Python SDK

Đóng gói API Flask của Lab 1 thành SDK cài được bằng pip. SDK cung cấp `pricing()` trả về `dict`, gửi Bearer API key, retry HTTP 429/5xx với exponential backoff (1s, 2s), và báo `APIError` khi thất bại. Các lỗi 4xx khác không retry.

## Chạy thử

Khởi động API tại `week13/Lab1` (nếu chưa chạy):

```bash
python -m flask --app app run --port 5000
```

Tại `week13/Lab2`, cài SDK từ source:

```bash
python -m pip install .
```

Gọi API qua SDK:

```python
from uetshop_sdk import UetShopClient

client = UetShopClient(api_key="sk_test_demo", base="http://127.0.0.1:5000")
print(client.pricing())
```

Kết quả mong đợi: dict chứa `tiers` (free, pro, ent) và `v` (`2026-08-31`). Key chỉ là giá trị demo; Lab 1 chưa xác thực Bearer token phía server. SDK được cài local, không publish lên PyPI.

## Kiểm thử

```bash
python -m pip install pytest
python -m pytest -q tests/
```

Các test dùng HTTP response giả lập để kiểm tra wrapper, retry 429/503, không retry 401, hết lượt retry và định dạng key. `retries=3` là tối đa ba lần gửi (hai lần retry).
