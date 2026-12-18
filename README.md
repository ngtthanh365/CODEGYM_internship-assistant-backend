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
*(Cập nhật mẫu Request/Response chính thức sau task `NCL-01-CN-001-CV-01`)*

## Bảo mật
Repo Public: tuyệt đối không commit `.env`, API key, nội dung sổ tay thực tập hoặc dữ liệu cá nhân.