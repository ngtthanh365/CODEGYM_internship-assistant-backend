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

## Hợp đồng API Sprint 2: đánh giá và thống kê

### `POST /feedback` (nút Hữu ích / Chưa hữu ích)

- **Request:** `request_id` lấy từ response của `/ask`; `rating` là `"helpful"` hoặc `"not_helpful"`.
~~~json
{ "request_id": "server-generated-or-client-id", "rating": "helpful" }
~~~
- **`200 OK`:** `{ "status": "saved", "request_id": "..." }`
- **`409 Conflict`** (câu trả lời này đã được đánh giá, mỗi câu chỉ được đánh giá 1 lần):
~~~json
{
  "detail": { "code": "ALREADY_RATED", "message": "Câu trả lời này đã được đánh giá." },
  "request_id": "..."
}
~~~
- **`404 Not Found`** (không có câu trả lời tương ứng): `detail.code = "NOT_FOUND"`, cùng dạng với `409`.
- **`422`**: thiếu trường, `rating` sai giá trị hoặc `request_id` rỗng (`detail` là mảng, mặc định FastAPI).
- **`503`**: DB tạm lỗi (`UPSTREAM_UNAVAILABLE`, cùng dạng với `/ask`).

### `GET /stats` (trang thống kê)

Không có tham số. Khi chưa có dữ liệu: các số là `0`, `helpful_rate` là `0.0`, các danh sách là `[]` (không bao giờ là `null`).
~~~json
{
  "total_questions": 7,
  "answered_count": 5,
  "no_information_count": 2,
  "rated_count": 4,
  "helpful_count": 3,
  "not_helpful_count": 1,
  "helpful_rate": 0.75,
  "questions_by_day": [{ "date": "2026-12-31", "count": 7 }],
  "not_helpful_questions": [
    { "request_id": "...", "question": "...", "answer": "...", "created_at": "2026-12-31T03:00:00+00:00" }
  ],
  "unanswered_questions": [
    { "request_id": "...", "question": "...", "created_at": "2026-12-31T03:05:00+00:00" }
  ]
}
~~~

**Công thức:**
- `total_questions` = số lượt đã phản hồi = `answered_count` + `no_information_count` (không tính lượt `error`).
- `rated_count` = `helpful_count` + `not_helpful_count`.
- `helpful_rate` = `helpful_count / rated_count` (số từ 0 đến 1); bằng `0.0` khi `rated_count = 0`
  (Frontend hiện "Chưa có đánh giá" thay vì "0%").
- `unanswered_questions` = các lượt có `status = "no_information"`.
- `questions_by_day`: tính theo múi giờ `Asia/Ho_Chi_Minh`, sắp xếp ngày cũ → mới, tối đa 30 ngày gần nhất, chỉ gồm ngày có dữ liệu.
- Hai danh sách câu hỏi tối đa 20 mục mới nhất; `question` và `answer` cắt tối đa 300 ký tự.
- Giá trị lưu trong cột `rating` của DB: `1` = Hữu ích, `0` = Chưa hữu ích, `NULL` = chưa đánh giá.

## Ngưỡng điểm TF-IDF (`NCL-01-CN-003-CV-01`)

- **Ngưỡng áp dụng:** `0.10`
- **Lý do chọn:** Đo trên bộ 25 câu chuẩn (20 có đáp án / 5 ngoài sổ tay), `0.10` là mức cao nhất không từ chối nhầm câu có đáp án (`0/20`) và không lọc rớt đoạn đúng ở hạng 2–3 (từ `0.11` bắt đầu rớt đoạn đúng đạt `0.1031`, từ `0.12` bắt đầu từ chối nhầm câu có đáp án).

## Quy tắc "không có thông tin" (`no_information`)

### Mẫu response (`200 OK`)
~~~json
{
  "status": "no_information",
  "answer": "Mình chưa tìm thấy thông tin này trong sổ tay thực tập hiện có. Bạn nên hỏi trực tiếp mentor để được hỗ trợ.",
  "sources": [],
  "request_id": "server-generated-or-client-id"
}
~~~
`answer` luôn là một câu cố định kèm gợi ý hỏi mentor. Frontend và lệnh đo nên dựa vào trường `status`, không so khớp nội dung chữ.

### Khi nào trả `no_information`
1. **Điểm tìm kiếm quá thấp:** điểm TF-IDF cao nhất (top-1) `< 0.10` (`MIN_SCORE` trong `app/services/retrieval.py`). Trường hợp này **không gọi LLM**.
2. **Bảng `chunks` đang trống:** không có đoạn nào để tìm, cũng không gọi LLM.
3. **LLM từ chối:** có đoạn đạt ngưỡng nhưng nội dung không đủ trả lời, LLM trả từ khóa `KHONG_CO_THONG_TIN` (hoặc tự viết câu từ chối ngắn). Backend chuẩn hóa lại thành `no_information` và bỏ `sources` để không hiển thị nguồn sai.

Khi điểm top-1 `>= 0.10`, chỉ các đoạn có điểm `>= 0.10` (tối đa 3) được gửi cho LLM và hiển thị trong `sources`.
Câu trả lời một phần (có thông tin rồi mới nói phần còn thiếu) vẫn là `answered`.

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