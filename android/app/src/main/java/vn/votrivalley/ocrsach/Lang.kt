package vn.votrivalley.ocrsach

/** Giao diện Tiếng Việt / English: chữ được dịch lúc hiển thị. */
object Lang {
    var english = false

    private val en = mapOf(
        "• Thêm giao diện Tiếng Việt / English" to "• New Vietnamese / English interface",
        "• Nút VotriValley Apps ở góc phải trên" to "• VotriValley Apps button in the top right corner",
        "• Mèo mới cho DownPic và RemoveAD" to "• New cats for DownPic and RemoveAD",
        "• RemoveAD và DownPic có bản web, dùng được trên iPhone" to "• RemoveAD and DownPic now have web versions that work on iPhone",
        "• Bấm “Tải về” là tải luôn file" to "• “Download” now fetches the file directly",
        "• Thêm VotriValley Reader vào bộ app" to "• VotriValley Reader joins the app set",
        "• RemoveAD và DownPic đã có app Android" to "• RemoveAD and DownPic now have Android apps",
        "• UI UX trực quan hơn, đồng bộ giao diện VotriValley Apps." to "• A clearer UI/UX, with a consistent VotriValley Apps look.",
        "• Icon mới" to "• New icon",
        "• Ghép sách: chia phần theo tập hoặc đọc liền" to "• Merge: split into parts by volume or read continuously",
        "• Đổi tên tab: Chuyển sách, Ghép sách" to "• Tabs renamed: Convert, Merge",
        "Chuyển sách" to "Convert", "Ghép sách" to "Merge", "Sách scan" to "Scanned book",
        "Chưa chọn sách" to "No book chosen", "Chọn file" to "Choose file", "Thư mục ảnh" to "Image folder",
        "File cần ghép" to "Files to merge", "Chưa có file. Thêm theo thứ tự muốn ghép." to "No files yet. Add them in order.",
        "Thêm file" to "Add files", "Xóa hết" to "Clear", "Cách ghép" to "Sections",
        "Chia phần theo tập (mục lục)" to "Parts by volume (contents)", "Đọc liền từ đầu đến cuối" to "One continuous book",
        "Nơi lưu kết quả" to "Save to", "Đổi thư mục" to "Change folder", "Bộ nhớ máy" to "Device storage",
        "Bìa sách (EPUB)" to "Book cover (EPUB)", "Bìa của quyển" to "Cover of book", "Chèn bìa mới" to "Insert a new cover",
        "Bỏ bìa cũ, dùng bìa mới" to "Drop old covers, use new one", "Thay bìa (JPG, PNG)" to "Change cover (JPG, PNG)",
        "Dùng bìa của quyển đã chọn" to "Using the chosen book's cover", "Chưa chọn ảnh bìa" to "No cover image chosen",
        "Giữ bìa gốc" to "Keep original cover", "Ngôn ngữ sách" to "Book language", "Tiếng Việt" to "Vietnamese",
        "Tiếng Anh" to "English", "Làm sạch chữ" to "Clean up text", "Xóa watermark" to "Remove watermarks",
        "Sửa lỗi chính tả" to "Fix typos", "Từ cần xóa / sửa" to "Words to remove / fix",
        "Định dạng đầu ra" to "Output format", "Văn bản (.txt)" to "Text (.txt)", "Sách điện tử (.epub)" to "E-book (.epub)",
        "Sẵn sàng" to "Ready", "▶  Bắt đầu OCR" to "▶  Start OCR", "▶  Ghép sách" to "▶  Merge",
        "Mở thư mục kết quả" to "Open result folder", "Lịch sử" to "History", "Cài đặt" to "Settings",
        "Đóng" to "Close", "Hủy" to "Cancel", "Lưu" to "Save", "Đã hiểu" to "Got it", "🆕 Có gì mới" to "🆕 What's new",
        "Để sau" to "Later", "Cập nhật" to "Update", "Tải về và cài ngay?" to "Download and install now?",
        "Đang tải bản mới..." to "Downloading the new version...", "Đang xử lý sách, hãy cập nhật sau." to "A book is being processed. Update later.",
        "Đã cập nhật." to "Updated.", "Chưa cài được. Nếu báo xung đột, hãy gỡ app rồi cài bản mới." to
            "Not installed. If there is a conflict, uninstall the app and install the new one.",
        "Link Discord sẽ được cập nhật trong bản sau." to "The Discord link will come in a later version.",
        "Từ cần xóa hoặc sửa" to "Words to remove or fix",
        "Mỗi dòng một mục. Gõ chữ cần xóa, hoặc viết sai=đúng để thay." to "One item per line. Type text to remove, or wrong=right to replace.",
        "Sách được chia sẻ bởi nhóm ABC\nĐăm phần=Đàm phán" to "Shared by group ABC\nteh=the",
        "💜 Ủng hộ các dự án của mình" to "💜 Support my projects", "Chép số tài khoản" to "Copy account number",
        "Số tài khoản" to "Account number", "Đã chép số tài khoản." to "Account number copied.",
        "Hãy chọn ít nhất một định dạng." to "Choose at least one format.", "Hãy chọn sách trước." to "Choose a book first.",
        "Cần ít nhất 2 file để ghép (1 file nếu chỉ thay bìa)." to "Add at least 2 files (1 to only change the cover).",
        "Hãy chọn ảnh bìa mới." to "Choose a new cover image.", "Đang ghép" to "Merging", "Đang nhận dạng" to "Recognising",
        "Định dạng đã chọn không xuất được (ghép từ PDF chỉ ra EPUB)." to "The chosen format cannot be made (merging PDF gives EPUB only).",
        "Hãy mở ứng dụng Tệp để xem thư mục kết quả." to "Open the Files app to see the result folder.",
        "Chưa có file nào." to "No files yet.", "Xóa lịch sử" to "Clear history", "Lưu vào Downloads" to "Save to Downloads",
        "Không chép được dữ liệu nhận dạng." to "Could not copy the recognition data.",
        "Không khởi tạo được OCR." to "Could not start OCR.", "Thư mục không có ảnh." to "The folder has no images.",
        "EPUB này không có ảnh trang (có thể đã là sách chữ)." to "This EPUB has no page images (it may already be text).",
        "Không đọc được ảnh bìa. Hãy chọn JPG hoặc PNG." to "Could not read the cover. Choose a JPG or PNG.",
        "Quyển đã chọn không có ảnh bìa." to "The chosen book has no cover.",
    )

    // câu có số hoặc tên file
    private val patterns = listOf(
        Regex("Quyển (\\d+)") to "Book $1", Regex("Đã có bản mới (.+)") to "Version $1 is out",
        Regex("(.+) (\\d+/\\d+)\\. Giữ app đang mở\\.") to null, Regex("(.+)\\.\\.\\.") to null,
        Regex("Xong rồi! Đã lưu (\\d+) file\\.") to "All done! Saved $1 file(s).",
        Regex("Lỗi: (.*)") to null, Regex("Không cập nhật được: (.*)") to "Update failed: $1",
        Regex("Không đọc được ảnh (.+)") to "Could not read image $1", Regex("Không hỗ trợ: (.+)") to "Not supported: $1",
        Regex("EPUB thiếu file (.+)") to "EPUB is missing $1",
        Regex("(.+) bị khóa DRM, không ghép được\\.") to "$1 is DRM-protected and cannot be merged.",
        Regex("Không tạo được file (.+)\\. Hãy đổi thư mục lưu\\.") to "Could not create $1. Choose another folder.",
    )

    fun t(value: String): String {
        if (!english) return value
        en[value]?.let { return it }
        for ((pattern, to) in patterns) {
            val m = pattern.matchEntire(value) ?: continue
            if (to != null) return pattern.replace(value, to)
            val first = m.groupValues[1]
            return when {
                value.startsWith("Lỗi: ") -> "Error: " + t(first)
                m.groupValues.size > 2 -> "${t(first)} ${m.groupValues[2]}. Keep the app open."
                else -> t(first) + "..."
            }
        }
        return value
    }
}

fun t(value: String) = Lang.t(value)

const val DONATE_EN = "All my projects stay free.\n\nIf you like what I am doing and want to help me find more time " +
    "to build, fix bugs and start new projects, you can support me here:"
