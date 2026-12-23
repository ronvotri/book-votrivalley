# Votri Valley Books

**Tải app (Windows, Android):** https://github.com/ronvotri/book-votrivalley/releases/latest — **Bản web:** https://ronvotri.github.io/book-votrivalley/

App Windows chuyển sách scan (EPUB ảnh, PDF, thư mục ảnh) thành TXT / EPUB và ghép nhiều file EPUB, TXT, PDF.
OCR chạy ngay trên máy bằng [Tesseract](https://github.com/tesseract-ocr/tesseract), không gửi sách đi đâu.

## Tính năng
- Nhận dạng tiếng Việt, chia chương, bỏ số trang và tiêu đề đầu trang, tách chú thích.
- Bỏ trang chụp trùng, báo trang có thể bị thiếu.
- Giữ nguyên ảnh cho bìa và trang khó đọc.
- Ghép EPUB / TXT / PDF thành EPUB hoặc TXT; ghép PDF thành PDF.

## Chạy từ mã nguồn
1. Cài Python 3.11 và Tesseract (ví dụ `winget install UB-Mannheim.TesseractOCR`).
2. `pip install -r requirements.txt`
3. Tải [vie.traineddata](https://github.com/tesseract-ocr/tessdata_best/raw/main/vie.traineddata) vào thư mục `tessdata/`.
4. `python ocr_sach.py`

## Đóng gói thành .exe
```
pip install pyinstaller
pyinstaller --windowed --onedir --name "Votri Valley Books" --icon icon.ico --collect-all customtkinter --collect-all pypdfium2 --collect-all pypdfium2_raw --add-data "assets;assets" --hidden-import gui ocr_sach.py
```
Sau đó chép `icon.ico`, `tessdata/` và thư mục Tesseract (đặt tên `tesseract/`) vào cạnh file `.exe`.

## Giới hạn
Chữ OCR vẫn có thể sai dấu; khung chữ và sơ đồ trong sách có thể bị vỡ bố cục.

## Android
Mã nguồn ở `android/`. GitHub Actions (tab **Actions**) dựng file APK sau mỗi lần đẩy code; tải ở mục **Artifacts** của lượt chạy.
Bản Android dọn bố cục đơn giản hơn bản Windows, và không xuất PDF khi ghép.

## Hình ảnh
Logo Votri Valley và hình mèo trong `assets/` thuộc về chủ repo.

## Bản web
Mã ở `web/`, đăng tại https://ronvotri.github.io/book-votrivalley/ (nhánh `gh-pages`).
