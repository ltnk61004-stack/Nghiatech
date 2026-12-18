# NGHIATECH Attendance

Ứng dụng chấm công web/PWA dùng Flask + SQLite, có thể triển khai trên máy chủ để nhiều nhân viên truy cập.

## Tính năng
- Đăng nhập riêng cho quản trị viên và nhân viên.
- Quản lý tài khoản nhân viên, khóa/mở tài khoản.
- Đăng ký khuôn mặt và xác thực khuôn mặt khi chấm công (camera trình duyệt + face-api.js).
- Chấm công vào/ra, tự đánh dấu đi muộn theo giờ ca và số phút ân hạn.
- Dashboard tổng quan, lọc báo cáo và xuất Excel.
- Giao diện responsive theo phong cách xanh navy NGHIATECH.

## Chạy thử trên máy tính
Yêu cầu Python 3.10+.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Mở http://127.0.0.1:5000

Tài khoản quản trị khởi tạo:
- Username: `admin`
- Password: `Admin@12345`

Đổi mật khẩu mặc định ngay sau lần đăng nhập đầu tiên bằng mục **Đổi mật khẩu** trong thanh trên cùng. Đổi `SECRET_KEY` trước khi đưa lên mạng.

## Triển khai để cả công ty dùng
- Deploy lên máy chủ có HTTPS (camera trên điện thoại cần HTTPS).
- Đặt biến môi trường `SECRET_KEY` thành chuỗi ngẫu nhiên dài.
- Đặt `ADMIN_PASSWORD` thành mật khẩu mạnh trước lần chạy đầu tiên.
- Đặt múi giờ máy chủ `Asia/Ho_Chi_Minh`.
- Dùng PostgreSQL cho môi trường nhiều người dùng; đặt `DATABASE_URL` tương ứng.
- Sao lưu database định kỳ và giới hạn quyền truy cập quản trị.

## Lưu ý quan trọng
- Dữ liệu khuôn mặt là dữ liệu sinh trắc học nhạy cảm. Cần có sự đồng ý rõ ràng của nhân viên, thông báo mục đích/thời hạn lưu trữ, quy trình xóa dữ liệu và biện pháp bảo vệ phù hợp trước khi triển khai thực tế.
- Bản này lưu vector đặc trưng khuôn mặt trong database; không lưu ảnh camera. Cần kiểm thử ngưỡng nhận diện trong điều kiện ánh sáng/thực tế của nơi làm việc.
- Trình duyệt phải truy cập được CDN face-api.js và bộ model để tải mô hình.
- Cơ chế nhận diện phía trình duyệt không phải giải pháp chống giả mạo cấp cao; nên bổ sung kiểm tra sống (liveness) và kiểm thử bảo mật trước khi dùng cho chấm công có tranh chấp.
- Bảng lương Excel hiện tính lương ngày theo số ngày có chấm công; chưa tự xử lý ngày nghỉ hưởng lương, khấu trừ, tăng ca theo phút hoặc quy tắc thuế/BHXH. Các quy định này cần cấu hình theo chính sách công ty.
