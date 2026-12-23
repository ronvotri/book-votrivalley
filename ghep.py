"""Ghép nhiều file EPUB / TXT / PDF thành một."""
import html, io, posixpath, re, tempfile, uuid, zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, unquote
from xml.etree import ElementTree as ET
import xuat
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


def merge_epub(files, out, title, progress):
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('mimetype', 'application/epub+zip', compress_type=zipfile.ZIP_STORED)
        z.writestr('META-INF/container.xml', '<?xml version="1.0"?><container version="1.0" '
                   'xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile '
                   'full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        book = Book(z)
        for n, f in enumerate(map(Path, files), 1):
            progress(f'Ghép {n}/{len(files)}: {f.name}', (n - 1) * 100 / len(files))
            pre = f'b{n}/'
            if f.suffix.lower() == '.epub':
                with zipfile.ZipFile(f) as src:
                    base, items, spine = open_epub(src)
                    used = {items[i][0] for i in spine}
                    rel = lambda p: pre + (posixpath.relpath(p, base or '.')).replace('../', '_up/')
                    first = None
                    for ident, (path, kind, props) in items.items():
                        if kind == 'application/x-dtbncx+xml' or 'nav' in props.split() or path not in src.namelist():
                            continue
                        if path not in used:
                            book.add(rel(path), src.read(path), kind, props=props.replace('cover-image', '').strip())
                    for ident in spine:
                        path, kind, props = items[ident]
                        if path in src.namelist():
                            book.add(rel(path), src.read(path), kind, spine=True,
                                     props=props.replace('nav', '').strip())
                            first = first or rel(path)
                    sub = [(t, rel(p) + ('#' + frag if frag else '')) for t, p, frag in epub_toc(src, items)
                           if p in used]
                    if first:
                        book.toc.append((f.stem, first, sub))
            elif f.suffix.lower() == '.txt':
                body = ''.join(f'<p>{e(p)}</p>' for p in txt_paragraphs(read_text(f)))
                book.add(pre + 'text.xhtml', page(f.stem, f'<h1>{e(f.stem)}</h1>{body}'),
                         'application/xhtml+xml', spine=True)
                book.toc.append((f.stem, pre + 'text.xhtml', []))
            else:
                body = [f'<h1>{e(f.stem)}</h1>']
                for i, (kind, data) in enumerate(pdf_pages(f)):
                    if kind == 'text':
                        body += [f'<p>{e(p)}</p>' for p in data]
                    else:
                        book.add(f'{pre}p{i}.jpg', data, 'image/jpeg')
                        body.append(f'<div><img src="p{i}.jpg" alt="Trang {i + 1}" style="max-width:100%"/></div>')
                book.add(pre + 'text.xhtml', page(f.stem, ''.join(body)), 'application/xhtml+xml', spine=True)
                book.toc.append((f.stem, pre + 'text.xhtml', []))
        if not book.spine:
            raise RuntimeError('Không có nội dung nào để ghép.')
        book.close(title)


def merge_txt(files, out, progress):
    parts, notes = [], []
    for n, f in enumerate(map(Path, files), 1):
        progress(f'Ghép {n}/{len(files)}: {f.name}', (n - 1) * 100 / len(files))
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
    out.write_text('\n\n'.join(parts) + '\n', encoding='utf-8-sig')
    return notes


def merge_pdf(files, out, progress):
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument.new()
    for n, f in enumerate(files, 1):
        progress(f'Ghép PDF {n}/{len(files)}', (n - 1) * 100 / len(files))
        src = pdfium.PdfDocument(str(f))
        doc.import_pages(src)
        src.close()
    doc.save(str(out))
    doc.close()


def merge(files, outdir, name, formats, progress=lambda m, p: None):
    files = [Path(f) for f in files]
    if len(files) < 2:
        raise RuntimeError('Cần ít nhất 2 file để ghép.')
    bad = [f.name for f in files if f.suffix.lower() not in ('.epub', '.txt', '.pdf')]
    if bad:
        raise RuntimeError('Không hỗ trợ: ' + ', '.join(bad))
    all_pdf = all(f.suffix.lower() == '.pdf' for f in files)
    if 'azw3' in formats or ('pdf' in formats and not all_pdf):
        xuat.find_calibre()
    name = re.sub(r'[<>:"/\\|?*]', '_', name).strip() or f'{Path(files[0]).stem} (ghép)'
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    results, notes = [], []
    for fmt in formats:
        out = free_path(outdir / f'{name}.{fmt}')
        try:
            if fmt == 'epub':
                merge_epub(files, out, name, progress)
            elif fmt == 'txt':
                notes += merge_txt(files, out, progress)
            elif fmt == 'pdf' and all_pdf:
                merge_pdf(files, out, progress)  # ghép thẳng, giữ nguyên chất lượng
            else:
                with tempfile.TemporaryDirectory() as tmp:
                    book = Path(tmp) / 'ghep.epub'
                    merge_epub(files, book, name, progress)
                    progress(f'Đang xuất {fmt.upper()}...', 95)
                    xuat.calibre(book, out)
        except Exception:
            out.unlink(missing_ok=True)
            raise
        results.append(out)
    progress('Đã ghép xong', 100)
    return results, notes
