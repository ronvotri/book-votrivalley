# Votri Valley Comics

Ghép ảnh, PDF, CBZ, EPUB thành ebook truyện tranh. Truyện được xử lý ngay trên máy bạn, không tải lên đâu.

- **Windows, Android:** tải ở mục [Releases](https://github.com/ronvotri/book-votrivalley/releases), bản có tên **Votri Valley Comics**.
- **Web:** https://ronvotri.github.io/book-votrivalley/comics/
- **Góp ý, báo lỗi:** https://discord.gg/z36Hb9775K

| | Windows | Web | Android |
|---|---|---|---|
| CBZ, EPUB, PDF | có | có | có |
| AZW3 (Kindle) | cần [Calibre](https://calibre-ebook.com) | không | không |

## Chạy từ mã nguồn (Windows)

    pip install -r requirements.txt
    python main.py

## Đóng gói và phát hành

Mã Comics nằm ở nhánh `comics` của repo Books. Đẩy một thẻ `comics-v*` (ví dụ `comics-v1.0`), GitHub Actions sẽ dựng file Windows và APK rồi tạo bản phát hành.
APK cần hai secret `KEYSTORE_BASE64` và `KEYSTORE_PASSWORD`. Bản web là thư mục `web/`; bản đăng nằm ở `web/comics/` trên nhánh `main` của Books.
