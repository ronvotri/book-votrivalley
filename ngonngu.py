"""Giao diện Tiếng Việt / English: chữ được dịch lúc hiển thị, logic bên trong giữ tiếng Việt."""
import re

LANG = ['vi']

EN = {
    '• Xuất và nhập MOBI': '• MOBI export and import', '• Nút VotriValley Apps ở góc phải trên': '• VotriValley Apps button in the top right corner', '• Mèo mới cho DownPic và RemoveAD': '• New cats for DownPic and RemoveAD', '• RemoveAD và DownPic có bản web, dùng được trên iPhone': '• RemoveAD and DownPic now have web versions that work on iPhone', '• Bấm “Tải về” là tải luôn file': '• “Download” now fetches the file directly', '• RemoveAD và DownPic đã có app Android': '• RemoveAD and DownPic now have Android apps', '• UI UX trực quan hơn, đồng bộ giao diện VotriValley Apps.': '• A clearer UI/UX, with a consistent VotriValley Apps look.', '• Nút tròn VotriValley Apps': '• Round VotriValley Apps button', '• Icon mới': '• New icon',
    '• Chia tập thông minh: gợi ý số tập mỗi file cho truyện dài': '• Smart split: suggests volumes per file for long series',
    '• Xuất AZW3: app tự cài Calibre giúp bạn': '• AZW3 export: the app installs Calibre for you',
    '• Bản đầu tiên: chuyển ảnh, PDF, CBZ thành truyện': '• First release: turn images, PDF and CBZ into comics',
    '• Ghép nhiều tập, đổi bìa, chia phần theo tập': '• Merge volumes, change covers, parts by volume',
    '• Giao diện Tiếng Việt / English': '• Vietnamese / English interface',
    # chung
    'Sẵn sàng': 'Ready', 'Đang chuẩn bị...': 'Preparing...', 'Xong rồi!': 'All done!', 'Có lỗi': 'Error',
    'Nơi lưu kết quả': 'Save to', 'Định dạng đầu ra': 'Output format', 'Mở thư mục kết quả': 'Open result folder',
    'Đổi thư mục': 'Change folder', 'Thêm file': 'Add files', 'Thêm thư mục': 'Add folder', 'Lên': 'Up',
    'Xuống': 'Down', 'Bỏ': 'Remove', 'Xóa hết': 'Clear', 'Bỏ chọn': 'Unset', 'Chọn file': 'Choose file',
    'Đã lưu:': 'Saved:', 'Lưu ý:': 'Notes:', 'Chọn ảnh': 'Choose image', 'Chọn ảnh bìa': 'Choose cover',
    'Chép số tài khoản': 'Copy account number', 'Đã chép số tài khoản': 'Account number copied',
    '💜 Ủng hộ dự án': '💜 Support this project', 'Ủng hộ dự án': 'Support this project',
    '💜 ỦNG HỘ CÁC DỰ ÁN CỦA MÌNH': '💜 SUPPORT MY PROJECTS',
    'Mọi dự án mình làm vẫn sẽ miễn phí.\n\nNhưng nếu bạn thích những gì mình đang làm và muốn giúp mình '
    'có thêm thời gian để phát triển, sửa lỗi và làm thêm nhiều dự án mới, bạn có thể ủng hộ tại:':
        'All my projects stay free.\n\nIf you like what I am doing and want to help me find more time to build, '
        'fix bugs and start new projects, you can support me here:',
    'Đọc liền từ đầu đến cuối': 'One continuous book', 'Chia phần theo tập (mục lục)': 'Parts by volume (contents)',
    'Mỗi tập một file riêng': 'One file per volume', 'Ảnh bìa': 'Cover image', 'Bìa': 'Cover',
    'Chèn bìa mới': 'Insert a new cover', 'Mục lục': 'Contents',
    'AZW3 / MOBI cần cài Calibre (miễn phí, tại calibre-ebook.com).': 'AZW3 / MOBI needs Calibre (free, calibre-ebook.com).',
    'Xuất PDF / AZW3 / MOBI cần cài Calibre (miễn phí, tại calibre-ebook.com).': 'PDF / AZW3 / MOBI export needs Calibre (free, calibre-ebook.com).',
    # Comics
    'Chia tập thông minh': 'Smart split',
    'Thêm thư mục có nhiều tập để xem gợi ý chia.': 'Add a folder with several volumes to see a suggestion.',
    'Chia nhỏ giúp máy đọc sách mở và lật trang nhanh hơn.': 'Smaller files open and turn pages faster on e-readers.',
    'Đang ước dung lượng...': 'Estimating size...',
    'Số tập mỗi file': 'Volumes per file', 'Dùng gợi ý': 'Use suggestion',
    'Phần quá lớn, máy đọc có thể không mở được. Hãy giảm số tập.':
        'A part is too large; readers may fail to open it. Use fewer volumes.',
    'Đang cài Calibre': 'Installing Calibre',
    'Đang tải và cài Calibre, đừng đóng app...': 'Downloading and installing Calibre, keep the app open...',
    'AZW3 / MOBI cần Calibre (phần mềm miễn phí).': 'AZW3 / MOBI needs Calibre (free software).',
    'Cài ngay bây giờ? Mất vài phút, cần có mạng, Windows có thể hỏi xác nhận.':
        'Install it now? It takes a few minutes, needs internet, and Windows may ask you to confirm.',
    'Chưa cài được Calibre. Mở trang tải về để tự cài?': 'Calibre was not installed. Open the download page to install it yourself?',
    'Chuyển truyện': 'Convert', 'Ghép truyện': 'Merge', 'Trang truyện': 'Comic pages', 'Tên truyện': 'Title',
    'Chưa có trang nào': 'No pages yet', 'Chất lượng': 'Quality', 'Xem thử': 'Preview',
    'Giữ nét (nên dùng)': 'Keep sharp (recommended)', 'Thu nhỏ cho nhẹ': 'Smaller file',
    'Giữ nguyên ảnh gốc, chỉ thu lại ảnh quá lớn.': 'Keeps original images; only very large ones are resized.',
    'Thu ảnh cho vừa màn 7 inch. Chỉ nhẹ đi khi ảnh gốc lớn.': 'Fits a 7-inch screen. Only helps when originals are large.',
    '▸  Tùy chỉnh thêm': '▸  More options', '▾  Tùy chỉnh thêm': '▾  More options',
    'Chuyển trắng đen': 'Black and white', 'Cắt viền trắng': 'Trim margins', 'Tách trang đôi': 'Split double pages',
    'Đọc phải → trái (manga)': 'Right to left (manga)', 'Cắt trang dài (webtoon)': 'Cut long strips (webtoon)',
    'Bìa: trang đầu': 'Cover: first page', 'Chưa chọn ảnh': 'No image chosen', 'Các tập cần ghép': 'Volumes to merge',
    'Lấy bìa của một tập': "Use a volume's cover", 'Bỏ bìa các tập, dùng bìa mới': 'Drop volume covers, use new one',
    'Ghép giữ nguyên ảnh trang. Muốn nén thêm, đưa file đã ghép qua tab Chuyển truyện.':
        'Merging keeps page images as they are. To compress more, run the result through Convert.',
    '▶  Tạo truyện': '▶  Make comic', '▶  Ghép truyện': '▶  Merge comics', 'Ảnh, PDF, CBZ, EPUB': 'Images, PDF, CBZ, EPUB',
    'Thêm ảnh trước đã.': 'Add some pages first.', 'Không tìm thấy trang truyện nào.': 'No comic pages found.',
    'Không mở được, đã bỏ qua:': 'Could not open, skipped:', 'Trước': 'Before', 'Sau': 'After',
    'Ảnh gốc đã được nén sẵn nên khó nhẹ thêm mà vẫn giữ chữ rõ.':
        'The originals are already compressed, so they cannot shrink much and stay readable.',
    'Chưa có ảnh nào.': 'No images yet.', 'Chưa chọn định dạng đầu ra.': 'Choose an output format.',
    'Thêm ít nhất 2 tập để ghép.': 'Add at least 2 volumes to merge.', 'Chưa chọn ảnh bìa mới.': 'Choose a new cover image.',
    'Không đọc được ảnh để xem thử.': 'No readable image to preview.',
    # Books
    'Chuyển sách': 'Convert', 'Ghép sách': 'Merge', 'Sách scan': 'Scanned book', 'Chưa chọn sách': 'No book chosen',
    'Thư mục ảnh': 'Image folder', 'Văn bản (.txt)': 'Text (.txt)', 'Bìa sách': 'Book cover', 'Thay bìa': 'Change cover',
    'Giữ bìa gốc': 'Keep original cover', 'Làm sạch chữ': 'Clean up text', 'Xóa watermark': 'Remove watermarks',
    'Sửa lỗi chính tả': 'Fix typos', 'Từ cần xóa / sửa': 'Words to remove / fix', 'Ngôn ngữ sách': 'Book language',
    'Tiếng Việt': 'Vietnamese', 'Tiếng Anh': 'English', 'Bắt đầu OCR': 'Start OCR', 'File cần ghép': 'Files to merge',
    'Tên file ghép': 'Merged name', 'Bìa của quyển': 'Cover of book', 'Bỏ bìa cũ, dùng bìa mới': 'Drop old covers, use new one',
    'JPG hoặc PNG': 'JPG or PNG', 'Lịch sử': 'History', 'Chưa có file nào.': 'No files yet.', 'Mở thư mục': 'Open folder',
    'Cài đặt': 'Settings', 'Thư mục lưu mặc định': 'Default save folder', 'Xóa lịch sử': 'Clear history',
    'Xóa danh sách lịch sử? (File đã tạo vẫn còn nguyên.)': 'Clear the history list? (Your files are kept.)',
    'Sách được xử lý ngay trên máy này, không gửi đi đâu.': 'Books are processed on this computer and sent nowhere.',
    'Link Discord sẽ được cập nhật trong bản sau.': 'The Discord link will come in a later version.',
    'Từ cần xóa hoặc sửa': 'Words to remove or fix', 'Lưu': 'Save',
    'Mỗi dòng một mục. Gõ chữ cần xóa, hoặc viết  sai=đúng  để thay.\nVí dụ:\nSách được chia sẻ bởi nhóm ABC\nĐăm phần=Đàm phán':
        'One item per line. Type text to remove, or  wrong=right  to replace.\nExample:\nShared by group ABC\nteh=the',
    '🆕 Có gì mới': "🆕 What's new", 'Đã hiểu': 'Got it',
    '• Đọc được sách tiếng Anh': '• Reads English books', '• Chữ cái đầu in to không còn bị mất hay sai': '• Large first letters are no longer lost',
    '• Thêm tùy chọn xóa watermark, sửa lỗi chính tả': '• New options: remove watermarks, fix typos',
    '• Sửa lỗi không chuyển được sách trên iPhone đời cũ': '• Fixed conversion on older iPhones',
    'Đang cập nhật': 'Updating', 'Đang xử lý sách. Hãy mở lại app sau để cập nhật.': 'A book is being processed. Reopen the app later to update.',
    'Hãy chọn sách và ít nhất một định dạng.': 'Choose a book and at least one format.',
    'Cần ít nhất 2 file (1 file nếu chỉ thay bìa) và một định dạng.': 'Add at least 2 files (1 to only change the cover) and one format.',
    'EPUB hoặc PDF': 'EPUB or PDF', 'Sách': 'Books', 'Đã ghép xong': 'Merge finished', 'Đầu sách': 'Front matter',
    'Hãy chọn ảnh bìa mới (JPG hoặc PNG).': 'Choose a new cover image (JPG or PNG).',
    'Cần ít nhất 2 file để ghép (1 file thì chỉ để thay bìa).': 'Add at least 2 files to merge (1 only to change the cover).',
    'EPUB này bị khóa DRM, không ghép được.': 'This EPUB is DRM-protected and cannot be merged.',
    'Không có nội dung nào để ghép.': 'Nothing to merge.',
    'Không đọc được ảnh bìa. Hãy chọn file JPG hoặc PNG.': 'Could not read the cover. Choose a JPG or PNG file.',
    'Không tìm thấy Tesseract. Hãy cài Tesseract-OCR trước.': 'Tesseract not found. Install Tesseract-OCR first.',
    'Chỉ hỗ trợ file .epub, .pdf hoặc thư mục ảnh.': 'Only .epub, .pdf or a folder of images is supported.',
    'Không tìm thấy ảnh trang nào (EPUB này có thể đã là dạng chữ).': 'No page images found (this EPUB may already be text).',
}

# câu có số hoặc tên file
PATTERNS = [(re.compile(a, re.S), b) for a, b in (
    (r'Xử lý ảnh (\d+/\d+)', r'Processing image \1'), (r'Ghép trang (\d+/\d+)', r'Merging page \1'),
    (r'Ghép PDF (\d+/\d+)', r'Merging PDF \1'), (r'Ghép (\d+/\d+): (.*)', r'Merging \1: \2'),
    (r'Đang tạo (\w+)\.\.\.', r'Creating \1...'), (r'Đang xuất (\w+)\.\.\.', r'Exporting \1...'),
    (r'Tách trang PDF (\d+/\d+)', r'Splitting PDF page \1'), (r'Nhận dạng (\d+/\d+) trang', r'Recognising page \1'),
    (r'(Chap .*|.+?) (Xử lý ảnh .*|Đang tạo .*)', None),
    (r'(\d+) trang · (\d+) tập', r'\1 pages · \2 volumes'), (r'(\d+) trang', r'\1 pages'),
    (r'(\d+) tập, (\d+) trang\. Ảnh gốc: (.*)', r'\1 volumes, \2 pages. Originals: \3'),
    (r'(\d+) trang\. Ảnh gốc: (.*)', r'\1 pages. Originals: \2'),
    (r'Đã ghép (\d+) tập, (\d+) trang\.', r'Merged \1 volumes, \2 pages.'), (r'Tập (\d+)', r'Volume \1'),
    (r'trang (\d+)', r'page \1'), (r'\.\.\. và (\d+) file nữa', r'... and \1 more files'),
    (r'Bỏ qua (\d+) ảnh hỏng:', r'Skipped \1 damaged images:'),
    (r'Ảnh gốc (.*) → sau khi nén khoảng (.*) \(ước tính\)', r'Original \1 → about \2 after (estimate)'),
    (r'Phần (\d+): tập ([\d-]+)  ·  khoảng (.*)', r'Part \1: vol \2  ·  about \3'),
    (r'Phần (\d+) \(tập ([\d-]+)\)', r'Part \1 (vol \2)'),
    (r'(\d+) tập, khoảng (.*)\. Gợi ý: (\d+) tập mỗi file\.', r'\1 volumes, about \2. Suggested: \3 per file.'),
    (r'(\d+) tập, khoảng (.*)\. Đủ nhỏ để gộp một file\.', r'\1 volumes, about \2. Small enough for one file.'),
    (r'(\d+) phần, (\d+) trang\. Ảnh gốc: (.*)', r'\1 parts, \2 pages. Originals: \3'),
    (r'(.*) \(ghép\)', r'\1 (merged)'), (r'Không đọc được: (.*)', r'Could not read: \1'),
    (r'Đã có bản mới (.*)\. Cập nhật ngay\? App sẽ tự khởi động lại\.', r'Version \1 is out. Update now? The app will restart.'),
    (r'Đã có bản mới (.*)\. Mở trang tải về\?', r'Version \1 is out. Open the download page?'),
    (r'Không cập nhật được: (.*)', r'Update failed: \1'), (r'Không hỗ trợ: (.*)', r'Not supported: \1'),
    (r'Không đọc được ảnh nào: (.*)', r'No readable image: \1'), (r'Không thấy trang ảnh nào trong (.*)\.', r'No pages found in \1.'),
    (r'(.*): không mở được file này\.', r'\1: cannot open this file.'),
    (r'(.*): chỉ có ảnh, không có chữ\. Hãy OCR trước\.', r'\1: images only, no text. Run OCR first.'),
    (r'(.*): (\d+) trang là ảnh nên không có trong TXT\. Hãy OCR trước\.', r'\1: \2 image pages are not in the TXT. Run OCR first.'),
    (r'(.*): chỉ ghép được CBZ, ZIP, PDF, EPUB, MOBI\.', r'\1: only CBZ, ZIP, PDF, EPUB, MOBI can be merged.'),
    (r'"(.*)" không có ảnh bìa\. Hãy chọn quyển khác\.', r'"\1" has no cover. Pick another book.'),
    (r'Calibre không xuất được (.*)', r'Calibre could not export \1'), (r'OCR lỗi ở trang (.*)', r'OCR failed on page \1'),
    (r'Trang ảnh (\d+) trùng với trang ảnh (\d+), đã bỏ\.', r'Image \1 duplicates image \2; removed.'),
    (r'Có thể thiếu trang in số (.*)\.', r'Printed page \1 may be missing.'),
)]


def t(s):
    """Dịch một chuỗi hiển thị; không biết thì giữ nguyên."""
    if LANG[0] != 'en' or not isinstance(s, str):
        return s
    core = s.strip()
    if not core:
        return s
    if core in EN:
        return s.replace(core, EN[core])
    if '\n' in s:
        return '\n'.join(t(x) for x in s.split('\n'))
    for pattern, repl in PATTERNS:
        m = pattern.fullmatch(core)
        if m:
            done = f'{m[1]} {t(m[2])}' if repl is None else m.expand(repl)
            return s.replace(core, done)
    return s


def widgets(ctk):
    """Các widget của customtkinter tự dịch chữ; giá trị trả về cho code vẫn là tiếng Việt."""
    def plain(base):
        class Widget(base):
            def __init__(self, *a, **k):
                if 'text' in k:
                    k['text'] = t(k['text'])
                super().__init__(*a, **k)

            def configure(self, *a, **k):
                if 'text' in k:
                    k['text'] = t(k['text'])
                super().configure(*a, **k)
        return Widget

    def choice(base):
        class Choice(base):
            def __init__(self, master, values, variable=None, command=None, **k):
                self._back = {t(v): v for v in values}
                self._var, self._then = variable, command
                super().__init__(master, values=list(self._back), command=self._picked, **k)
                if variable is not None:
                    self.set(variable.get())
                    variable.trace_add('write', lambda *_: self.set(variable.get()))

            def _picked(self, shown):
                value = self._back.get(shown, shown)
                if self._var is not None:
                    self._var.set(value)
                if self._then:
                    self._then(value)

            def set(self, value, *a, **k):
                super().set(t(value), *a, **k)

            def get(self):
                shown = super().get()
                return self._back.get(shown, shown)

            def configure(self, *a, **k):
                if 'values' in k:
                    self._back = {t(v): v for v in k['values']}
                    k['values'] = list(self._back)
                if 'command' in k:
                    self._then, k['command'] = k['command'], self._picked
                super().configure(*a, **k)
        return Choice

    class Kit:
        def __getattr__(self, name):
            return getattr(ctk, name)

    kit = Kit()
    for name in ('CTkLabel', 'CTkButton', 'CTkCheckBox'):
        setattr(kit, name, plain(getattr(ctk, name)))
    for name in ('CTkOptionMenu', 'CTkSegmentedButton'):
        setattr(kit, name, choice(getattr(ctk, name)))
    return kit


class Boxes:
    """messagebox / filedialog với chữ đã dịch."""
    def __init__(self, module):
        self.module = module

    def __getattr__(self, name):
        real = getattr(self.module, name)

        def call(*a, **k):
            if name.startswith(('show', 'ask')) and len(a) > 1:
                a = (a[0], t(a[1]), *a[2:])
            if 'filetypes' in k:
                k['filetypes'] = [(t(label), pattern) for label, pattern in k['filetypes']]
            return real(*a, **k)
        return call
