# 🎆 Fireworks & New Year Wishes

Ứng dụng web **Pháo Hoa Bờ Sông & Đèn Trời Ước Nguyện Năm Mới** (FastAPI + HTML5 Canvas):

- **Pháo hoa 3 giai đoạn lấp lánh**: Dây cháy bay lên → Chớp sáng & bông cúc liễu rủ (`Chrysanthemum → Willow`) → Bông vệ tinh đa sắc & mưa kim tuyến 4 cánh (`✦`).
- **Phản chiếu mặt sông thời gian thực**: Cầu treo bờ sông + ánh đèn thành phố phản chiếu gợn sóng trên mặt nước.
- **Bắn pháo hoa tạo chữ**: Hỗ trợ tiếng Việt có dấu, 4 bảng màu (*Vàng Kim, Đa Sắc, Hồng Ngọc, Xanh Băng*).
- **Đèn trời & Sổ Ước Nguyện Năm Mới**: Gửi điều ước, thả đèn trời phát sáng bay lên bầu trời đêm.
- **Nhiều người dùng — mỗi người 1 View riêng**: Tạo link chia sẻ riêng `/v/<mã-của-bạn>` cho bạn bè cùng vào thả đèn trời.

## Chạy cục bộ (Localhost)

```bash
pip install -r requirements.txt
python server.py
```

Mở trình duyệt tại `http://127.0.0.1:8000`.

## Deploy lên Render.com

- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `uvicorn server:app --host 0.0.0.0 --port $PORT`
