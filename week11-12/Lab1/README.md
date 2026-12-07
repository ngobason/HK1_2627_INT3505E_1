# Lab 1 – Thiết kế webhook cho hệ thống thanh toán

## a. Payload sự kiện `payment.paid`

```json
{
  "id": "evt_001",
  "type": "payment.paid",
  "created_at": "2026-12-07T09:00:00Z",
  "data": {
    "payment_id": "pay_001",
    "merchant_id": "m_001",
    "order_id": "ord_001",
    "amount": 150000,
    "currency": "VND",
    "status": "paid"
  }
}
```

- `id`: định danh duy nhất của sự kiện, không đổi khi gửi lại.
- `type`, `created_at`: loại sự kiện và thời điểm phát sinh.
- `data`: giao dịch, merchant, đơn hàng, số tiền (đơn vị nhỏ nhất của tiền tệ), loại tiền và trạng thái.

Các sự kiện `payment.failed` và `payment.refunded` dùng cùng cấu trúc, thay loại sự kiện và trạng thái tương ứng.

## b. Xử lý lỗi và gửi trùng

Nếu merchant không phản hồi, timeout hoặc trả lỗi tạm thời (ví dụ HTTP 500), sender gửi lại cùng payload và event ID. Dùng exponential backoff (1 giây, 2 giây, 4 giây), thêm jitter và giới hạn số lần thử; tôn trọng `Retry-After` nếu có. Nếu hết lượt thử, ghi nhận thất bại để xử lý lại sau.

Khi merchant nhận cùng event ID nhiều lần, chỉ cập nhật nghiệp vụ một lần (ví dụ chỉ cộng doanh thu một lần). Những lần nhận lại hợp lệ trả HTTP 200 để sender ngừng retry.

## c. Xác thực và chống xử lý trùng

Header đề xuất:

```http
Content-Type: application/json
X-Webhook-Signature: sha256=<hmac_hex>
```

Sender tính HMAC-SHA256 trên raw request body bằng shared secret. Receiver tự tính lại và so sánh chữ ký bằng phép so sánh constant-time trước khi xử lý.

Receiver lưu event ID đã xử lý với ràng buộc duy nhất. Việc ghi nhận ID và cập nhật nghiệp vụ cần nằm trong cùng giao dịch database để tránh xử lý trùng hoặc đánh dấu thành công khi nghiệp vụ chưa hoàn tất. Event đã xử lý trả HTTP 200 mà không cập nhật lại.
