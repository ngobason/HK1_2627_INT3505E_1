# Lab 3 – Analytics Middleware

Middleware Flask sử dụng `before_request` và `after_request` để đo thời gian xử lý, lưu customer ID, endpoint, HTTP status, latency (ms) và timestamp vào SQLite bằng SQLAlchemy.

## Chạy ứng dụng

```bash
python -m pip install -r requirements.txt
python -m pytest -q tests/
python app.py
```

## Kiểm thử bằng curl

Với database mới, chạy các lệnh sau trong Git Bash:

```bash
curl -i -H 'X-Customer-Id: c1' http://127.0.0.1:5000/api/v1/products
curl -i -H 'X-Customer-Id: c1' http://127.0.0.1:5000/api/v1/products
curl -i -H 'X-Customer-Id: c2' http://127.0.0.1:5000/api/v1/products
curl -i http://127.0.0.1:5000/api/v1/admin/metrics
```

Kết quả metrics mong đợi:

```json
{"today_calls":3,"api_mau_30d":2}
```

## Kết quả kiểm thử

- Pytest: 3/3 test PASS.
- Tổng số lượt gọi trong ngày: 3.
- Số khách hàng hoạt động trong 30 ngày: 2.

### Gọi API

![Products API](images/products.png)

### Analytics Metrics

![Analytics Metrics](images/metrics.png)
