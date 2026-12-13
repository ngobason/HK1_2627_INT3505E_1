# Lab 1 – Pricing và Usage API

## Mục tiêu


| Tier | Quota (calls) | USD/1.000 calls vượt quota |
|---|---:|---:|
| free | 10.000 | 0,50 |
| pro | 1.000.000 | 0,30 |
| ent | Không giới hạn | 0,10 |

Chi phí = `max(0, calls - quota) / 1000 * rate`, làm tròn 4 chữ số. Với quota `null` (ent), số calls tính phí bằng 0

Pricing dùng `X-Pricing-Version: 2026-08-31` và `Cache-Control: public, max-age=60`. Usage dùng `Cache-Control: no-store`. Khi đổi bảng giá, cập nhật `VERSION`; cache còn hạn có thể giữ bản cũ tối đa 60 giây.

## Chạy ứng dụng

Trong thư mục `week13/Lab1`:

```powershell
python -m pip install -r requirements.txt
python -m pytest -q tests/
python app.py
```

SQLite tự tạo `usage.db` với dữ liệu mẫu: c1 = 5.000, c2 = 15.000, c3 = 1.250.000 calls. Customer chưa có dữ liệu được tính 0 calls.

## Kiểm thử bằng Git Bash

```bash
curl -i http://127.0.0.1:5000/api/v1/pricing
curl -i 'http://127.0.0.1:5000/api/v1/usage/c1?tier=free'
curl -i 'http://127.0.0.1:5000/api/v1/usage/c2?tier=free'
curl -i 'http://127.0.0.1:5000/api/v1/usage/c3?tier=pro'
curl -i 'http://127.0.0.1:5000/api/v1/usage/c1?tier=invalid'
```

## Kết quả kiểm thử

Pytest: 3/3 test PASS.

### Pricing API

![Pricing API](images/pricing.png)

### Usage API

![Usage API](images/usage.png)