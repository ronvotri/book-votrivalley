// Giao diện Tiếng Việt / English: chữ được dịch lúc hiển thị, logic giữ tiếng Việt
const UI = localStorage.getItem('ui') === 'en' ? 'en' : 'vi';
const EN = {
  'Sách được xử lý ngay trong trình duyệt của bạn, không tải lên máy chủ nào.': 'Books are processed right in your browser and are never uploaded.',
  'Chuyển sách': 'Convert', 'Ghép sách': 'Merge', 'Sách scan': 'Scanned book', 'Chưa chọn sách': 'No book chosen',
  'Chọn file': 'Choose file', 'Chọn các ảnh': 'Choose images', 'File cần ghép (theo thứ tự)': 'Files to merge (in order)',
  'Thêm file': 'Add files', 'Xóa hết': 'Clear', 'Cách ghép': 'Sections', 'Chia phần theo tập (mục lục)': 'Parts by volume (contents)',
  'Đọc liền từ đầu đến cuối': 'One continuous book', 'Bìa sách (EPUB)': 'Book cover (EPUB)', 'Bìa của quyển': 'Cover of book',
  'Chèn bìa mới': 'Insert a new cover', 'Bỏ bìa cũ, dùng bìa mới': 'Drop old covers, use new one', 'Thay bìa (JPG, PNG)': 'Change cover (JPG, PNG)',
  'Giữ bìa gốc': 'Keep original cover', 'Chưa chọn ảnh bìa': 'No cover image chosen', 'Dùng bìa của quyển đã chọn': "Using the chosen book's cover",
  'Ngôn ngữ sách': 'Book language', 'Tiếng Việt': 'Vietnamese', 'Tiếng Anh': 'English', 'Làm sạch chữ': 'Clean up text',
  'Xóa watermark': 'Remove watermarks', 'Sửa lỗi chính tả': 'Fix typos', 'Từ cần xóa / sửa': 'Words to remove / fix',
  'Mỗi dòng một mục. Gõ chữ cần xóa, hoặc viết': 'One item per line. Type text to remove, or', 'sai=đúng': 'wrong=right',
  'để thay.': 'to replace.', 'Sách được chia sẻ bởi nhóm ABC\nĐăm phần=Đàm phán': 'Shared by group ABC\nteh=the',
  'Định dạng đầu ra': 'Output format', 'Văn bản (.txt)': 'Text (.txt)', 'Sách điện tử (.epub)': 'E-book (.epub)',
  'PDF (qua hộp thoại In)': 'PDF (through the Print dialog)', 'Sẵn sàng': 'Ready', '▶ Bắt đầu OCR': '▶ Start OCR', '▶ Ghép sách': '▶ Merge',
  '🆕 Có gì mới': "🆕 What's new", 'Đã hiểu': 'Got it', 'Đóng': 'Close', 'Chép số tài khoản': 'Copy account number', 'Đã chép': 'Copied',
  '💜 ỦNG HỘ CÁC DỰ ÁN CỦA MÌNH': '💜 SUPPORT MY PROJECTS', 'Mọi dự án mình làm vẫn sẽ miễn phí.': 'All my projects stay free.',
  'Nhưng nếu bạn thích những gì mình đang làm và muốn giúp mình có thêm thời gian để phát triển, sửa lỗi và làm thêm nhiều dự án mới, bạn có thể ủng hộ tại:':
    'If you like what I am doing and want to help me find more time to build, fix bugs and start new projects, you can support me here:',
  'Thêm giao diện Tiếng Việt / English': 'New Vietnamese / English interface',
  'Nút VotriValley Apps ở góc phải trên': 'VotriValley Apps button in the top right corner', 'Mèo mới cho DownPic và RemoveAD': 'New cats for DownPic and RemoveAD',
  'Thêm VotriValley Reader vào bộ app': 'VotriValley Reader joins the app set',
  'RemoveAD và DownPic có bản web, dùng được trên iPhone': 'RemoveAD and DownPic now have web versions that work on iPhone', 'Bấm “Tải về” là tải luôn file': '“Download” now fetches the file directly',
  'Icon mới': 'New icon',
  'Ghép sách: chia phần theo tập hoặc đọc liền': 'Merge: split into parts by volume or read continuously',
  'Đổi tên tab: Chuyển sách, Ghép sách': 'Tabs renamed: Convert, Merge',
  'Mã QR Vietcombank': 'Vietcombank QR code',
  'Hãy chọn ít nhất một định dạng.': 'Choose at least one format.', 'Hãy chọn sách trước.': 'Choose a book first.',
  'Cần ít nhất 2 file để ghép (1 file nếu chỉ thay bìa).': 'Add at least 2 files (1 to only change the cover).',
  'Hãy chọn ảnh bìa mới.': 'Choose a new cover image.', 'Đang tải bộ nhận dạng chữ...': 'Loading text recognition...',
  'Xong rồi! Bấm để tải về.': 'All done! Tap to download.', 'Lưu PDF (chọn "Lưu dưới dạng PDF")': 'Save PDF (choose "Save as PDF")',
  'Không tải được bộ đọc PDF, hãy kiểm tra mạng.': 'Could not load the PDF reader. Check your connection.',
  'EPUB này không có ảnh trang (có thể đã là sách chữ).': 'This EPUB has no page images (it may already be text).',
  'Quyển đã chọn không có ảnh bìa.': 'The chosen book has no cover.',
};
const PATTERNS = [
  [/^(\d+) ảnh$/, '$1 images'], [/^Đang nhận dạng (\d+\/\d+)\. Giữ trang này mở\.$/, 'Recognising $1. Keep this page open.'],
  [/^Tải (.+)$/, 'Download $1'], [/^Lỗi: (.+)$/s, (m, x) => 'Error: ' + t(x)], [/^EPUB thiếu file (.+)$/, 'EPUB is missing $1'],
];
function t(value) {
  if (UI !== 'en') return value;
  const core = value.trim().replace(/\s+/g, ' ');
  const known = EN[core] ?? EN[value];
  if (known !== undefined) return value.replace(value.trim(), () => known);
  for (const [re, to] of PATTERNS) if (re.test(core)) return core.replace(re, to);
  return value;
}
// dịch chữ có sẵn trong trang, gọi trước khi app chạy
function translatePage() {
  document.documentElement.lang = UI;
  if (UI !== 'en') return;
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node; (node = walker.nextNode());) {
    if (node.parentNode.nodeName !== 'SCRIPT' && node.textContent.trim()) node.textContent = t(node.textContent);
  }
  for (const el of document.querySelectorAll('[placeholder]')) el.placeholder = t(el.placeholder);
  for (const el of document.querySelectorAll('[alt]')) if (el.alt) el.alt = t(el.alt);
}
