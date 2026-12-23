"""Phân tích bố cục trang (kết quả TSV của Tesseract) thành chương, đoạn, chú thích."""
import difflib, re, statistics, unicodedata
from collections import Counter

END = re.compile(r'[.!?:”"…]\W{0,3}$')
BULLET = re.compile(r'^([+•*❖◆-]\s|\d{1,2}[.)]\s|—)')


def base(s):
    s = unicodedata.normalize('NFD', s.lower().replace('đ', 'd'))
    return ''.join(c for c in s if c.isascii() and c.isalnum())


def parse(tsv):
    """TSV -> {w, h, conf, lines:[{x0,x1,y0,y1,size,conf,text}]}; bỏ chữ rác."""
    rows = [r.split('\t') for r in tsv.split('\n')[1:]]
    page = {'w': 1, 'h': 1, 'lines': [], 'conf': 0}
    lines, confs = {}, []
    for r in rows:
        if len(r) < 12:
            continue
        if r[0] == '1':
            page['w'], page['h'] = int(r[8]), int(r[9])
        if r[0] != '5' or not r[11].strip():
            continue
        x, y, w, h, c = int(r[6]), int(r[7]), int(r[8]), int(r[9]), float(r[10])
        t = unicodedata.normalize('NFC', r[11].strip())
        confs.extend([c] * len(t))
        lines.setdefault(tuple(r[1:5]), []).append((x, y, w, h, c, t))
    page['conf'] = sum(confs) / len(confs) if confs else 0
    for words in lines.values():
        # chữ rác ở mép trang: độ tin cậy thấp và rất ngắn hoặc toàn ký hiệu
        junk = lambda w: (w[4] < 35 and (len(w[5]) <= 2 or not any(ch.isalnum() for ch in w[5]))) or '_' in w[5]
        while words and junk(words[0]):
            words = words[1:]
        while words and junk(words[-1]):
            words = words[:-1]
        if not words:
            continue
        text = ' '.join(w[5] for w in words)
        conf = sum(w[4] * len(w[5]) for w in words) / sum(len(w[5]) for w in words)
        letters = sum(ch.isalnum() for ch in text)
        if not letters or conf < 45 or (letters < 3 and not text.strip(' .').isdigit() and conf < 80):
            continue
        tall = [w[3] for w in words if len(w[5]) > 1] or [w[3] for w in words]
        page['lines'].append(dict(x0=words[0][0], x1=words[-1][0] + words[-1][2],
                                  y0=statistics.median(w[1] for w in words),
                                  y1=statistics.median(w[1] + w[3] for w in words),
                                  size=statistics.median(tall), conf=conf, text=text))
    page['lines'].sort(key=lambda l: l['y0'])
    return page


def strip_headers(pages):
    """Bỏ tiêu đề đầu trang và số trang. Trả về số trang in của từng trang."""
    def num(text):
        m = re.match(r'^\W*(\d{1,4})\b|^.*?\b(\d{1,4})\W*$', text)
        return int(m.group(1) or m.group(2)) if m else None

    keys = [base(re.sub(r'\d', '', p['lines'][0]['text'])) if p['lines'] else '' for p in pages]
    common = [k for k, n in Counter(keys).items() if n >= 3 and len(k) > 3]
    out = []
    for p, k in zip(pages, keys):
        lines, n = p['lines'], None
        if lines and lines[0]['y0'] < p['h'] * 0.14 and len(lines[0]['text']) < 70:
            t = lines[0]['text']
            gap = lines[1]['y0'] - lines[0]['y1'] if len(lines) > 1 else 0
            repeated = any(difflib.SequenceMatcher(None, k, c).ratio() > 0.72 for c in common)
            numbered = num(t) is not None and gap > lines[0]['size'] * 0.9
            if repeated or numbered or t.strip(' .|-').isdigit():
                n = num(t)
                lines.pop(0)
        if lines and re.fullmatch(r'\W*\d{1,4}\W*', lines[-1]['text']):
            n = num(lines.pop()['text'])
        out.append(n)
    return out


def shingles(p):
    w = re.findall(r'\w+', ' '.join(l['text'] for l in p['lines']).lower())
    return {tuple(w[i:i + 4]) for i in range(len(w) - 3)}


def find_duplicates(pages):
    """{trang bỏ: trang giữ} cho các trang chụp trùng; giữ bản đọc rõ hơn."""
    sets, drop = [shingles(p) for p in pages], {}
    for b in range(len(pages)):
        for a in range(max(0, b - 4), b):
            x, y = sets[a], sets[b]
            if a in drop or b in drop or min(len(x), len(y)) < 30:
                continue
            if len(x & y) / min(len(x), len(y)) > 0.55:
                bad, good = (a, b) if pages[a]['conf'] < pages[b]['conf'] else (b, a)
                drop[bad] = good
    return drop


def missing_pages(numbers):
    """Chỉ báo khi số trang liền trước và liền sau đều khớp, tránh báo nhầm do đọc sai số."""
    out = []
    for i in range(1, len(numbers) - 2):
        p, a, b, n = numbers[i - 1:i + 3]
        if a and b and b - a == 2 and (p == a - 1 or n == b + 1):
            out.append((i + 1, a + 1))
    return out


def toc_entries(page):
    out = []
    for l in page['lines'][1:]:
        t = clean_title(re.sub(r'[\s.…_|:-]*\d{0,3}\W*$', '', l['text']))
        if len(base(t)) > 5:
            out.append(t)
    return out


def is_toc(page):
    return any(base(l['text']) in ('mucluc', 'contents') for l in page['lines'][:3])


def clean_title(t):
    t = re.sub(r'[.…]{3,}.*$', '', t)
    t = re.sub(r'^(\W*\b[IVXLl1ij]{1,5}\b(?![:.]?\d)\W+|[^\w“"]+|[ivxIVX]{1,4}[.)]\s+)+', '', t)
    return t.strip(' “"‘\'|¡_-.')


def is_caps(t):
    letters = [c for c in t if c.isalpha()]
    return len(letters) > 3 and sum(c.isupper() for c in letters) / len(letters) > 0.85


def divider(page, toc):
    """Trang mở chương: ít chữ, có tiêu đề viết hoa (hoặc khớp mục lục). -> (tên, phần còn lại)."""
    lines = page['lines']
    if not lines or len(lines) > 12 or sum(len(l['text']) for l in lines) > 500:
        return None
    start = next((i for i, l in enumerate(lines[:3]) if is_caps(l['text']) and len(clean_title(l['text'])) > 4), None)
    if start is None:
        return None
    end = start
    while end < len(lines) and is_caps(lines[end]['text']) and not lines[end]['text'].startswith('—'):
        end += 1
    title = clean_title(' '.join(l['text'] for l in lines[start:end]))
    known = any(difflib.SequenceMatcher(None, base(title), base(t)).ratio() > 0.8 for t in toc)
    tail = lines[end:]
    # bìa và trang tên sách cũng viết hoa nhiều: chỉ nhận khi giống trang mở chương
    looks = known or not tail or any(l['text'].startswith(('—', '–', '- ')) for l in tail) or start <= 1
    if not (5 <= len(title) <= 90) or not looks or page['conf'] < (55 if known else 65):
        return None
    return title, tail


def blocks(lines, pw):
    """Gộp dòng thành khối: ('p'|'h'|'by', chữ, bị_thụt_đầu_dòng)."""
    if not lines:
        return []
    left = statistics.median(l['x0'] for l in lines)
    right = sorted(l['x1'] for l in lines)[int(len(lines) * 0.8)]
    size = statistics.median(l['size'] for l in lines)
    gaps = [b['y0'] - a['y1'] for a, b in zip(lines, lines[1:]) if 0 <= b['y0'] - a['y1'] < size * 3]
    gap = statistics.median(gaps) if gaps else size * 0.6
    out, prev = [], None
    for l in lines:
        t = l['text']
        centered = abs((l['x0'] + l['x1']) / 2 - (left + right) / 2) < size * 2.5 and l['x0'] > left + size
        kind = 'p'
        if t.startswith(('—', '–')) and len(t) < 50:
            kind = 'by'
        elif len(t) < 80 and not t[:1].islower() and not t.endswith((',', ';', '”', '"')) and (
                is_caps(t) or (centered and l['size'] > size * 1.25)):
            kind = 'h'
        new = (prev is None or kind != out[-1][0] or BULLET.match(t)
               or l['y0'] - prev['y1'] > gap + size * 0.55
               or (l['x0'] > left + size * 0.9 and not BULLET.match(out[-1][1]) and prev['x0'] < l['x0'] - size * 0.6)
               or (prev['x1'] < right - size * 4 and END.search(prev['text'])))
        if kind == 'h' and out and out[-1][0] == 'h':
            new = l['y0'] - prev['y1'] > size * 1.8
        if new:
            out.append([kind, t, l['x0'] > left + size * 0.9])
        else:
            out[-1][1] += ' ' + t
        prev = l
    return out


def footnotes(lines, ph, size):
    """Tách các dòng chữ nhỏ (hoặc mở đầu bằng ký hiệu chú thích) ở cuối trang."""
    for i in range(max(1, len(lines) - 14), len(lines)):
        a, b = lines[i - 1], lines[i]
        rest = lines[i:]
        if b['y0'] < ph * 0.55 or b['y0'] - a['y1'] < size * 0.7:
            continue
        marker = re.match(r'^([ˆ^°*¹²³\'’“”]\s?\.|[ˆ^¹²³]\s?\w|\d\s?\.\s)', b['text'])
        small = statistics.median(l['size'] for l in rest) < size * 0.86
        if (small and (marker or len(rest) <= 6)) or (marker and not BULLET.match(b['text'])):
            return lines[:i], rest
    return lines, []


def fix_title(title, bigrams):
    """Sửa dấu sai trong tên chương dựa trên cụm hai từ xuất hiện trong chính cuốn sách."""
    words = title.split()
    low = [w.lower().strip('?!:,.') for w in words]
    for i, w in enumerate(low):
        cand = Counter()
        for (a, b), n in bigrams.items():
            if i and a == low[i - 1] and base(b) == base(w):
                cand[b] += n
            if i + 1 < len(low) and b == low[i + 1] and base(a) == base(w):
                cand[a] += n
        if cand:
            best, n = cand.most_common(1)[0]
            if best != w and n >= 3 and n > 5 * cand[w]:
                new = best.upper() if words[i].isupper() else best
                words[i] = re.sub(re.escape(w), new, words[i], flags=re.I)
    return ' '.join(words)


def build(pages, is_picture):
    """Trả về (chương, cảnh báo). Mỗi chương: [tên, [(loại, nội dung), ...]]; loại 'img' = số trang."""
    numbers = strip_headers(pages)
    dup = find_duplicates(pages)
    notes = [f'Trang ảnh {b + 1} trùng với trang ảnh {a + 1}, đã bỏ.' for b, a in sorted(dup.items())]
    miss = dict(missing_pages(numbers))
    notes += [f'Có thể thiếu trang in số {n}.' for n in miss.values()]
    toc_pages = [i for i, p in enumerate(pages[:20]) if is_toc(p)]
    toc = [t for i in toc_pages for t in toc_entries(pages[i])]
    divs = {i: d for i, p in enumerate(pages) if i not in dup and (d := divider(p, toc))}
    if toc_pages and toc_pages[0] < 12:  # chương nằm sau mục lục; trước đó là bìa, tên sách
        divs = {i: d for i, d in divs.items() if i > toc_pages[-1]}
    first = min(divs) if len(divs) >= 3 else 0
    all_lines = [l for p in pages for l in p['lines']]
    size = statistics.median(l['size'] for l in all_lines) if all_lines else 1
    words = re.findall(r'\w+', ' '.join(l['text'] for l in all_lines).lower())
    bigrams = Counter(zip(words, words[1:]))

    chapters = [['Đầu sách', []]]
    open_par = None  # đoạn cuối còn dang dở, để nối sang trang sau
    for i, p in enumerate(pages):
        if i in dup or i in toc_pages:
            continue
        body = chapters[-1][1]
        if i in miss:
            body.append(('note', f'[Bản scan thiếu trang {miss[i]}]'))
        if i in divs:
            title, tail = divs[i]
            chapters.append([fix_title(title, bigrams), []])
            chapters[-1][1].extend((k, t) for k, t, _ in blocks(tail, p['w']))
            open_par = None
            continue
        # phần trước chương 1 và các trang khó đọc (bìa, sơ đồ) giữ nguyên ảnh cho đẹp
        if i < first or is_picture(i, p):
            body.append(('img', i))
            continue
        lines, foot = footnotes(p['lines'], p['h'], size)
        for j, (kind, text, indented) in enumerate(blocks(lines, p['w'])):
            if (j == 0 and kind == 'p' and open_par and not BULLET.match(text)
                    and (not indented or text[0].islower())):
                seq, k = open_par
                seq[k] = ('p', seq[k][1] + ' ' + text)
            else:
                body.append((kind, text))
            if kind == 'p':
                tail_text = body[-1][1] if body and body[-1][0] == 'p' else text
                if not (j == 0 and open_par and body[-1][0] != 'p'):
                    open_par = None if END.search(tail_text) else (body, len(body) - 1)
            else:
                open_par = None
        if foot:
            text = ' '.join(l['text'] for l in foot)
            body.append(('note', re.sub(r'^([ˆ^°*¹²³\'’“”]\s?\.?|\d\s?\.)\s*', '', text)))
    chapters = [c for c in chapters if c[1] or c[0] != 'Đầu sách']
    if len(divs) < 3:  # không nhận ra chương: chia đều cho dễ đọc
        items = [x for c in chapters for x in c[1]]
        chapters = [[f'Phần {i // 80 + 1}', items[i:i + 80]] for i in range(0, len(items), 80)]
    return chapters, notes
