# Lab 2 – Chạy thử webhook

## Chạy demo

Yêu cầu Python 3.10 trở lên

Terminal 1 (PowerShell, tại thư mục Lab2):

```powershell
python receiver.py
```

Terminal 2 (Git Bash, tại thư mục Lab2):

```bash
python sender.py
```

Sender tự sinh event ID, ký HMAC-SHA256, gửi webhook, retry khi gặp lỗi tạm thời và gửi lại thêm một lần để kiểm tra chống trùng.

## Kết quả mong đợi

| Lần gửi | HTTP | Nghiệp vụ |
|---|---|---|
| 1 | 500 | Chưa cộng doanh thu |
| 2 (retry) | 200 | Cộng 150000 VND |
| 3 (redelivery cùng event ID) | 200 | Bỏ qua, doanh thu không đổi |

Khi cả ba lần gửi diễn ra đúng kịch bản, sender in `PASS: retry and deduplication`. Nếu chạy lại sender mà không khởi động lại receiver, tổng doanh thu sẽ tăng cho event mới nhưng vẫn không tăng khi nhận trùng.

## Kết quả kiểm thử

Receiver trả HTTP 500 ở lần đầu. Sender thực hiện retry
với cùng Event ID và nhận HTTP 200.

Khi sự kiện được gửi lại, receiver bỏ qua sự kiện trùng.
Doanh thu giữ nguyên 150.000 VND.

### Receiver

![Receiver](images/receiver.png)

### Sender

![Sender](images/sender.png)