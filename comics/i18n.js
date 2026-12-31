// Giao diện Tiếng Việt / English: chữ được dịch lúc hiển thị, logic giữ tiếng Việt
const UI = localStorage.getItem('ui') === 'en' ? 'en' : 'vi';
const EN = {
  '🆕 Có gì mới': "🆕 What's new", 'Đã hiểu': 'Got it',
  'Nút VotriValley Apps ở góc phải trên': 'VotriValley Apps button in the top right corner', 'Mèo mới cho DownPic và RemoveAD': 'New cats for DownPic and RemoveAD',
  'Thêm VotriValley Reader vào bộ app': 'VotriValley Reader joins the app set',
  'RemoveAD và DownPic có bản web, dùng được trên iPhone': 'RemoveAD and DownPic now have web versions that work on iPhone', 'Bấm “Tải về” là tải luôn file': '“Download” now fetches the file directly',
  'Icon mới': 'New icon', 'Chia tập thông minh': 'Smart split', 'Chia tập thông minh: gợi ý số tập mỗi file cho truyện dài': 'Smart split: suggests volumes per file for long series',
  'Chia nhỏ giúp máy đọc sách mở và lật trang nhanh hơn.': 'Smaller files open and turn pages faster on e-readers.',
  'Số tập mỗi file': 'Volumes per file', 'Dùng gợi ý': 'Use suggestion', 'Đang ước dung lượng...': 'Estimating size...',
  'Thêm thư mục có nhiều tập để xem gợi ý chia.': 'Add a folder with several volumes to see a suggestion.',
  'Bản đầu tiên: chuyển ảnh, PDF, CBZ thành truyện': 'First release: turn images, PDF and CBZ into comics',
  'Ghép nhiều tập, đổi bìa, chia phần theo tập': 'Merge volumes, change covers, parts by volume',
  'Giao diện Tiếng Việt / English': 'Vietnamese / English interface',
  'Truyện được xử lý ngay trong trình duyệt của bạn, không tải lên máy chủ nào.': 'Comics are processed right in your browser and are never uploaded.',
  'Chuyển truyện': 'Convert', 'Ghép truyện': 'Merge', 'Trang truyện': 'Comic pages', 'Thêm file': 'Add files',
  'Thêm thư mục': 'Add folder', 'Lên': 'Up', 'Xuống': 'Down', 'Bỏ': 'Remove', 'Xóa hết': 'Clear', 'Chưa có trang nào': 'No pages yet',
  'Chia phần': 'Sections', 'Đọc liền từ đầu đến cuối': 'One continuous book', 'Chia phần theo tập (mục lục)': 'Parts by volume (contents)',
  'Mỗi tập một file riêng': 'One file per volume', 'Tên truyện': 'Title', 'Chất lượng': 'Quality', 'Giữ nét (nên dùng)': 'Keep sharp (recommended)',
  'Thu nhỏ cho nhẹ': 'Smaller file', 'Xem thử': 'Preview', 'Trước': 'Before', 'Sau': 'After', 'Tùy chỉnh thêm': 'More options',
  'Chuyển trắng đen': 'Black and white', 'Cắt viền trắng': 'Trim margins', 'Tách trang đôi': 'Split double pages',
  'Đọc phải → trái (manga)': 'Right to left (manga)', 'Cắt trang dài (webtoon)': 'Cut long strips (webtoon)', 'Bìa': 'Cover',
  'Chọn ảnh bìa': 'Choose cover', 'Bìa: trang đầu': 'Cover: first page', 'Các tập cần ghép (theo thứ tự)': 'Volumes to merge (in order)',
  'Lấy bìa của một tập': "Use a volume's cover", 'Chèn bìa mới': 'Insert a new cover', 'Bỏ bìa các tập, dùng bìa mới': 'Drop volume covers, use new one',
  'Chưa chọn ảnh bìa': 'No cover image chosen', 'Định dạng đầu ra': 'Output format', 'Sẵn sàng': 'Ready',
  '▶ Tạo truyện': '▶ Make comic', '▶ Ghép truyện': '▶ Merge comics', 'Đóng': 'Close', 'Chép số tài khoản': 'Copy account number', 'Đã chép': 'Copied',
  '💜 ỦNG HỘ CÁC DỰ ÁN CỦA MÌNH': '💜 SUPPORT MY PROJECTS', 'Mọi dự án mình làm vẫn sẽ miễn phí.': 'All my projects stay free.',
  'Nhưng nếu bạn thích những gì mình đang làm và muốn giúp mình có thêm thời gian để phát triển, sửa lỗi và làm thêm nhiều dự án mới, bạn có thể ủng hộ tại:':
    'If you like what I am doing and want to help me find more time to build, fix bugs and start new projects, you can support me here:',
  'Mã QR Vietcombank': 'Vietcombank QR code',
  'Đang đọc file...': 'Reading files...', 'Thêm ảnh trước đã.': 'Add some pages first.', 'Không tìm thấy trang truyện nào.': 'No comic pages found.',
  'Chọn ít nhất một định dạng.': 'Choose at least one format.', 'Thêm ít nhất 2 tập để ghép.': 'Add at least 2 volumes to merge.',
  'Chưa chọn ảnh bìa mới.': 'Choose a new cover image.', 'Xong rồi! Bấm để tải về.': 'All done! Tap to download.',
  'Không đọc được ảnh nào.': 'No readable image.', 'Ảnh quá lớn với trình duyệt này.': 'The image is too large for this browser.',
  'Không tải được bộ đọc PDF, hãy kiểm tra mạng.': 'Could not load the PDF reader. Check your connection.',
  'Trình duyệt này không chọn được thư mục, hãy chọn nhiều file.': 'This browser cannot pick folders. Choose multiple files instead.',
};
const PATTERNS = [
  [/^Phần (\d+): tập ([\d-]+) · khoảng (.+)$/, 'Part $1: vol $2 · about $3'], [/^Phần (\d+) \(tập ([\d-]+)\)$/, 'Part $1 (vol $2)'],
  [/^(\d+) tập, khoảng (.+)\. Gợi ý: (\d+) tập mỗi file\.$/, '$1 volumes, about $2. Suggested: $3 per file.'],
  [/^(\d+) tập, khoảng (.+)\. Đủ nhỏ để gộp một file\.$/, '$1 volumes, about $2. Small enough for one file.'],
  [/^(\d+) trang · (\d+) tập$/, '$1 pages · $2 volumes'], [/^Tập (\d+)$/, 'Volume $1'],
  [/^Xử lý ảnh (\d+\/\d+)$/, 'Processing image $1'], [/^Ghép trang (\d+\/\d+)$/, 'Merging page $1'],
  [/^Đang tạo (\w+)\.\.\.$/, 'Creating $1...'], [/^Tải (.+)$/, 'Download $1'], [/^Bỏ qua: (.+)$/, 'Skipped: $1'],
  [/^Ảnh gốc (.+) → sau khi nén khoảng (.+) \(ước tính\)$/, 'Original $1 → about $2 after (estimate)'],
  [/^Lỗi: (.+)$/s, (m, x) => 'Error: ' + t(x)],
];
function t(value) {
  if (UI !== 'en') return value;
  const core = value.trim().replace(/\s+/g, ' ');
  const known = EN[core];
  if (known !== undefined) return value.replace(value.trim(), () => known);
  for (const [re, to] of PATTERNS) if (re.test(core)) return core.replace(re, to);
  return value;
}
function translatePage() {
  document.documentElement.lang = UI;
  if (UI !== 'en') return;
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node; (node = walker.nextNode());) {
    if (node.parentNode.nodeName !== 'SCRIPT' && node.textContent.trim()) node.textContent = t(node.textContent);
  }
  for (const el of document.querySelectorAll('[alt]')) if (el.alt) el.alt = t(el.alt);
}
