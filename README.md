# CODEGYM_internship-assistant-backend

Backend API for the Internship Q&A Assistant, built with FastAPI, TF-IDF, PostgreSQL, and an LLM API.

## Cấu trúc thư mục
- `app/`: Mã nguồn FastAPI, logic tìm kiếm TF-IDF và gọi LLM.
- `scripts/`: Script nạp sổ tay và chạy đo trên bộ câu hỏi chuẩn.
- `tests/`: Kiểm thử tự động.

## Cài đặt & chạy local (cập nhật chi tiết ở bản khung 23/12)
1. Sao chép `.env.example` thành `.env` và điền thông tin thật.
2. Cài thư viện và khởi chạy FastAPI server.

## Hợp đồng API `POST /ask`

- **URL Local:** `http://localhost:8000/ask`
- **Method:** `POST`
- **Content-Type:** `application/json` (UTF-8)

### 1. Request (Frontend gửi lên)
~~~json
{
  "question": "Thực tập sinh cần làm gì khi muốn xin nghỉ phép?",
  "request_id": "optional-client-request-id"
}
~~~
- `question` *(string, bắt buộc)*: Sau khi loại khoảng trắng không được rỗng (1–2000 ký tự).
- `request_id` *(string, tùy chọn)*: Mã truy vết lỗi; backend tự tạo nếu không gửi kèm.

### 2. Response thành công (`200 OK` — Có thông tin)
~~~json
{
  "status": "answered",
  "answer": "Theo sổ tay thực tập, ...",
  "sources": [
    {
      "chunk_id": "handbook-0012",
      "title": "Sổ tay thực tập",
      "page": 12,
      "score": 0.74
    }
  ],
  "request_id": "server-generated-or-client-id"
}
~~~

### 3. Response không tìm thấy thông tin (`200 OK` — `no_information`)
~~~json
{
  "status": "no_information",
  "answer": "Mình chưa tìm thấy thông tin này trong sổ tay thực tập hiện có.",
  "sources": [],
  "request_id": "server-generated-or-client-id"
}
~~~

### 4. Response lỗi (`422`, `500`, `503`)
- **`422 Unprocessable Entity`** *(câu hỏi rỗng / sai kiểu dữ liệu — mặc định FastAPI)*:
~~~json
{
  "detail": [
    {
      "loc": ["body", "question"],
      "msg": "Question must not be empty",
      "type": "value_error"
    }
  ]
}
~~~
- **`500 Internal Server Error`** *(lỗi hệ thống, không trả stack trace)*:
~~~json
{
  "detail": {
    "code": "INTERNAL_ERROR",
    "message": "Đã xảy ra lỗi hệ thống. Vui lòng thử lại."
  },
  "request_id": "server-generated-or-client-id"
}
~~~
- **`503 Service Unavailable`** *(dịch vụ LLM tạm thời lỗi)*:
~~~json
{
  "detail": {
    "code": "UPSTREAM_UNAVAILABLE",
    "message": "Dịch vụ trả lời hiện tạm thời không khả dụng."
  },
  "request_id": "server-generated-or-client-id"
}
~~~

## Bảo mật
Repo Public: tuyệt đối không commit `.env`, API key, nội dung sổ tay thực tập hoặc dữ liệu cá nhân.

## Hướng dẫn deploy (Sprint 1 — Bản khung)

### 1. Database (Render PostgreSQL)
- Tạo dịch vụ PostgreSQL trên Render (`internhub-qa-db`, database `internhub_qa`).
- Tạo bảng `chunks` với các cột: `chunk_id` (PK), `title`, `page`, `content`[cite: 8, 14].
- Kiểm tra kết nối/dữ liệu bằng pgAdmin qua **External Database URL** (bật SSL `Require`), không đưa chuỗi kết nối hay mật khẩu vào repo.

### 2. Backend (Render Web Service — FastAPI)
- Kết nối repo Backend, chọn nhánh `develop`.
- Cấu hình biến môi trường trên Render Dashboard (không commit file `.env`):
  - `DATABASE_URL`: dùng **Internal Database URL** của PostgreSQL trên Render.
  - `LLM_API_KEY`: cấu hình khi bật luồng gọi LLM (giai đoạn ghép thật)[cite: 12, 13].
- Lệnh khởi chạy tham khảo: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`.
- Kiểm tra sau deploy: mở `/docs` hoặc gọi `POST /ask` (câu hợp lệ trả `200`, câu rỗng trả `422`)[cite: 12, 13].

### 3. Frontend (Streamlit Community Cloud)
- Kết nối repo Frontend, chọn nhánh `develop`, main file `app.py`.
- Cấu hình Secrets:
  - `BACKEND_BASE_URL`: URL HTTPS của Backend trên Render.
- Kiểm tra sau deploy: mở link HTTPS trên trình duyệt/thiết bị khác, xác nhận mục thông tin kết nối trỏ đúng Backend và gửi thử câu hỏi[cite: 12, 15].