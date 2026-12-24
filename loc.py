"""Làm sạch chữ: bỏ watermark, dòng lặp; sửa vài lỗi OCR chắc chắn; áp danh sách riêng của người dùng."""
import re
from collections import Counter

URL = r'(?:https?\s*:\s*/\s*/\s*(?:www\s*\.\s*)?|www\s*\.\s*)[\w-]+(?:\.[\w-]+)+(?:/[\w./?=&%#-]*[\w/])?'
PROMO = (r'(?:(?:xem|tải|đọc|download)(?:\s+thêm)?(?:\s+(?:nhiều\s+)?(?:e-?book|sách|truyện))'
         r'(?:\s+(?:miễn\s+phí|hay))?(?:\s+(?:tại|ở))?\s*[:\-]?\s*)')
ADS = re.compile(rf'(?:(?<![\w/])\d{{1,4}}\s+)?{PROMO}{URL}', re.I)
VIET = 'àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ'
# chữ số lọt vào cuối tiếng Việt: "Khôn6" -> "Không", "tron9" -> "trong"
NG = re.compile(rf'(?<![\w])([a-z{VIET}]*[aeiouy{VIET}]n)[69](?![\w])', re.I)


def parse_rules(text):
    """Mỗi dòng: chữ cần xóa (thuộc phần watermark), hoặc sai=đúng (thuộc phần sửa lỗi)."""
    rules = []
    for line in (text or '').splitlines():
        old, sep, new = line.strip().partition('=')
        if len(old.strip()) > 1:
            rules.append((re.compile(r'\s+'.join(map(re.escape, old.split())), re.I), new.strip(), bool(sep)))
    return rules


def domain(url):
    return re.sub(r'\s|^https?://|^www\.|/.*$', '', re.sub(r'\s', '', url.lower()))


def key(line):
    return re.sub(r'[\W\d_]+', ' ', line.lower()).strip()


class Cleaner:
    def __init__(self, extra='', pages=()):
        """extra: danh sách riêng, hoặc (danh sách, xóa watermark, sửa lỗi).
        pages: danh sách trang, mỗi trang là list các dòng, dùng để nhận ra dòng lặp."""
        extra, self.ads, self.typos = extra if isinstance(extra, tuple) else (extra, True, True)
        self.rules = [(p, new) for p, new, fix in parse_rules(extra) if (self.typos if fix else self.ads)]
        if not self.ads:
            pages = ()
        self.repeated, self.domains = set(), set()
        if pages:
            lines, sites = Counter(), Counter()
            for page in pages:
                lines.update({key(l) for l in page if len(key(l)) >= 12})
                sites.update({domain(u) for l in page for u in re.findall(URL, l, re.I)})
            need = max(5, len(pages) // 4)
            self.repeated = {k for k, n in lines.items() if n >= need}
            self.domains = {d for d, n in sites.items() if n >= 3}  # một địa chỉ lặp nhiều trang là watermark

    def text(self, value):
        if key(value) in self.repeated:
            return ''
        out = ADS.sub('', value) if self.ads else value
        if self.domains:
            out = re.sub(rf'(?:(?<![\w/])\d{{1,4}}\s+)?{URL}',
                         lambda m: '' if domain(re.search(URL, m[0], re.I)[0]) in self.domains else m[0],
                         out, flags=re.I)
        if self.typos:
            out = NG.sub(lambda m: m[1] + ('G' if m[1].isupper() else 'g'), out)
        for pattern, new in self.rules:
            out = pattern.sub(lambda _: new, out)
        if out != value:
            out = re.sub(r'[ \t]{2,}', ' ', out).strip()
        return out

    def xhtml(self, data):
        """Làm sạch phần chữ của một trang XHTML, giữ nguyên thẻ."""
        s = data.decode('utf-8', 'ignore')
        head, sep, body = s.partition('<body')
        body = re.sub(r'>([^<]+)<', lambda m: '>' + (self.text(m[1]) if m[1].strip() else m[1]) + '<', sep + body)
        body = re.sub(r'<(p|a)\b[^>]*>\s*</\1>', '', body)
        return (head + body).encode('utf-8')
