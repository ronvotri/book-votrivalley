"""Ghép nhiều file EPUB / TXT / PDF thành một."""
import html, io, posixpath, re, tempfile, uuid, zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, unquote
from xml.etree import ElementTree as ET
import bia, loc, xuat
from ocr_sach import free_path

OPF = '{http://www.idpf.org/2007/opf}'
e = lambda s: html.escape(re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]', '', s), quote=True)


def page(title, body):
    return ('<?xml version="1.0" encoding="utf-8"?><!DOCTYPE html><html xmlns="http://www.w3.org/1999/xhtml" '
            f'xmlns:epub="http://www.idpf.org/2007/ops" lang="vi" xml:lang="vi"><head><title>{e(title)}</title>'
            f'</head><body>{body}</body></html>')


def read_text(path):
    data = Path(path).read_bytes()
    for enc in ('utf-8-sig', 'utf-16' if data[:2] in (b'\xff\xfe', b'\xfe\xff') else 'utf-8', 'cp1258'):
        try:
            return data.decode(enc)
        except UnicodeError:
            pass
    return data.decode('utf-8', 'replace')


def txt_paragraphs(text):
    text = text.replace('\r\n', '\n')
    blocks = re.split(r'\n\s*\n', text) if re.search(r'\n\s*\n', text) else text.split('\n')
    return [' '.join(b.split()) for b in blocks if b.strip()]


def open_epub(z):
    """-> (thư mục gốc, {id: (đường dẫn, loại, thuộc tính)}, [id theo thứ tự đọc])"""
    names = z.namelist()
    if 'META-INF/encryption.xml' in names and b'EncryptedData' in z.read('META-INF/encryption.xml'):
        if re.search(rb'xmlenc#(aes|tripledes)', z.read('META-INF/encryption.xml')):
            raise RuntimeError('EPUB này bị khóa DRM, không ghép được.')
    cont = ET.fromstring(z.read('META-INF/container.xml'))
    opf = next(x for x in cont.iter() if x.tag.endswith('rootfile')).get('full-path')
    root = ET.fromstring(z.read(opf))
    base = posixpath.dirname(opf)
    items = {i.get('id'): (posixpath.normpath(posixpath.join(base, unquote(i.get('href')))),
                           i.get('media-type'), i.get('properties') or '') for i in root.iter(OPF + 'item')}
    spine = [r.get('idref') for r in root.iter(OPF + 'itemref') if r.get('idref') in items]
    return base, items, spine


def epub_toc(z, items):
    """[(tên, đường dẫn#neo)] lấy từ mục lục NCX hoặc nav."""
    out = []
    for path, kind, props in items.values():
        if kind == 'application/x-dtbncx+xml' and path in z.namelist():
            for p in ET.fromstring(z.read(path)).iter():
                if p.tag.endswith('navPoint'):
                    label = next((t.text for t in p.iter() if t.tag.endswith('}text')), None)
                    src = next((c.get('src') for c in p if c.tag.endswith('content')), None)
                    if label and src:
                        out.append((label.strip(), path, src))
    if not out:
        for path, kind, props in items.values():
            if 'nav' in props.split() and path in z.namelist():
                for src, label in re.findall(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
                                             z.read(path).decode('utf-8', 'ignore'), re.S):
                    out.append((html.unescape(re.sub('<[^>]+>', '', label)).strip(), path, src))
    res = []
    for label, path, src in out:
        file, _, frag = src.partition('#')
        res.append((label, posixpath.normpath(posixpath.join(posixpath.dirname(path), unquote(file))), frag))
    return res


def html_text(data):
    s = data.decode('utf-8', 'ignore')
    s = re.sub(r'(?is)<head\b.*?</head>|<(script|style)\b.*?</\1>', '', s)
    s = re.sub(r'(?i)</(p|div|h[1-6]|li|tr|blockquote)>|<br\s*/?>', '\n\n', s)
    s = html.unescape(re.sub(r'<[^>]+>', '', s))
    return [' '.join(b.split()) for b in re.split(r'\n\s*\n', s) if b.strip()]


def pdf_pages(path):
    """Mỗi trang: ('text', [đoạn]) nếu có lớp chữ, ngược lại ('img', JPEG)."""
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(str(path))
    try:
        for i in range(len(doc)):
            text = doc[i].get_textpage().get_text_range()
            if len(text.strip()) > 40:
                yield 'text', txt_paragraphs(text)
            else:
                b = io.BytesIO()
                doc[i].render(scale=2).to_pil().convert('RGB').save(b, 'JPEG', quality=80)
                yield 'img', b.getvalue()
    finally:
        doc.close()


class Book:
    def __init__(self, z):
        self.z, self.manifest, self.spine, self.toc = z, [], [], []

    def add(self, name, data, kind, spine=False, props=''):
        ident = f'x{len(self.manifest)}'
        self.z.writestr('OEBPS/' + name, data)
        self.manifest.append(f'<item id="{ident}" href="{e(quote(name))}" media-type="{kind}"'
                             + (f' properties="{props}"' if props else '') + '/>')
        if spine:
            self.spine.append(f'<itemref idref="{ident}"/>')

    def close(self, title):
        uid = 'urn:uuid:' + str(uuid.uuid4())
        link = lambda href: quote(href, safe='/#')
        nav = ''.join(f'<li><a href="{e(link(h))}">{e(t)}</a>'
                      + ('<ol>' + ''.join(f'<li><a href="{e(link(h2))}">{e(t2)}</a></li>' for t2, h2 in sub) + '</ol>'
                         if sub else '') + '</li>' for t, h, sub in self.toc)
        self.add('nav.xhtml', page('Mục lục', f'<nav epub:type="toc"><h1>Mục lục</h1><ol>{nav}</ol></nav>'),
                 'application/xhtml+xml', props='nav')
        n = [0]

        def point(t, h, sub=()):
            n[0] += 1
            return (f'<navPoint id="n{n[0]}" playOrder="{n[0]}"><navLabel><text>{e(t)}</text></navLabel>'
                    f'<content src="{e(link(h))}"/>' + ''.join(point(*s) for s in sub) + '</navPoint>')

        self.add('toc.ncx', '<?xml version="1.0" encoding="utf-8"?><ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" '
                 f'version="2005-1"><head><meta name="dtb:uid" content="{uid}"/></head><docTitle><text>{e(title)}'
                 '</text></docTitle><navMap>' + ''.join(point(*x) for x in self.toc) + '</navMap></ncx>',
                 'application/x-dtbncx+xml')
        now = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        self.z.writestr('OEBPS/content.opf', '<?xml version="1.0" encoding="utf-8"?><package '
                        'xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id"><metadata '
                        f'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">{uid}</dc:identifier>'
                        f'<dc:title>{e(title)}</dc:title><dc:language>vi</dc:language><meta property="dcterms:modified">'
                        f'{now}</meta></metadata><manifest>{"".join(self.manifest)}</manifest>'
                        f'<spine toc="x{len(self.manifest) - 1}">{"".join(self.spine)}</spine></package>')


def epub_cover(z):
    """Đường dẫn ảnh bìa trong EPUB (theo khai báo, không có thì ảnh của trang đầu), hoặc None."""
    base, items, spine = open_epub(z)
    for path, kind, props in items.values():
        if 'cover-image' in props.split() and path in z.namelist():
            return path
    cont = ET.fromstring(z.read('META-INF/container.xml'))
    root = ET.fromstring(z.read(next(x for x in cont.iter() if x.tag.endswith('rootfile')).get('full-path')))
    for meta in root.iter(OPF + 'meta'):
        item = items.get(meta.get('content')) if meta.get('name') == 'cover' else None
        if item and item[1].startswith('image/') and item[0] in z.namelist():
            return item[0]
    if spine and len(html_text(z.read(items[spine[0]][0]))) < 2:
        for ref in page_images(z, items[spine[0]][0]):
            if ref in z.namelist():
                return ref
    return None


def page_images(z, path):
    """Các ảnh mà một trang XHTML trỏ tới."""
    s = z.read(path).decode('utf-8', 'ignore')
    return [posixpath.normpath(posixpath.join(posixpath.dirname(path), unquote(html.unescape(r))))
            for r in re.findall(r'<(?:img|image)\b[^>]*?(?:src|xlink:href)\s*=\s*["\']([^"\']+)', s)]


def source_cover(f):
    """Ảnh bìa (bytes) của một file nguồn, hoặc None."""
    f = Path(f)
    if f.suffix.lower() == '.epub':
        with zipfile.ZipFile(f) as z:
            path = epub_cover(z)
            return z.read(path) if path else None
    if f.suffix.lower() == '.pdf':
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(str(f))
        try:
            b = io.BytesIO()
            doc[0].render(scale=2).to_pil().convert('RGB').save(b, 'JPEG', quality=90)
            return b.getvalue()
        finally:
            doc.close()
    return None


def pick_cover(files, cover):
    """cover = (kiểu, giá trị): ('book', số thứ tự từ 0), ('new', ảnh) hoặc ('replace', ảnh)."""
    mode, value = cover
    if mode == 'book':
        data = source_cover(files[value])
        if not data and value:
            raise RuntimeError(f'"{Path(files[value]).name}" không có ảnh bìa. Hãy chọn quyển khác.')
        return data
    if not value:
        raise RuntimeError('Hãy chọn ảnh bìa mới (JPG hoặc PNG).')
    first = next((d for d in map(source_cover, files) if d), None)
    return bia.prepare(value, bia.page_size(first) if first else None)


def merge_epub(files, out, title, progress, cover=None, strip=False, cleaner=None, parts=True):
    """cover: ảnh bìa của file ghép (bytes). strip: bỏ bìa cũ của từng quyển."""
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('mimetype', 'application/epub+zip', compress_type=zipfile.ZIP_STORED)
        z.writestr('META-INF/container.xml', '<?xml version="1.0"?><container version="1.0" '
                   'xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile '
                   'full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        book = Book(z)
        if cover:
            book.add('cover.jpg', cover, 'image/jpeg', props='cover-image')
            book.add('cover_page.xhtml', page('Bìa', '<div style="text-align:center"><img src="cover.jpg" alt="Bìa" '
                     'style="max-width:100%;max-height:100%"/></div>'), 'application/xhtml+xml', spine=True)
        for n, f in enumerate(map(Path, files), 1):
            progress(f'Ghép {n}/{len(files)}: {f.name}', (n - 1) * 100 / len(files))
            pre = f'b{n}/'
            if f.suffix.lower() == '.epub':
                with zipfile.ZipFile(f) as src:
                    base, items, spine = open_epub(src)
                    old = epub_cover(src) if strip else None
                    old_data = src.read(old) if old else None
                    dropped, trimmed = set(), {}
                    for ident in spine if old else ():
                        path = items[ident][0]
                        if path not in src.namelist():
                            continue
                        same = [r for r in page_images(src, path) if r in src.namelist() and src.read(r) == old_data]
                        if not same:
                            continue
                        if len(html_text(src.read(path))) < 2 and len(page_images(src, path)) == len(same):
                            dropped.add(path)  # trang chỉ có bìa
                        else:
                            names = '|'.join(re.escape(posixpath.basename(r)) for r in same)
                            trimmed[path] = re.sub(rf'<img\b[^>]*?src="(?:[^"]*/)?(?:{names})"[^>]*/?>', '',
                                                   src.read(path).decode('utf-8', 'ignore')).encode()
                    spine = [i for i in spine if items[i][0] not in dropped]
                    used = {items[i][0] for i in spine}
                    rel = lambda p: pre + (posixpath.relpath(p, base or '.')).replace('../', '_up/')
                    first = None
                    for ident, (path, kind, props) in items.items():
                        if kind == 'application/x-dtbncx+xml' or 'nav' in props.split() or path not in src.namelist():
                            continue
                        if path not in used and path not in dropped and path != old:
                            book.add(rel(path), src.read(path), kind, props=props.replace('cover-image', '').strip())
                    for ident in spine:
                        path, kind, props = items[ident]
                        if path in src.namelist():
                            data = trimmed.get(path) or src.read(path)
                            if cleaner:
                                data = cleaner.xhtml(data)
                            book.add(rel(path), data, kind, spine=True,
                                     props=props.replace('nav', '').strip())
                            first = first or rel(path)
                    sub = [(t, rel(p) + ('#' + frag if frag else '')) for t, p, frag in epub_toc(src, items)
                           if p in used]
                    if first and len(files) == 1 and sub:
                        book.toc += [(t, h, []) for t, h in sub]  # chỉ thay bìa: giữ nguyên mục lục
                    elif first:
                        book.toc.append((f.stem, first, sub))
            elif f.suffix.lower() == '.txt':
                body = ''.join(f'<p>{e(p)}</p>' for p in cleaned(txt_paragraphs(read_text(f)), cleaner))
                heading = f'<h1>{e(f.stem)}</h1>' if parts else ''
                book.add(pre + 'text.xhtml', page(f.stem, heading + body),
                         'application/xhtml+xml', spine=True)
                book.toc.append((f.stem, pre + 'text.xhtml', []))
            else:
                body = [f'<h1>{e(f.stem)}</h1>'] if parts else []
                for i, (kind, data) in enumerate(pdf_pages(f)):
                    if strip and i == 0:  # PDF: bìa là trang đầu
                        continue
                    if kind == 'text':
                        body += [f'<p>{e(p)}</p>' for p in cleaned(data, cleaner)]
                    else:
                        book.add(f'{pre}p{i}.jpg', data, 'image/jpeg')
                        body.append(f'<div><img src="p{i}.jpg" alt="Trang {i + 1}" style="max-width:100%"/></div>')
                book.add(pre + 'text.xhtml', page(f.stem, ''.join(body)), 'application/xhtml+xml', spine=True)
                book.toc.append((f.stem, pre + 'text.xhtml', []))
        if not book.spine:
            raise RuntimeError('Không có nội dung nào để ghép.')
        if not parts and len(files) > 1 and book.toc:  # đọc liền: chỉ giữ các chương, không chia theo quyển
            chapters = [(name, href, []) for _, _, sub in book.toc for name, href in sub]
            book.toc = chapters or [(title, book.toc[0][1], [])]
        book.close(title)


def cleaned(paragraphs, cleaner):
    return paragraphs if not cleaner else [t for t in map(cleaner.text, paragraphs) if t]


def merge_txt(files, out, progress, cleaner=None, headings=True):
    parts, notes = [], []
    for n, f in enumerate(map(Path, files), 1):
        progress(f'Ghép {n}/{len(files)}: {f.name}', (n - 1) * 100 / len(files))
        if headings:
            parts.append(f'===== {f.stem} =====')
        if f.suffix.lower() == '.txt':
            parts.append(read_text(f).strip().replace('\r\n', '\n'))
        elif f.suffix.lower() == '.epub':
            with zipfile.ZipFile(f) as z:
                _, items, spine = open_epub(z)
                got = [p for i in spine if items[i][0] in z.namelist() for p in html_text(z.read(items[i][0]))]
            if not got:
                notes.append(f'{f.name}: chỉ có ảnh, không có chữ. Hãy OCR trước.')
            parts.extend(got)
        else:
            scans = 0
            for kind, data in pdf_pages(f):
                if kind == 'text':
                    parts.extend(data)
                else:
                    scans += 1
            if scans:
                notes.append(f'{f.name}: {scans} trang là ảnh nên không có trong TXT. Hãy OCR trước.')
    if cleaner:
        parts = cleaned([q for p in parts for q in p.split('\n\n')], cleaner)
    out.write_text('\n\n'.join(parts) + '\n', encoding='utf-8-sig')
    return notes


def merge_pdf(files, out, progress, cover=None, front=0, strip=False):
    """cover: ảnh chèn làm trang đầu. front: quyển có bìa được chép lên đầu. strip: bỏ trang 1 mỗi quyển."""
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument.new()
    if front:
        src = pdfium.PdfDocument(str(files[front]))
        doc.import_pages(src, [0])
        src.close()
    for n, f in enumerate(files, 1):
        progress(f'Ghép PDF {n}/{len(files)}', (n - 1) * 100 / len(files))
        src = pdfium.PdfDocument(str(f))
        if not strip:
            doc.import_pages(src)
        elif len(src) > 1:
            doc.import_pages(src, list(range(1, len(src))))
        src.close()
    if cover:
        from PIL import Image
        image = pdfium.PdfImage.new(doc)
        image.load_jpeg(io.BytesIO(cover), inline=True)
        iw, ih = Image.open(io.BytesIO(cover)).size
        width = doc.get_page_size(0)[0] if len(doc) else 420
        height = width * ih / iw
        first = doc.new_page(width, height, index=0)
        image.set_matrix(pdfium.PdfMatrix().scale(width, height))
        first.insert_obj(image)
        first.gen_content()
    doc.save(str(out))
    doc.close()


def source_pages(files):
    """Các "trang" chữ của file nguồn, để nhận ra dòng và địa chỉ web lặp lại."""
    pages = []
    for f in files:
        if f.suffix.lower() == '.epub':
            with zipfile.ZipFile(f) as z:
                _, items, spine = open_epub(z)
                pages += [html_text(z.read(items[i][0])) for i in spine if items[i][0] in z.namelist()]
        elif f.suffix.lower() == '.txt':
            text = txt_paragraphs(read_text(f))
            pages += [text[i:i + 15] for i in range(0, len(text), 15)]
    return pages


def merge(files, outdir, name, formats, progress=lambda m, p: None, cover=('book', 0), clean=None, parts=True):
    files = [Path(f) for f in files]
    if any(f.suffix.lower() == '.mobi' for f in files):
        xuat.find_calibre()
        with tempfile.TemporaryDirectory() as tmp:
            ready = []
            for i, f in enumerate(files):
                if f.suffix.lower() == '.mobi':
                    progress(f'Đang đọc {f.name}...', 0)
                    (Path(tmp) / str(i)).mkdir()
                    f = xuat.as_epub(f, Path(tmp) / str(i))
                ready.append(f)
            return merge(ready, outdir, name, formats, progress, cover, clean, parts)
    if not files or (len(files) < 2 and cover[0] == 'book' and clean is None):
        raise RuntimeError('Cần ít nhất 2 file để ghép (1 file thì chỉ để thay bìa).')
    bad = [f.name for f in files if f.suffix.lower() not in ('.epub', '.txt', '.pdf', '.mobi')]
    if bad:
        raise RuntimeError('Không hỗ trợ: ' + ', '.join(bad))
    all_pdf = all(f.suffix.lower() == '.pdf' for f in files)
    cleaner = None if clean is None else loc.Cleaner(clean, source_pages(files))
    if 'azw3' in formats or 'mobi' in formats or ('pdf' in formats and not all_pdf):
        xuat.find_calibre()
    name = re.sub(r'[<>:"/\\|?*]', '_', name).strip() or f'{Path(files[0]).stem} (ghép)'
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    results, notes = [], []
    mode, value = cover
    strip = mode == 'replace'
    art = None if set(formats) == {'txt'} else pick_cover(files, cover)
    for fmt in formats:
        out = free_path(outdir / f'{name}.{fmt}')
        try:
            if fmt == 'epub':
                merge_epub(files, out, name, progress, art, strip, cleaner, parts)
            elif fmt == 'txt':
                notes += merge_txt(files, out, progress, cleaner, parts)
            elif fmt == 'pdf' and all_pdf:
                merge_pdf(files, out, progress, art if mode != 'book' else None,
                          value if mode == 'book' else 0, strip)  # ghép thẳng, giữ nguyên chất lượng
            else:
                with tempfile.TemporaryDirectory() as tmp:
                    book = Path(tmp) / 'ghep.epub'
                    merge_epub(files, book, name, progress, art, strip, cleaner, parts)
                    progress(f'Đang xuất {fmt.upper()}...', 95)
                    xuat.calibre(book, out)
        except Exception:
            out.unlink(missing_ok=True)
            raise
        results.append(out)
    progress('Đã ghép xong', 100)
    return results, notes
