"""OCR Sách: chuyển sách scan (EPUB ảnh, PDF, thư mục ảnh) thành TXT / EPUB.
Chạy hoàn toàn trên máy bằng Tesseract, không gọi dịch vụ nào bên ngoài."""
import html, io, os, posixpath, queue, re, shutil, subprocess, sys, tempfile
import threading, traceback, unicodedata, uuid, zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote
from PIL import Image
import bia, bocuc, chudau, loc, xuat

APP = Path(sys.executable if getattr(sys, 'frozen', False) else __file__).resolve().parent
TESSDATA = APP / 'tessdata'
IMG_EXT = ('.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp', '.webp')


def find_tesseract():
    for p in (str(APP / 'tesseract' / 'tesseract.exe'), shutil.which('tesseract'),
              os.path.expandvars(r'%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe'),
              os.path.expandvars(r'%ProgramFiles%\Tesseract-OCR\tesseract.exe')):
        if p and os.path.isfile(p):
            return p
    raise RuntimeError('Không tìm thấy Tesseract. Hãy cài Tesseract-OCR trước.')


def natural(s):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r'(\d+)', s)]


# ---------- Lấy ảnh từng trang ----------
def epub_images(path):
    """Trả về danh sách bytes ảnh theo đúng thứ tự đọc của EPUB."""
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        cont = z.read('META-INF/container.xml').decode('utf-8', 'ignore')
        opf = re.search(r'full-path="([^"]+)"', cont).group(1)
        text = z.read(opf).decode('utf-8', 'ignore')
        items = {}
        for tag in re.findall(r'<item\b[^>]*>', text):
            a = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
            if 'id' in a and 'href' in a:
                items[a['id']] = posixpath.normpath(posixpath.join(posixpath.dirname(opf), unquote(a['href'])))
        order = []
        for ref in re.findall(r'<itemref\b[^>]*idref="([^"]+)"', text):
            doc = items.get(ref)
            if doc not in names:
                continue
            body = z.read(doc).decode('utf-8', 'ignore')
            for src in re.findall(r'(?:<img\b[^>]*?\ssrc|<image\b[^>]*?href)="([^"]+)"', body):
                p = posixpath.normpath(posixpath.join(posixpath.dirname(doc), unquote(src)))
                if p in names and p.lower().endswith(IMG_EXT):
                    order.append(p)
        if not order:
            order = sorted((n for n in names if n.lower().endswith(IMG_EXT)), key=natural)
        return [z.read(n) for n in order]


def pdf_images(path, folder, progress):
    try:
        import pypdfium2 as pdfium
    except ImportError:
        raise RuntimeError('Đọc PDF cần thư viện pypdfium2. Chạy file "cai_ho_tro_pdf.bat" một lần.')
    doc = pdfium.PdfDocument(path)
    out = []
    for i in range(len(doc)):
        f = folder / f'src{i:05d}.png'
        doc[i].render(scale=300 / 72, grayscale=True).to_pil().save(f)
        out.append(f)
        progress(f'Tách trang PDF {i + 1}/{len(doc)}', None)
    doc.close()
    return out


def load_pages(src, folder, progress):
    src = Path(src)
    if src.is_dir():
        return sorted((p for p in src.iterdir() if p.suffix.lower() in IMG_EXT), key=lambda p: natural(p.name))
    if src.suffix.lower() == '.epub':
        out = []
        for i, data in enumerate(epub_images(src)):
            f = folder / f'src{i:05d}.img'
            f.write_bytes(data)
            out.append(f)
        return out
    if src.suffix.lower() == '.pdf':
        return pdf_images(src, folder, progress)
    raise RuntimeError('Chỉ hỗ trợ file .epub, .pdf hoặc thư mục ảnh.')


# ---------- OCR ----------
def ocr_page(tess, src, folder, i, lang):
    im = chudau.fix(Image.open(src).convert('L'))  # hạ chữ đầu đoạn in to
    if im.width < 1800:  # ảnh nhỏ thì phóng to cho OCR chính xác hơn
        k = min(2.0, 1800 / im.width)
        im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
    png = folder / f'p{i:05d}.png'
    im.save(png, dpi=(300, 300))
    r = subprocess.run([tess, str(png), 'stdout', '--tessdata-dir', str(TESSDATA), '-l', lang, '--psm', '4', '-c', 'tessedit_create_tsv=1'],
                       capture_output=True, stdin=subprocess.DEVNULL, env=dict(os.environ, OMP_THREAD_LIMIT='1'),
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    png.unlink()
    if r.returncode:
        raise RuntimeError(f'OCR lỗi ở trang {i + 1}: {r.stderr.decode("utf-8", "ignore")[-300:]}')
    return r.stdout.decode('utf-8', 'ignore')


# ---------- Xuất file ----------
def write_txt(path, title, chapters):
    parts = [title]
    for h, paras in chapters:
        parts.append(f'\n{h}\n')
        parts.extend(f'[Chú thích: {t}]' if k == 'note' and not t.startswith('[') else t
                     for k, t in paras if k != 'img')
    path.write_text('\n\n'.join(parts) + '\n', encoding='utf-8-sig')


def write_epub(path, title, chapters, cover, pictures, code='vi'):
    e = lambda s: html.escape(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', s), quote=False)

    def page(t, body):
        return ('<?xml version="1.0" encoding="utf-8"?><!DOCTYPE html><html xmlns="http://www.w3.org/1999/xhtml" '
                f'xmlns:epub="http://www.idpf.org/2007/ops" lang="{code}" xml:lang="{code}"><head>'
                f'<title>{e(t)}</title><link rel="stylesheet" type="text/css" href="style.css"/></head>'
                f'<body>{body}</body></html>')

    def block(kind, t):
        if kind == 'img':
            return f'<div class="c"><img src="img{t}.jpg" alt="Trang {t + 1}"/></div>'
        if kind == 'h':
            return f'<h2>{e(t)}</h2>'
        cls = {'by': ' class="by"', 'note': ' class="note"'}.get(kind, '')
        return f'<p{cls}>{e(t)}</p>'

    files = [(f'ch{i:03d}', h, (f'<h1>{e(h)}</h1>' if h != 'Đầu sách' else '') + ''.join(block(*x) for x in ps))
             for i, (h, ps) in enumerate(chapters, 1)]
    if cover:
        files.insert(0, ('cover_page', 'Bìa', '<div class="c"><img src="cover.jpg" alt="Bìa"/></div>'))
    uid = 'urn:uuid:' + str(uuid.uuid4())
    nav = ('<nav epub:type="toc"><h1>Mục lục</h1><ol>'
           + ''.join(f'<li><a href="{f}.xhtml">{e(h)}</a></li>' for f, h, _ in files) + '</ol></nav>')
    ncx = ('<?xml version="1.0" encoding="utf-8"?><ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1">'
           f'<head><meta name="dtb:uid" content="{uid}"/></head><docTitle><text>{e(title)}</text></docTitle><navMap>'
           + ''.join(f'<navPoint id="{f}" playOrder="{i}"><navLabel><text>{e(h)}</text></navLabel>'
                     f'<content src="{f}.xhtml"/></navPoint>' for i, (f, h, _) in enumerate(files, 1))
           + '</navMap></ncx>')
    now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    cover_item = '<item id="cover" href="cover.jpg" media-type="image/jpeg" properties="cover-image"/>' if cover else ''
    opf = ('<?xml version="1.0" encoding="utf-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" '
           'unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
           f'<dc:identifier id="id">{uid}</dc:identifier><dc:title>{e(title)}</dc:title><dc:language>{code}</dc:language>'
           f'<meta property="dcterms:modified">{now}</meta>'
           + ('<meta name="cover" content="cover"/>' if cover else '') + '</metadata><manifest>'
           '<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
           '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>'
           '<item id="css" href="style.css" media-type="text/css"/>' + cover_item
           + ''.join(f'<item id="i{n}" href="img{n}.jpg" media-type="image/jpeg"/>' for n in pictures)
           + ''.join(f'<item id="{f}" href="{f}.xhtml" media-type="application/xhtml+xml"/>' for f, _, _ in files)
           + '</manifest><spine toc="ncx">' + ''.join(f'<itemref idref="{f}"/>' for f, _, _ in files)
           + '</spine></package>')
    css = ('body{line-height:1.5;margin:0 5%}h1{text-align:center;font-size:1.4em;margin:2em 0 1.5em}'
           'h2{text-align:center;font-size:1.05em;margin:1.6em 0 .9em}p{margin:0;text-indent:1.4em;text-align:justify}'
           'h1+p,h2+p,.by+p,div+p{text-indent:0}.by{text-align:right;margin:.3em 0 1.6em;font-style:italic}'
           '.note{font-size:.82em;text-indent:0;margin:.8em 0 .8em 1.2em;padding-left:.8em;border-left:2px solid #999}'
           '.c{text-align:center}img{max-width:100%;max-height:100%}')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('mimetype', 'application/epub+zip', compress_type=zipfile.ZIP_STORED)
        z.writestr('META-INF/container.xml', '<?xml version="1.0"?><container version="1.0" '
                   'xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
                   '<rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>'
                   '</rootfiles></container>')
        z.writestr('OEBPS/content.opf', opf)
        z.writestr('OEBPS/toc.ncx', ncx)
        z.writestr('OEBPS/style.css', css)
        z.writestr('OEBPS/nav.xhtml', page('Mục lục', nav))
        for f, h, body in files:
            z.writestr(f'OEBPS/{f}.xhtml', page(h, body))
        if cover:
            z.writestr('OEBPS/cover.jpg', cover)
        for n, data in pictures.items():
            z.writestr(f'OEBPS/img{n}.jpg', data)


def free_path(path):
    """Không ghi đè file đã có: thêm (2), (3)..."""
    n, p = 2, path
    while p.exists():
        p = path.with_name(f'{path.stem} ({n}){path.suffix}')
        n += 1
    return p


def convert(src, outdir, want_txt, want_epub, lang='vie', progress=lambda msg, pct: print(msg), extra=(), new_cover=None,
            clean=None):
    if extra:
        xuat.find_calibre()  # báo thiếu Calibre ngay, trước khi OCR lâu
    tess = find_tesseract()
    if not (TESSDATA / f'{lang}.traineddata').exists():
        raise RuntimeError(f'Thiếu file {TESSDATA / (lang + ".traineddata")}')
    src, outdir = Path(src), Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        if src.suffix.lower() == '.mobi':
            progress('Đang đọc file MOBI...', None)
            src = xuat.as_epub(src, tmp)
        imgs = load_pages(src, tmp, progress)
        if not imgs:
            raise RuntimeError('Không tìm thấy ảnh trang nào (EPUB này có thể đã là dạng chữ).')
        pages = [''] * len(imgs)
        ex = ThreadPoolExecutor(max(1, (os.cpu_count() or 2) - 1))
        try:
            jobs = {ex.submit(ocr_page, tess, f, tmp, i, lang): i for i, f in enumerate(imgs)}
            for done, job in enumerate(as_completed(jobs), 1):
                pages[jobs[job]] = job.result()
                progress(f'Nhận dạng {done}/{len(imgs)} trang', done * 100 / len(imgs))
        finally:
            ex.shutdown(cancel_futures=True)
        def jpeg(i):
            im = Image.open(imgs[i]).convert('RGB')
            im.thumbnail((900, 1400))
            b = io.BytesIO()
            im.save(b, 'JPEG', quality=80)
            return b.getvalue()

        def is_picture(i, page):
            """Trang nên giữ ảnh: đọc không rõ (chữ trang trí, sơ đồ) hoặc bìa màu."""
            letters = sum(len(l['text']) for l in page['lines'])
            if page['conf'] < 62 or (letters < 350 and page['conf'] < 75):
                gray = Image.open(imgs[i]).convert('L').resize((100, 150))
                return sum(gray.histogram()[:160]) > 150  # bỏ qua trang trắng
            if i < 6 or i >= len(imgs) - 4:
                sat = Image.open(imgs[i]).convert('RGB').resize((100, 150)).convert('HSV').split()[1]
                return sum(sat.histogram()[90:]) > 1200 or page['conf'] < 80
            return False

        parsed = [bocuc.parse(t) for t in pages]
        cleaner = None
        if clean is not None:  # clean: danh sách từ riêng ('' nếu chỉ dùng bộ lọc sẵn)
            cleaner = loc.Cleaner(clean, [[l['text'] for l in p['lines']] for p in parsed])
            for p in parsed:
                for line in p['lines']:
                    line['text'] = cleaner.text(line['text'])
                p['lines'] = [l for l in p['lines'] if l['text']]
        chapters, notes = bocuc.build(parsed, is_picture)
        if cleaner:
            chapters = [[cleaner.text(h) or h, [(k, t if k == 'img' else cleaner.text(t)) for k, t in items]]
                        for h, items in chapters]
            chapters = [[h, [(k, t) for k, t in items if k == 'img' or t]] for h, items in chapters]
        pictures = {t: jpeg(t) for _, items in chapters for k, t in items if k == 'img'}
        cover = jpeg(0)
        if new_cover:  # thay bìa: bỏ cả ảnh bìa cũ nằm trong phần đầu sách
            cover = bia.prepare(new_cover, bia.page_size(cover))
            chapters = [[h, [(k, t) for k, t in items if (k, t) != ('img', 0)]] for h, items in chapters]
            chapters = [c for c in chapters if c[1]]
            pictures.pop(0, None)
    title = src.stem if src.suffix else src.name
    code = 'en' if lang == 'eng' else 'vi'
    results = []
    if want_txt:
        p = free_path(outdir / f'{title} - OCR.txt')
        write_txt(p, title, chapters)
        results.append(p)
    if want_epub:
        p = free_path(outdir / f'{title} - OCR.epub')
        write_epub(p, title, chapters, cover, pictures, code)
        results.append(p)
    if extra:
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / 'sach.epub'
            write_epub(book, title, chapters, cover, pictures, code)
            for fmt in extra:
                progress(f'Đang xuất {fmt.upper()}...', None)
                p = free_path(outdir / f'{title} - OCR.{fmt}')
                xuat.calibre(book, p)
                results.append(p)
    return results, notes


if __name__ == '__main__':
    if len(sys.argv) > 2:  # dòng lệnh: <sách> <thư mục lưu>
        if sys.stdout:
            sys.stdout.reconfigure(encoding='utf-8')
        files, notes = convert(sys.argv[1], sys.argv[2], True, True)
        print('\n'.join(map(str, files)))
        print('\n'.join(notes))
    else:
        import gui
        gui.run()
