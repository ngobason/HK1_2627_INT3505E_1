# BTVN 2 – Buổi 10: Bảo mật Social Network API

## 1. Mục tiêu

Theo bài tập Buổi 10, sử dụng mã từ **Buổi 6** (JWT Authentication + API bài viết), hoàn thiện **CRUD** và thêm **Flask-Talisman**, **Flask-Limiter**, **Input Validation**. Dùng `curl` chứng minh **4 lớp bảo vệ** hoạt động.

## 2. Các chức năng

| Method | Endpoint | Quyền | Kết quả |
|---|---|---|---|
| `POST` | `/auth/login` | Public | `200`, `400`, `401`, `429` |
| `POST` | `/auth/refresh` | JWT refresh hợp lệ | `200`, `401` |
| `GET` | `/posts` | `posts:read` | Danh sách bài được phép xem |
| `POST` | `/posts` | `posts:write` | Tạo bài viết, `201` |
| `GET` | `/posts/<uuid>` | `posts:read`, kiểm tra bài private | `200`, `400`, `403`, `404` |
| `PUT` | `/posts/<uuid>` | `posts:write`, tác giả hoặc admin | Thay thế nội dung + visibility |
| `PATCH` | `/posts/<uuid>` | `posts:write`, tác giả hoặc admin | Sửa một phần |
| `DELETE` | `/posts/<uuid>` | `posts:write`, tác giả hoặc admin | Xóa bài, `204` |

Tài khoản demo (tất cả dùng mật khẩu từ biến môi trường `DEMO_PASSWORD`):

- `an@example.com`: `posts:read`, `posts:write`; tác giả bài công khai mẫu.
- `binh@example.com`: không có scope đọc/ghi; dùng thử lỗi `403`.
- `admin@example.com`: `posts:read`, `posts:write` và quyền admin.

## 3. Bốn lớp bảo vệ

1. **JWT Authentication + Authorization:** JWT HS256; access token hết hạn sau 15 phút; refresh token 30 ngày và dùng một lần; các endpoint `/posts` yêu cầu scope phù hợp và quyền trên bài private.
2. **Flask-Talisman:** mặc định ép HTTPS; cấu hình HSTS, `Content-Security-Policy: default-src 'none'`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff` và Referrer-Policy.
3. **Flask-Limiter:** tối đa `5/minute` cho login, `10/minute` cho tạo bài viết, mặc định `60/minute` cho các endpoint khác; khóa theo địa chỉ IP, vượt ngưỡng trả `429`.
4. **Input Validation:** chỉ chấp nhận JSON object chứa các trường được phép; `content` phải là chuỗi 1–500 ký tự (sau khi trim), `visibility` là `public`/`private`; UUID hợp lệ; lỗi trả `400`.


## 4. Cài đặt và chạy trên Windows

**Terminal 1 – PowerShell** (có thể dùng môi trường `.venv` đã kích hoạt):

```powershell
cd D:\Projects\HK1_2627_INT3505E_1\week10\BTVN2
python -m pip install -r requirements.txt

# Tạo một secret ngẫu nhiên đủ mạnh cho lần chạy này
$env:JWT_SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(48))"
$env:DEMO_PASSWORD = "local-demo-password"
$env:LOCAL_HTTP = "1"
$env:RATELIMIT_STORAGE_URI = "memory://"
python app.py
```

Giữ terminal chạy Flask, mặc định ở `http://127.0.0.1:5000`. Nếu cổng 5000 đang được ứng dụng khác dùng, cần dừng ứng dụng đó trước.

**Terminal 2 – Git Bash**, mở trong `week10/BTVN2`:

```bash
export DEMO_PASSWORD='local-demo-password'
bash smoke_test.sh
```

Kết quả mong đợi:

```text
PASS [JWT blocks missing token] HTTP 401
PASS [Talisman] CSP + X-Frame-Options
PASS [Input validation rejects empty content] HTTP 400
PASS [CREATE post] HTTP 201
PASS [READ post] HTTP 200
PASS [PATCH post] HTTP 200
PASS [PUT post] HTTP 200
PASS [DELETE post] HTTP 204
PASS [Scope denies posts read] HTTP 403
PASS [Flask-Limiter blocks 6th login request] HTTP 429
ALL CHECKS PASSED: JWT, Talisman, Limiter, input validation, CRUD, authorization.
```

**Kiểm thử tự động** (PowerShell hoặc Git Bash trong chính thư mục `BTVN2`):

```bash
python -m pytest -q
```

`test_app.py` kiểm thử JWT, replay refresh token, CRUD, scope/quyền tác giả, input validation, security headers, HSTS trên HTTPS và rate limits. Tests sử dụng secret/mật khẩu **giả dành riêng cho tiến trình test** và làm mới dữ liệu in-memory giữa mỗi test.


## 7. Kết quả

**Kiểm thử tự động:**
- Pytest: **32/32 test PASS**.

**Kiểm thử API bằng Git Bash + curl:**
- JWT Authentication: PASS.
- Flask-Talisman: PASS.
- Flask-Limiter: PASS.
- Input Validation: PASS.
- CRUD và Authorization: PASS.
- Tổng cộng: **20/20 kiểm tra PASS**.

![Kết quả kiểm thử bảo mật API bằng curl](images/smoke-test.png)
