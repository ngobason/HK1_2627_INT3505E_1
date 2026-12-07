# BTVN – Phân tích GitHub REST API

## 1. API được chọn

- Tên: GitHub REST API
- Base URL: `https://api.github.com`

## 2. Các API Design Patterns

| Pattern | Ví dụ | Phân tích |
|---|---|---|
| Standard methods | `GET /repos/{owner}/{repo}/issues`, `POST /repos/{owner}/{repo}/issues` | GET liệt kê, POST tạo issue. Các phương thức có ngữ nghĩa nhất quán. |
| Partial update | `PATCH /repos/{owner}/{repo}/issues/{issue_number}` với `{"title":"New title"}` | Cập nhật trường được gửi thay vì thay thế toàn bộ issue. |
| Filtering | `GET /repos/{owner}/{repo}/issues?state=open&labels=bug` | Lọc theo query parameters, không cần endpoint riêng cho từng bộ lọc. |
| Pagination | `GET /repos/{owner}/{repo}/issues?per_page=30&page=2` | Chia tập kết quả thành trang; header `Link` cung cấp liên kết tới các trang tiếp theo. |
| Cross references | Issue có trường `user.id`, `user.url` và thông tin người dùng nhúng | Liên kết issue với user, thuận tiện hiển thị; dữ liệu nhúng có thể làm tăng payload. |
| Nested resources | `GET /repos/{owner}/{repo}/issues/{issue_number}` | Issue được định danh trong ngữ cảnh repository. |
| Custom methods | `POST /repos/{owner}/{repo}/hooks/{hook_id}/deliveries/{delivery_id}/attempts` | Thực hiện gửi lại webhook, một hành vi nghiệp vụ thay vì sửa trực tiếp delivery cũ. API biểu diễn thao tác qua tài nguyên attempts. |
| Webhook (event-driven) | Repository webhook gửi sự kiện như `issues` hoặc `push` tới URL đăng ký | Server đẩy thông báo thay vì client liên tục polling. |
| Deduplication | `X-GitHub-Delivery` giữ nguyên khi redelivery | Receiver có thể lưu delivery ID để tránh xử lý lại cùng sự kiện. |
| Request retrial | Khi gặp rate limit, client xét `Retry-After` và `X-RateLimit-Reset`; nếu tiếp tục lỗi secondary rate limit thì tăng dần thời gian chờ | Tránh retry liên tục gây quá tải. |

## 3. Anti-pattern: Hierarchies quá sâu

Endpoint gửi lại webhook của GitHub:

```http
POST /repos/{owner}/{repo}/hooks/{hook_id}/deliveries/{delivery_id}/attempts
```

Endpoint này có nhiều cấp tài nguyên lồng nhau: repository → hook → delivery → attempts. Client phải biết nhiều định danh để gửi lại một delivery. Đường dẫn phân cấp sâu làm tăng phụ thuộc vào cấu trúc tài nguyên và độ phức tạp khi gọi API.

**Đề xuất:** Nếu delivery có định danh duy nhất toàn hệ thống, có thể cung cấp thêm endpoint ngắn:

```http
POST /webhook-deliveries/{delivery_id}:redeliver
```

Server vẫn phải kiểm tra quyền truy cập repository và webhook tương ứng. Đây là đề xuất thiết kế, không phải endpoint hiện có. Cấu trúc gốc có ưu điểm là xác định rõ phạm vi repository và webhook.
