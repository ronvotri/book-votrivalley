package vn.votrivalley.comics

/** Giao diện Tiếng Việt / English: chữ được dịch lúc hiển thị, logic giữ tiếng Việt. */
object Lang {
    var english = false

    private val words = mapOf(
        "Chuyển truyện" to "Convert", "Ghép truyện" to "Merge", "Trang truyện" to "Comic pages", "Thêm file" to "Add files",
        "Thêm thư mục" to "Add folder", "Xóa hết" to "Clear", "Bỏ file cuối" to "Remove last", "Đảo thứ tự" to "Reverse",
        "Chưa có trang nào" to "No pages yet", "Chia phần" to "Sections", "Đọc liền từ đầu đến cuối" to "One continuous book",
        "Chia phần theo tập (mục lục)" to "Parts by volume (contents)", "Mỗi tập một file riêng" to "One file per volume",
        "Tên truyện" to "Title", "Chất lượng" to "Quality", "Giữ nét (nên dùng)" to "Keep sharp (recommended)",
        "Thu nhỏ cho nhẹ" to "Smaller file", "Xem thử" to "Preview", "Trước" to "Before", "Sau" to "After",
        "Chuyển trắng đen" to "Black and white", "Cắt viền trắng" to "Trim margins", "Tách trang đôi" to "Split double pages",
        "Đọc phải → trái (manga)" to "Right to left (manga)", "Cắt trang dài (webtoon)" to "Cut long strips (webtoon)",
        "Bìa" to "Cover", "Chọn ảnh bìa" to "Choose cover", "Bìa: trang đầu" to "Cover: first page",
        "Các tập cần ghép (theo thứ tự)" to "Volumes to merge (in order)",
        "Chưa có tập nào. Thêm theo thứ tự muốn ghép." to "No volumes yet. Add them in merge order.",
        "Lấy bìa của một tập" to "Use a volume's cover", "Chèn bìa mới" to "Insert a new cover",
        "Bỏ bìa các tập, dùng bìa mới" to "Drop volume covers, use new one", "Chưa chọn ảnh bìa" to "No cover image chosen",
        "Nơi lưu kết quả" to "Save to", "Đổi thư mục" to "Change folder", "Định dạng đầu ra" to "Output format",
        "Sẵn sàng" to "Ready", "Mở thư mục kết quả" to "Open output folder", "▶  Tạo truyện" to "▶  Make comic",
        "▶  Ghép truyện" to "▶  Merge comics", "Đang đọc file..." to "Reading files...",
        "Không tìm thấy trang truyện nào." to "No comic pages found.", "Thêm ảnh trước đã." to "Add some pages first.",
        "Thêm ít nhất 2 tập để ghép." to "Add at least 2 volumes to merge.", "Chưa chọn ảnh bìa mới." to "Choose a new cover image.",
        "Chọn ít nhất một định dạng." to "Choose at least one format.", "Không đọc được ảnh nào." to "No readable image.",
        "Đóng" to "Close", "Đã hiểu" to "Got it", "Để sau" to "Later", "Cập nhật" to "Update",
        "Tải về và cài ngay?" to "Download and install now?", "Đang xử lý, hãy cập nhật sau." to "Busy, update later.",
        "Đang tải bản mới..." to "Downloading the new version...", "Đã cập nhật." to "Updated.",
        "Chưa cài được. Nếu báo xung đột, hãy gỡ app rồi cài bản mới." to
            "Could not install. If there is a conflict, uninstall the app and install the new one.",
        "Chép số tài khoản" to "Copy account number", "Đã chép số tài khoản." to "Account number copied.",
        "💜 Ủng hộ các dự án của mình" to "💜 Support my projects", "Bộ nhớ máy" to "Phone storage",
        "Hãy mở ứng dụng Tệp để xem thư mục kết quả." to "Open the Files app to see the output.",
        "🆕 Có gì mới" to "🆕 What's new", "• Bản đầu tiên: chuyển ảnh, PDF, CBZ thành truyện" to
            "• First release: turn images, PDF and CBZ into comics",
        "• Ghép nhiều tập, đổi bìa, chia phần theo tập" to "• Merge volumes, change covers, parts by volume",
        "• Giao diện Tiếng Việt / English" to "• Vietnamese / English interface",
        "• Nút VotriValley Apps ở góc phải trên" to "• VotriValley Apps button in the top right corner",
        "• Mèo mới cho DownPic và RemoveAD" to "• New cats for DownPic and RemoveAD",
        "• RemoveAD và DownPic có bản web, dùng được trên iPhone" to "• RemoveAD and DownPic now have web versions that work on iPhone",
        "• Bấm “Tải về” là tải luôn file" to "• “Download” now fetches the file directly",
        "• Thêm VotriValley Reader vào bộ app" to "• VotriValley Reader joins the app set",
        "• RemoveAD và DownPic đã có app Android" to "• RemoveAD and DownPic now have Android apps",
        "• UI UX trực quan hơn, đồng bộ giao diện VotriValley Apps." to "• A clearer UI/UX, with a consistent VotriValley Apps look.",
        "• Icon mới" to "• New icon",
        "Chia tập thông minh" to "Smart split", "• Chia tập thông minh: gợi ý số tập mỗi file cho truyện dài" to
            "• Smart split: suggests volumes per file for long series",
        "Chia nhỏ giúp máy đọc sách mở và lật trang nhanh hơn." to "Smaller files open and turn pages faster on e-readers.",
        "Số tập mỗi file" to "Volumes per file", "Dùng gợi ý" to "Use suggestion", "Đang ước dung lượng..." to "Estimating size...",
        "Thêm thư mục có nhiều tập để xem gợi ý chia." to "Add a folder with several volumes to see a suggestion.",
    )

    private val patterns = listOf<Pair<Regex, (MatchResult) -> String>>(
        Regex("^Phần (\\d+): tập ([\\d-]+) · khoảng (.+)$") to
            { m -> "Part ${m.groupValues[1]}: vol ${m.groupValues[2]} · about ${m.groupValues[3]}" },
        Regex("^Phần (\\d+) \\(tập ([\\d-]+)\\)$") to { m -> "Part ${m.groupValues[1]} (vol ${m.groupValues[2]})" },
        Regex("^(\\d+) tập, khoảng (.+)\\. Gợi ý: (\\d+) tập mỗi file\\.$") to
            { m -> "${m.groupValues[1]} volumes, about ${m.groupValues[2]}. Suggested: ${m.groupValues[3]} per file." },
        Regex("^(\\d+) tập, khoảng (.+)\\. Đủ nhỏ để gộp một file\\.$") to
            { m -> "${m.groupValues[1]} volumes, about ${m.groupValues[2]}. Small enough for one file." },
        Regex("^(\\d+) trang · (\\d+) tập$") to { m -> "${m.groupValues[1]} pages · ${m.groupValues[2]} volumes" },
        Regex("^Tập (\\d+)$") to { m -> "Volume ${m.groupValues[1]}" },
        Regex("^Đang xử lý (.+)\\. Giữ app đang mở\\.$") to { m -> "Processing ${m.groupValues[1]}. Keep the app open." },
        Regex("^Đang ghép (.+)\\. Giữ app đang mở\\.$") to { m -> "Merging ${m.groupValues[1]}. Keep the app open." },
        Regex("^Xong rồi! Đã lưu (\\d+) file\\.$") to { m -> "All done! Saved ${m.groupValues[1]} files." },
        Regex("^Ảnh gốc (.+) → sau khi nén khoảng (.+) \\(ước tính\\)$") to
            { m -> "Original ${m.groupValues[1]} → about ${m.groupValues[2]} after (estimate)" },
        Regex("^Bỏ qua: (.+)$") to { m -> "Skipped: ${m.groupValues[1]}" },
        Regex("^Đã có bản mới (.+)$") to { m -> "New version ${m.groupValues[1]}" },
        Regex("^Không cập nhật được: (.*)$") to { m -> "Update failed: ${m.groupValues[1]}" },
        Regex("^Lỗi: (.*)$") to { m -> "Error: " + t(m.groupValues[1]) },
    )

    fun t(value: String): String {
        if (!english) return value
        words[value]?.let { return it }
        for ((regex, to) in patterns) regex.find(value)?.let { return to(it) }
        return value
    }
}

fun t(value: String) = Lang.t(value)

const val DONATE_EN = "All my projects stay free.\n\nIf you like what I am doing and want to help me find more time to " +
    "build, fix bugs and start new projects, you can support me here:"
