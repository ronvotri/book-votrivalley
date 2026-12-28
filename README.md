# Votri Valley Comics

Ghép ảnh, PDF, CBZ, EPUB thành ebook truyện tranh. Truyện được xử lý ngay trên máy bạn, không tải lên đâu.

- **Windows, Android:** tải ở mục [Releases](https://github.com/ronvotri/comics-votrivalley/releases/latest).
- **Web:** https://ronvotri.github.io/comics-votrivalley/
- **Góp ý, báo lỗi:** https://discord.gg/z36Hb9775K

| | Windows | Web | Android |
|---|---|---|---|
| CBZ, EPUB, PDF | có | có | có |
| AZW3 (Kindle) | cần [Calibre](https://calibre-ebook.com) | không | không |

## Chạy từ mã nguồn (Windows)

    pip install -r requirements.txt
    python main.py

## Đóng gói và phát hành

Đẩy một thẻ `v*` (ví dụ `v1.0`), GitHub Actions sẽ dựng file Windows và APK rồi tạo bản phát hành.
APK cần hai secret `KEYSTORE_BASE64` và `KEYSTORE_PASSWORD`. Bản web là thư mục `web/`, đăng bằng nhánh `gh-pages`.
