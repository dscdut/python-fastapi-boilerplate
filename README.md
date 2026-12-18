# GDGoC DUT · FastAPI Boilerplate

Ví dụ CRUD User dùng FastAPI, Pydantic, SQLAlchemy Async và PostgreSQL.
Mỗi module chứa router, service, repository và schema. Các bảng ORM được định nghĩa tập trung.

## Chuẩn bị

Cần Docker Compose v2.20.2 trở lên. Chạy các lệnh từ thư mục gốc của dự án.

1. Nếu chưa có `.env`, sao chép `.env.example` thành `.env` (PowerShell dùng `Copy-Item .env.example .env`).
2. Đặt `POSTGRES_PASSWORD` trong `.env` trước khi khởi tạo volume PostgreSQL lần đầu.
3. Tạo `JWT_SECRET` bằng `uv run python -c "import secrets; print(secrets.token_hex(32))"` hoặc `openssl rand -hex 32`. Ghi kết quả vào `.env`.
4. Đặt `SEED_ADMIN_PASSWORD` riêng trong `.env` (12–128 ký tự). Không commit file này.

## CORS

Đặt `CORS_ORIGINS` trong `.env` dưới dạng mảng JSON rồi khởi động lại API.
Ví dụ `CORS_ORIGINS=["http://localhost:5173","https://app.example.com"]`.
Khai báo đúng giao thức, tên miền và cổng của frontend. Dùng `[]` nếu không cần truy cập khác origin.
API hỗ trợ Bearer token qua header `Authorization`. Khi triển khai, thay các địa chỉ local bằng origin thực tế.

## Chạy bằng Docker

**Dev** gồm API tự reload và PostgreSQL 17. API chờ database sẵn sàng rồi chạy migration
trước khi khởi động. Chạy seed để tạo admin và dữ liệu mẫu.

```sh
docker compose -f docker-compose.dev.yml up -d --build --wait
docker compose -f docker-compose.dev.yml run --rm -e SEED_ADMIN_PASSWORD api python -m src.db.seed
```

Dừng bằng `docker compose -f docker-compose.dev.yml stop`. Nếu chỉ sửa file SQL,
chạy `docker compose -f docker-compose.dev.yml exec api python -m src.db.migrations.runner`.

**Compose mặc định** chỉ chạy API, tắt reload. Cấu hình `POSTGRES_*` trong `.env` cho
PostgreSQL bên ngoài. Trên Docker Desktop, dùng `host.docker.internal` thay cho `127.0.0.1`
nếu PostgreSQL chạy trên máy host. Chạy migration riêng trước khi khởi động API.

```sh
docker compose build api
docker compose run --rm api python -m src.db.migrations.runner
docker compose up -d --wait
```

## Chạy API bằng uv trên máy

Chọn cách này khi muốn chạy Python trực tiếp. Dừng API Docker trước để giải phóng cổng 8000.

```sh
uv sync --locked
docker compose -f docker-compose.dev.yml up -d --wait db
uv run python -m src.db.migrations.runner
uv run python -m src.db.seed
uv run main.py
```

## Đăng nhập trên Swagger

1. Mở [Swagger UI](http://127.0.0.1:8000/docs), chọn **Authorize**.
2. Nhập `admin@gdgoc-dut.dev` vào `username` và giá trị `SEED_ADMIN_PASSWORD` vào `password`. Để trống client ID và client secret.
3. Chọn **Authorize**, đóng hộp thoại rồi gọi `GET /api/v1/auth/me`. Token JWT có hiệu lực 30 phút.

Chỉ admin được dùng `/api/v1/users`. Admin không thể xóa tài khoản admin hoặc sửa email của nó.
Đăng ký công khai qua `POST /api/v1/auth/register` với `name`, `email`, `password` (10–128 ký tự) luôn tạo member.
Member đăng nhập và xem hồ sơ của mình qua `/api/v1/auth/me`. Đăng nhập qua `POST /api/v1/auth/login` dùng form `username` và `password`.
Seed lại không đổi mật khẩu admin đã tạo. Hai user mẫu cũ không có mật khẩu và không thể đăng nhập.

PostgreSQL lắng nghe tại `127.0.0.1:55432`. Khi dùng PostgreSQL có sẵn, chỉnh các biến
`POSTGRES_*` để trỏ tới database phát triển riêng và bỏ qua bước Docker Compose.
Seed bỏ qua email đã tồn tại. Đổi mật khẩu trong `.env` không tự cập nhật mật khẩu
của database đã khởi tạo trong volume.

## Refresh token và đăng xuất

Login trả về `access_token`, `refresh_token` và `token_type`. Dùng access token trong
header `Authorization: Bearer ...`. Chỉ gửi refresh token trong JSON đến hai endpoint sau.

| Endpoint | Body | Kết quả |
| --- | --- | --- |
| POST `/api/v1/auth/refresh` | `{"refresh_token":"..."}` | Trả cặp token mới, thay cả hai token bên client |
| POST `/api/v1/auth/logout` | `{"refresh_token":"..."}` | Thu hồi quyền refresh của phiên, trả 204 |

Mỗi lần đăng nhập tạo một phiên riêng, mặc định hết hạn sau 7 ngày (`REFRESH_TOKEN_DAYS`).
PostgreSQL lưu hash của refresh token hiện hành trong `refresh_sessions`.
Mỗi refresh token chỉ dùng một lần. Client cần tránh gửi hai yêu cầu refresh cùng lúc.
Nếu phát hiện token cũ bị dùng lại, server thu hồi cả phiên đó. Logout không vô hiệu hóa
access token đã cấp trước hạn 30 phút. Client nên xóa cả hai token khi đăng xuất.

## Health check và giới hạn request

- `GET /health` kiểm tra tiến trình API. `GET /health/ready` thử truy vấn PostgreSQL với timeout 2 giây, trả 503 nếu lỗi. Docker dùng endpoint thứ hai.
- Các route Auth và Users dùng chung hạn mức theo IP trong từng cửa sổ 60 giây. Mặc định `RATE_LIMIT_PER_MINUTE=120`.
- Login, register và refresh còn có hạn mức riêng cho từng endpoint, mặc định `AUTH_LIMIT_PER_MINUTE=10`. Khi nhận 429, chờ số giây trong header `Retry-After`.
- Bộ đếm lưu trong RAM của từng worker, mất khi khởi động lại. Nếu chạy nhiều worker hoặc replica, cần bộ đếm dùng chung để áp hạn mức toàn hệ thống. Health check và Swagger không dùng hạn mức này.

## Transaction dùng chung

Import `Session` từ `src.infrastructure.database.session` làm tham số dependency cho route.
Các repository dùng cùng session trong request. Dùng `flush()` để lấy ID hoặc kiểm tra
ràng buộc, không tự commit tại repository. Dependency commit trước khi gửi response nếu
handler hoàn tất bình thường và rollback khi có exception. Trả trực tiếp `JSONResponse`
với mã lỗi vẫn là hoàn tất bình thường. Hãy raise exception nếu cần rollback.

## Thử CRUD

| Method | Path | Kết quả |
| --- | --- | --- |
| POST | `/api/v1/users` | Tạo user, trả 201 |
| GET | `/api/v1/users?offset=0&limit=20` | Danh sách theo ID tăng dần, tối đa 100 mỗi trang |
| GET | `/api/v1/users/{user_id}` | Chi tiết user |
| PATCH | `/api/v1/users/{user_id}` | Sửa tên hoặc email |
| DELETE | `/api/v1/users/{user_id}` | Xóa user, trả 204 |

Trong Swagger, chọn POST → Try it out, nhập JSON rồi nhấn Execute.

```json
{
  "name": "Minh",
    "email": "minh@example.com",
    "password": "replace-with-a-private-password"
}
```

Dùng `id` trả về để thử GET, PATCH với `{"name": "Minh Anh"}` và DELETE.
GET lại sau khi xóa sẽ trả 404. Email trùng trả 409. Dữ liệu không hợp lệ trả 422.

## Lần theo một request

[main.py](main.py) khởi chạy Uvicorn. [create_app()](src/app.py) đăng ký router và xử lý lỗi.

1. [router.py](src/modules/user/router.py) nhận POST. FastAPI dùng [UserCreate](src/modules/user/schemas.py) để kiểm tra JSON và gọi `get_user_service()` để cấp service cho request.
2. [session.py](src/infrastructure/database/session.py) mở session từ [engine](src/infrastructure/database/engine.py) dùng chung. Router truyền session vào repository rồi truyền repository vào service.
3. [service.py](src/modules/user/service.py) chuẩn hóa email thành chữ thường và tạo [User](src/infrastructure/database/models/user.py).
4. [repository.py](src/modules/user/repository.py) lưu user vào PostgreSQL. Ràng buộc unique của database ngăn hai request tạo cùng email.
5. FastAPI dùng `UserResponse` để trả về `id`, `name`, `email`, `role`. Dependency đóng session sau request.

## Migration SQL và seed

[runner.py](src/db/migrations/runner.py) đọc các file SQL theo số thứ tự.
[001_init.sql](src/db/migrations/001_init.sql) tạo bảng `users`,
[002_create_roles.sql](src/db/migrations/002_create_roles.sql) tạo bảng `roles`.
[003_user_auth.sql](src/db/migrations/003_user_auth.sql) thêm hai role, khóa ngoại và cột lưu mật khẩu đã hash.

1. Thêm file `NNN_mo_ta.sql` vào `src/db/migrations/`, ví dụ `003_create_products.sql`.
2. Viết SQL PostgreSQL, không đặt `BEGIN` hay `COMMIT` trong file. Runner tự quản lý transaction cho từng file.
3. Cập nhật model tương ứng trong `src/infrastructure/database/models/` và import vào [models/__init__.py](src/infrastructure/database/models/__init__.py).
4. Chạy `uv run python -m src.db.migrations.runner` rồi `uv run pytest -q`.

Bảng `_migrations` lưu phiên bản, checksum và thời điểm áp dụng. Nếu một file lỗi, runner
rollback riêng file đó và dừng. Các file đã chạy thành công sẽ được bỏ qua ở lần chạy sau.
Giữ nguyên tên, thứ tự và nội dung file đã áp dụng. Muốn sửa schema, hãy thêm file mới.

Đặt seed của từng bảng trong `src/db/seeds/` và gọi theo thứ tự cần thiết từ [src/db/seed.py](src/db/seed.py).

## Kiểm thử và dừng dịch vụ

Mỗi test tạo schema PostgreSQL riêng và rollback sau khi chạy. Tài khoản database phát triển cần quyền tạo schema.

```sh
uv run pytest -q
uv run ruff check
uv run ruff format --check
```

Dừng API chạy bằng uv với Ctrl+C. Dùng `docker compose -f docker-compose.dev.yml stop db` để dừng PostgreSQL và giữ dữ liệu.
