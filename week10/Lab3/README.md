# Lab 3 – Monitoring với Prometheus và Grafana

## 1. Mục tiêu

Triển khai hệ thống Monitoring cho Flask API bằng Prometheus và Grafana.

- Xuất HTTP metrics bằng `prometheus_flask_exporter`.
- Sử dụng Prometheus để thu thập metrics.
- Xây dựng Grafana Dashboard theo phương pháp RED (Rate, Errors, Duration).
- Cấu hình Alert Rule theo dõi độ trễ p95.

## 2. Triển khai và kiểm thử

### 2.1. Flask API và Prometheus Metrics

Ứng dụng cung cấp các endpoint:

- `GET /health`
- `POST /orders`
- `GET /metrics`

Kiểm thử:

```bash
curl -i http://127.0.0.1:8002/health
curl -i -X POST http://127.0.0.1:8002/orders
curl http://127.0.0.1:8002/metrics
```

**Kết quả:** Flask API hoạt động, endpoint `/metrics` xuất dữ liệu Prometheus.

![Flask Metrics](images/flask-metrics.png)

### 2.2. Prometheus

Sử dụng Docker Compose để chạy Flask và Prometheus.

```bash
docker compose up -d --build
```

Prometheus thu thập metrics từ `http://app:8000/metrics` với chu kỳ 10 giây.

**Kết quả:** Target `flask-api` ở trạng thái UP.

![Prometheus Target](images/prometheus-target-up.png)

## 3. Grafana Dashboard – RED Metrics

Kết nối Grafana với Prometheus để theo dõi các chỉ số RED.

### 3.1. Request Rate

Đo số lượng HTTP request mỗi giây.

```promql
sum(rate(flask_http_request_total{job="flask-api"}[5m]))
```

![Request Rate](images/request_rate.png)

### 3.2. Error Rate

Đo tỷ lệ HTTP 5xx trên tổng số request.

**Kết quả:** Error Rate hiển thị 0% khi không ghi nhận lỗi HTTP 5xx.

![Error Rate](images/error_rate.png)

### 3.3. Duration p95

Đo độ trễ HTTP tại phân vị 95%.

```promql
1000 * histogram_quantile(
  0.95,
  sum by (le) (
    rate(flask_http_request_duration_seconds_bucket{job="flask-api"}[5m])
  )
)
```

**Kết quả:** p95 đo được khoảng 4,82 ms trong lần kiểm thử.

![Duration p95](images/duration_p95.png)

### 3.4. Duration p99

Đo độ trễ HTTP tại phân vị 99%.

```promql
1000 * histogram_quantile(
  0.99,
  sum by (le) (
    rate(flask_http_request_duration_seconds_bucket{job="flask-api"}[5m])
  )
)
```

**Kết quả:** p99 được hiển thị thành công trên Grafana.

![Duration p99](images/duration_p99.png)

## 4. Alert Rule – ApiP95High

Tạo file `rules/alert.yml` để cấu hình cảnh báo khi:

- Duration p95 vượt 1 giây.
- Điều kiện duy trì liên tục trong 5 phút.

Kiểm tra cấu hình bằng `promtool`.

**Kết quả:** Cấu hình hợp lệ, Prometheus nạp thành công rule `ApiP95High`. Trạng thái hiện tại là `Inactive` vì độ trễ chưa vượt ngưỡng. Chưa kiểm thử thực tế trạng thái Firing.

![Prometheus Alert Rule](images/prometheus-alert-rule.png)