"""Xử lý ảnh truyện và xuất CBZ, EPUB, PDF, AZW3."""
import hashlib
import io, os, posixpath, re, shutil, subprocess, tempfile, threading, uuid, zipfile, zlib
from html import escape, unescape
from pathlib import Path
from urllib.parse import unquote
import pypdfium2
from PIL import Image, ImageChops, ImageFilter, ImageOps

Image.MAX_IMAGE_PIXELS = 400_000_000  # trang webtoon rất dài
IMAGES = ('.jpg', '.jpeg', '.png', '.webp', '.bmp', '.gif', '.tif', '.tiff')
ARCHIVES = ('.cbz', '.zip')
INPUTS = IMAGES + ARCHIVES + ('.pdf', '.epub', '.mobi')
PDF_LOCK = threading.Lock()  # pdfium không chạy song song được
# tên mức nén: (rộng tối đa, cao tối đa, chất lượng JPEG)
SHARP, SMALL = 'Giữ nét (nên dùng)', 'Thu nhỏ cho nhẹ'
PRESETS = {SHARP: (1800, 2560, 90), SMALL: (1264, 1680, 78)}
PNG = b'\x89PNG\r\n\x1a\n'


def natural(name):
    """Sắp 2 đứng trước 10."""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)', str(name))]


def epub_images(path):
    """Ảnh trong EPUB theo đúng thứ tự trang."""
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        opf = re.search(r'full-path="([^"]+)"', z.read('META-INF/container.xml').decode('utf-8', 'replace')).group(1)
        text, base = z.read(opf).decode('utf-8', 'replace'), posixpath.dirname(opf)
        attr = lambda tag, key: (re.search(rf'\b{key}="([^"]*)"', tag) or [None, ''])[1]
        files = {attr(t, 'id'): posixpath.normpath(posixpath.join(base, unquote(unescape(attr(t, 'href')))))
                 for t in re.findall(r'<(?:opf:)?item\s[^>]*>', text)}
        out = []
        for ref in re.findall(r'<(?:opf:)?itemref\s[^>]*>', text):
            page = files.get(attr(ref, 'idref'))
            if not page or page not in names:
                continue
            body = z.read(page).decode('utf-8', 'replace')
            for src in re.findall(r'(?:src|xlink:href)="([^"]+)"', body):
                img = posixpath.normpath(posixpath.join(posixpath.dirname(page), unquote(unescape(src))))
                if img in names and img.lower().endswith(IMAGES) and (not out or out[-1] != img):
                    out.append(img)
    return out or sorted((n for n in names if n.lower().endswith(IMAGES)), key=natural)


def collect(paths, skipped=None):
    """Từ ảnh, PDF, CBZ/ZIP, EPUB, thư mục (kể cả thư mục con) → danh sách trang.

    Mỗi trang là (đường dẫn, None | tên trong file nén | số trang PDF).
    File không mở được thì bỏ qua và ghi tên vào skipped.
    """
    out = []
    for p in map(Path, paths):
        if p.suffix.lower() == '.mobi' and p.is_file():
            find_calibre()  # thiếu Calibre thì báo rõ, đừng lặng lẽ bỏ qua file
        try:
            if p.suffix.lower() == '.mobi' and p.is_file():
                epub = mobi_epub(p)
                out += [(str(epub), n) for n in epub_images(epub)]
            elif p.is_dir():
                # xếp theo từng cấp thư mục: Chap 2 đứng trước Chap 10
                out += collect(sorted((f for f in p.rglob('*') if f.is_file() and f.suffix.lower() in INPUTS),
                                      key=lambda f: [natural(part) for part in f.relative_to(p).parts]), skipped)
            elif p.suffix.lower() in ARCHIVES:
                with zipfile.ZipFile(p) as z:
                    names = [n for n in z.namelist() if n.lower().endswith(IMAGES) and not n.startswith('__MACOSX')]
                out += [(str(p), n) for n in sorted(names, key=natural)]
            elif p.suffix.lower() == '.epub':
                out += [(str(p), n) for n in epub_images(p)]
            elif p.suffix.lower() == '.pdf':
                with PDF_LOCK:
                    doc = pypdfium2.PdfDocument(str(p))
                    out += [(str(p), i) for i in range(len(doc))]
                    doc.close()
            elif p.suffix.lower() in IMAGES:
                out.append((str(p), None))
        except Exception as ex:
            if skipped is None:
                raise ValueError(f'{p.name}: không mở được file này.') from ex
            skipped.append(p.name)
    return out


def mobi_epub(path):
    """MOBI → EPUB cùng tên trong thư mục tạm; giữ lại để các trang còn đọc được."""
    stat = path.stat()
    key = hashlib.md5(f'{path.resolve()}|{stat.st_size}|{stat.st_mtime_ns}'.encode()).hexdigest()
    target = Path(tempfile.gettempdir()) / 'VotriValley' / 'mobi' / key / f'{path.stem}.epub'
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        args = [find_calibre(), str(path), str(target), '--no-default-epub-cover']
        r = subprocess.run(args, capture_output=True, stdin=subprocess.DEVNULL,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if r.returncode or not target.exists():
            target.unlink(missing_ok=True)
            raise ValueError(f'{path.name}: Calibre không đọc được file này.')
    return target


def page_name(page):
    path, member = page
    name = Path(path).name
    return name if member is None else f'{name} › {f"trang {member + 1}" if isinstance(member, int) else member}'


def volume_of(page, roots=()):
    """Tên tập của một trang: thư mục con trực tiếp của thư mục đã chọn, hoặc tên file PDF/CBZ/EPUB."""
    path, member = Path(page[0]), page[1]
    for root in map(Path, roots):
        if path.is_relative_to(root):
            parts = path.relative_to(root).parts
            if len(parts) > 1:
                return parts[0]
            break
    return path.stem if member is not None else path.parent.name


def volumes(pages, roots):
    """Chia trang thành tập theo thư mục con trực tiếp của thư mục đã chọn → [(tên, trang)]."""
    groups = {}
    for page in pages:
        groups.setdefault(volume_of(page, roots), []).append(page)
    return list(groups.items())


TARGET = 700 * 1024 ** 2  # mỗi file cỡ này thì máy đọc sách còn mở ổn
RISKY = 3500 * 1024 ** 2  # gần mốc 4 GB, nhiều trình đọc không mở nổi


def volume_sizes(books, o):
    """Ước dung lượng ra của từng tập: nén thử vài trang rải đều để lấy tỉ lệ, rồi nhân với dung lượng gốc."""
    pages = [p for _, part in books for p in part]
    picks = [pages[i * (len(pages) - 1) // 7] for i in range(8)] if len(pages) > 8 else pages
    before = after = count = 0
    for page in picks:
        try:
            parts, size, _ = render(page, o)
        except Exception:
            continue
        before, after, count = before + size, after + sum(len(d) for d, *_ in parts), count + 1
    if not count:
        raise ValueError('Không đọc được ảnh để xem thử.')
    zips, sizes = {}, []
    for _, part in books:
        total = 0
        for path, member in part:
            if member is None:
                total += os.path.getsize(path) * after / max(1, before)
            elif isinstance(member, str):
                if path not in zips:
                    with zipfile.ZipFile(path) as z:
                        zips[path] = {i.filename: i.file_size for i in z.infolist()}
                total += zips[path].get(member, 0) * after / max(1, before)
            else:
                total += after / count  # trang PDF: lấy trung bình
        sizes.append(total)
    return sizes


def suggest(sizes):
    """Số tập nên gộp vào mỗi file."""
    return max(1, int(TARGET // max(1, sum(sizes) / len(sizes))))


def bundle(books, each):
    """Gộp mỗi `each` tập thành một phần → [(từ tập, đến tập, trang)], đếm tập từ 1."""
    return [(i + 1, min(i + each, len(books)), [p for _, part in books[i:i + each] for p in part])
            for i in range(0, len(books), each)]


def load(page):
    path, member = page
    if isinstance(member, int):
        with PDF_LOCK:
            doc = pypdfium2.PdfDocument(path)
            sheet = doc[member]
            im = sheet.render(scale=min(4, 2600 / max(sheet.get_size()))).to_pil().convert('RGB')
            size = os.path.getsize(path) // len(doc)  # ước lượng dung lượng gốc mỗi trang
            doc.close()
        return im, size
    if member is None:
        data = Path(path).read_bytes()
    else:
        with zipfile.ZipFile(path) as z:
            data = z.read(member)
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
    if im.mode in ('RGBA', 'LA', 'P', 'PA'):  # nền trong suốt → trắng
        im = im.convert('RGBA')
        white = Image.new('RGBA', im.size, 'white')
        im = Image.alpha_composite(white, im)
    return im.convert('L' if im.mode in ('L', '1') else 'RGB'), len(data)


def trim(im):
    """Cắt viền trắng hoặc đen đều màu; giữ nguyên nếu cắt quá nhiều."""
    gray = im.convert('L')
    corner = gray.getpixel((2, 2)) if min(gray.size) > 4 else 255
    if 25 < corner < 230:
        return im
    diff = ImageChops.difference(gray, Image.new('L', gray.size, corner)).point(lambda v: 255 if v > 30 else 0)
    box = diff.filter(ImageFilter.MedianFilter(3)).getbbox()
    if not box or box[2] - box[0] < im.width * .6 or box[3] - box[1] < im.height * .6:
        return im
    pad = max(4, im.width // 150)
    return im.crop((max(0, box[0] - pad), max(0, box[1] - pad), min(im.width, box[2] + pad), min(im.height, box[3] + pad)))


def slices(im):
    """Cắt dải webtoon dài thành từng trang, ưu tiên cắt ở dòng trống."""
    if im.height <= im.width * 2.4:
        return [im]
    gray = im.convert('L')
    step, top, out = round(im.width * 1.5), 0, []
    while im.height - top > step * 1.3:
        cut = top + step
        for y in range(top + step, top + round(step * .65), -4):
            low, high = gray.crop((0, y, im.width, y + 2)).getextrema()
            if high - low < 12:
                cut = y
                break
        out.append(im.crop((0, top, im.width, cut)))
        top = cut
    out.append(im.crop((0, top, im.width, im.height)))
    return out


def pieces(im, o):
    parts = slices(im) if o.get('webtoon') else [im]
    if o.get('split'):
        halves = []
        for p in parts:
            if p.width > p.height * 1.15:  # trang đôi
                two = [p.crop((0, 0, p.width // 2, p.height)), p.crop((p.width // 2, 0, p.width, p.height))]
                halves += two[::-1] if o.get('rtl') else two
            else:
                halves.append(p)
        parts = halves
    return parts


def encode(im, o, tables=None, png=False):
    """Một trang → (bytes ảnh, rộng, cao). tables: bảng nén của JPEG gốc; png: ảnh gốc là PNG."""
    w, h, quality = PRESETS.get(o.get('preset'), PRESETS[SHARP])
    if o.get('crop'):
        im = trim(im)
    if o.get('gray'):
        im = im.convert('L')  # chỉ bỏ màu, không chỉnh tương phản hay làm nét
    if im.width > im.height:  # trang ngang: đổi khung
        w, h = h, w
    buf = io.BytesIO()
    if im.width > w or im.height > h:
        im = ImageOps.contain(im, (w, h), Image.LANCZOS)
        im.save(buf, 'JPEG', quality=quality, optimize=True)
    elif tables:  # không thu nhỏ: lưu đúng mức nén của ảnh gốc để không hỏng thêm, không phình ra
        im.save(buf, 'JPEG', qtables=[tables[0]] if im.mode == 'L' else tables, optimize=True)
    else:
        im.save(buf, 'JPEG', quality=92, optimize=True)
    data = buf.getvalue()
    if png:  # giữ PNG, trừ khi JPEG nhẹ hơn hẳn
        lossless = io.BytesIO()
        im.save(lossless, 'PNG', optimize=True)
        if len(data) > len(lossless.getvalue()) * .7:
            data = lossless.getvalue()
    return data, im.width, im.height


def raw_bytes(page):
    path, member = page
    if member is None:
        return Path(path).read_bytes()
    with zipfile.ZipFile(path) as z:
        return z.read(member)


def original(page):
    """Ảnh gốc (JPEG hoặc PNG) nếu chép thẳng được, không phải xử lý lại; ngược lại None."""
    path, member = page
    data = None
    if not isinstance(member, int):
        data = raw_bytes(page)
    else:
        with PDF_LOCK:
            doc = pypdfium2.PdfDocument(path)
            sheet = doc[member]
            found = list(sheet.get_objects(filter=[pypdfium2.raw.FPDF_PAGEOBJ_IMAGE]))
            if len(found) == 1 and not sheet.get_rotation() and found[0].get_filters() == ['DCTDecode']:
                data = bytes(found[0].get_data(decode_simple=False))
            doc.close()
    if not data or not (data[:2] == b'\xff\xd8' or data[:8] == PNG):
        return None
    with Image.open(io.BytesIO(data)) as im:
        modes = ('1', 'L', 'RGB', 'P') if im.format == 'PNG' else ('L', 'RGB')
        if im.mode not in modes or 'transparency' in im.info or im.getexif().get(274, 1) != 1:
            return None
        return data, im.width, im.height


def render(source, o, whole=False):
    """Một ảnh nguồn → (các trang, dung lượng gốc, ảnh gốc). whole: ảnh bìa, không cắt đôi."""
    im, size = load(source)
    parts = [im] if whole else pieces(im, o)
    kept = original(source)
    tables, png, untouched, gray = None, False, False, False
    if not isinstance(source[1], int):
        png = raw_bytes(source)[:8] == PNG
    if kept:
        with Image.open(io.BytesIO(kept[0])) as k:
            tables = dict(getattr(k, 'quantization', {}))
            gray = k.mode in ('1', 'L')
        # ảnh đã vừa khung và không có gì phải sửa: chép nguyên file gốc, không mất chút chất lượng nào
        w, h, _ = PRESETS.get(o.get('preset'), PRESETS[SHARP])
        fits = max(kept[1:]) <= max(w, h) and min(kept[1:]) <= min(w, h)
        untouched = len(parts) == 1 and (not o.get('crop') or trim(parts[0]).size == parts[0].size)
        if fits and untouched and (not o.get('gray') or gray):
            if png:  # PNG kiểu ảnh chụp: JPEG nhẹ hơn hẳn thì dùng JPEG
                other = encode(parts[0], o)
                if len(other[0]) < len(kept[0]) * .7:
                    return [other], size, im
            return [kept], size, im
    out = [encode(p, o, tables, png) for p in parts]
    # thu nhỏ mà nặng hơn ảnh gốc (hay gặp với tranh nét đen trắng) thì giữ ảnh gốc
    if kept and untouched and (not o.get('gray') or gray) and len(out[0][0]) >= len(kept[0]):
        return [kept], size, im
    return out, size, im


def suffix(data):
    return '.png' if data[:8] == PNG else '.jpg'


def safe(name):
    return re.sub(r'[\\/:*?"<>|]+', ' ', name).strip(' .') or 'Truyện'


def sections(total, marks):
    """[(tên, từ trang, đến trang)] theo các mốc đầu tập."""
    ends = [i for i, _ in marks[1:]] + [total]
    return [(name, start, end) for (start, name), end in zip(marks, ends)]


def write_cbz(path, pages, title, rtl, marks=()):
    info = (f'<?xml version="1.0" encoding="utf-8"?>\n<ComicInfo><Title>{escape(title)}</Title>'
            f'<PageCount>{len(pages)}</PageCount>' + ('<Manga>YesAndRightToLeft</Manga>' if rtl else '') + '</ComicInfo>')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_STORED) as z:  # JPEG đã nén, không nén lại
        if len(marks) > 1:  # mỗi tập một thư mục, đa số trình đọc hiện thành mục lục
            folders = [(f'{k:02d} {safe(name)}/', start, end) for k, (name, start, end) in enumerate(sections(len(pages), marks), 1)]
        else:
            folders = [('', 0, len(pages))]
        for folder, start, end in folders:
            for i in range(start, end):
                z.write(pages[i][0], f'{folder}{i + 1:04d}{pages[i][0].suffix}')
        z.writestr('ComicInfo.xml', info)


def write_epub(path, pages, title, rtl, marks=()):
    """EPUB 3 dạng trang cố định."""
    t = escape(title)
    bare = ' style="margin:0;padding:0"'
    xhtml = lambda head, body: ('<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n<html xmlns="http://www.w3.org/1999/xhtml" '
                                f'xmlns:epub="http://www.idpf.org/2007/ops"><head><meta charset="utf-8"/><title>{t}</title>{head}</head>'
                                f'<body{bare if head else ""}>{body}</body></html>')
    manifest, spine = [], []
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_STORED) as z:
        z.writestr('mimetype', 'application/epub+zip')
        z.writestr('META-INF/container.xml', '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                   '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        for i, (f, w, h) in enumerate(pages, 1):
            n = f'{i:04d}'
            img, mime = n + f.suffix, 'image/png' if f.suffix == '.png' else 'image/jpeg'
            z.write(f, f'OEBPS/img/{img}')
            z.writestr(f'OEBPS/p/{n}.xhtml', xhtml(f'<meta name="viewport" content="width={w}, height={h}"/>',
                       f'<img src="../img/{img}" alt="Trang {i}" style="width:{w}px;height:{h}px;display:block"/>'))
            cover = ' properties="cover-image"' if i == 1 else ''
            manifest.append(f'<item id="i{n}" href="img/{img}" media-type="{mime}"{cover}/>'
                            f'<item id="p{n}" href="p/{n}.xhtml" media-type="application/xhtml+xml"/>')
            spine.append(f'<itemref idref="p{n}"/>')
        z.writestr('OEBPS/nav.xhtml', xhtml('', '<nav epub:type="toc"><ol>' + ''.join(f'<li><a href="p/{i + 1:04d}.xhtml">{escape(n)}</a></li>'
                   for i, n in (marks if len(marks) > 1 else [(0, title)])) + '</ol></nav>'))
        z.writestr('OEBPS/content.opf',
                   '<?xml version="1.0" encoding="utf-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">'
                   f'<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">urn:uuid:{uuid.uuid4()}</dc:identifier>'
                   f'<dc:title>{t}</dc:title><dc:language>vi</dc:language><meta property="dcterms:modified">2026-01-01T00:00:00Z</meta>'
                   '<meta property="rendition:layout">pre-paginated</meta><meta property="rendition:spread">landscape</meta>'
                   '<meta name="cover" content="i0001"/></metadata><manifest><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>'
                   + ''.join(manifest) + f'</manifest><spine page-progression-direction="{"rtl" if rtl else "ltr"}">' + ''.join(spine) + '</spine></package>')


def write_pdf(path, pages, title, rtl, marks=()):
    """PDF nhúng thẳng JPEG, không nén lại; PNG nén không mất nét."""
    offsets = {}
    with open(path, 'wb') as out:
        def obj(n, body, stream=None):
            offsets[n] = out.tell()
            out.write(f'{n} 0 obj\n{body}\n'.encode('latin-1'))
            if stream is not None:
                out.write(b'stream\n' + stream + b'\nendstream\n')
            out.write(b'endobj\n')

        out.write(b'%PDF-1.5\n%\xe2\xe3\xcf\xd3\n')
        kids = ' '.join(f'{4 + 3 * i} 0 R' for i in range(len(pages)))
        direction = ' /ViewerPreferences << /Direction /R2L >>' if rtl else ''
        toc = list(marks) if len(marks) > 1 else []
        first = 4 + 3 * len(pages)
        outline = f' /Outlines {first} 0 R /PageMode /UseOutlines' if toc else ''
        obj(1, f'<< /Type /Catalog /Pages 2 0 R{direction}{outline} >>')
        obj(2, f'<< /Type /Pages /Count {len(pages)} /Kids [{kids}] >>')
        obj(3, f'<< /Title <FEFF{title.encode("utf-16-be").hex()}> >>')
        for i, (f, w, h) in enumerate(pages):
            data = Path(f).read_bytes()
            bits, codec = 8, '/DCTDecode'
            with Image.open(io.BytesIO(data)) as im:
                if im.format == 'PNG':
                    im = im if im.mode in ('1', 'L', 'RGB') else im.convert('RGB')
                    bits, codec = 1 if im.mode == '1' else 8, '/FlateDecode'
                    data = zlib.compress(im.tobytes(), 9)
                space = '/DeviceRGB' if im.mode == 'RGB' else '/DeviceGray'
            n = 4 + 3 * i
            pw, ph = w * .48, h * .48  # 150 dpi
            draw = f'q {pw:.2f} 0 0 {ph:.2f} 0 0 cm /Im Do Q'.encode()
            obj(n, f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {pw:.2f} {ph:.2f}] /Contents {n + 1} 0 R '
                   f'/Resources << /XObject << /Im {n + 2} 0 R >> >> >>')
            obj(n + 1, f'<< /Length {len(draw)} >>', draw)
            obj(n + 2, f'<< /Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace {space} '
                       f'/BitsPerComponent {bits} /Filter {codec} /Length {len(data)} >>', data)
        if toc:
            obj(first, f'<< /Type /Outlines /First {first + 1} 0 R /Last {first + len(toc)} 0 R /Count {len(toc)} >>')
            for k, (page, name) in enumerate(toc):
                n = first + 1 + k
                prev = f' /Prev {n - 1} 0 R' if k else ''
                after = f' /Next {n + 1} 0 R' if k + 1 < len(toc) else ''
                obj(n, f'<< /Title <FEFF{name.encode("utf-16-be").hex()}> /Parent {first} 0 R{prev}{after} '
                       f'/Dest [{4 + 3 * page} 0 R /Fit] >>')
        start, total = out.tell(), len(offsets) + 1
        out.write(f'xref\n0 {total}\n0000000000 65535 f \n'.encode())
        out.write(''.join(f'{offsets[n]:010d} 00000 n \n' for n in range(1, total)).encode())
        out.write(f'trailer\n<< /Size {total} /Root 1 0 R /Info 3 0 R >>\nstartxref\n{start}\n%%EOF\n'.encode())


def calibre_path():
    for p in (shutil.which('ebook-convert'), os.path.expandvars(r'%ProgramFiles%\Calibre2\ebook-convert.exe'),
              os.path.expandvars(r'%LOCALAPPDATA%\Programs\Calibre2\ebook-convert.exe')):
        if p and os.path.isfile(p):
            return p
    return None


def find_calibre():
    path = calibre_path()
    if path:
        return path
    raise RuntimeError('AZW3 / MOBI cần cài Calibre (miễn phí, tại calibre-ebook.com).')


CALIBRE_PAGE = 'https://calibre-ebook.com/download_windows'


def install_calibre():
    """Cài Calibre bằng winget, công cụ cài đặt của Windows. → True nếu cài xong."""
    try:
        subprocess.run([shutil.which('winget') or 'winget', 'install', '--id', 'calibre.calibre', '-e', '--source', 'winget',
                        '--accept-source-agreements', '--accept-package-agreements', '--disable-interactivity'],
                       capture_output=True, stdin=subprocess.DEVNULL,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except OSError:
        return False  # máy không có winget
    return bool(calibre_path())


def write_azw3(path, cbz, title, rtl):
    """AZW3 hoặc MOBI, tùy đuôi file."""
    args = [find_calibre(), str(cbz), str(path), '--no-process', '--dont-add-comic-pages-to-toc', '--title', title]
    if Path(path).suffix == '.mobi':
        args += ['--mobi-file-type', 'both']
    if rtl:
        args.append('--right2left')
    r = subprocess.run(args, capture_output=True, stdin=subprocess.DEVNULL,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if r.returncode or not Path(path).exists():
        raise RuntimeError(f'Calibre không xuất được {Path(path).suffix[1:].upper()}: ' + r.stderr.decode('utf-8', 'replace')[-400:])


def write_cbc(path, pages, title, rtl, marks):
    """CBC của Calibre: nhiều CBZ kèm comics.txt, mỗi tập thành một mục trong mục lục."""
    lines = []
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_STORED) as z:
        for k, (name, start, end) in enumerate(sections(len(pages), marks), 1):
            part = path.with_name(f'{k}.cbz')
            write_cbz(part, pages[start:end], name, rtl)
            z.write(part, part.name)
            lines.append(f'{part.name}:{name.replace(":", " -")}')
        z.writestr('comics.txt', '\n'.join(lines))


def free(folder, name, ext):
    """Không ghi đè file đã có."""
    p, i = folder / f'{name}{ext}', 2
    while p.exists():
        p, i = folder / f'{name} ({i}){ext}', i + 1
    return p


def convert(pages, outdir, title, formats, o, cover=None, progress=lambda m, p: None, skipped=None, groups=None):
    """→ (các file đã lưu, dung lượng ảnh gốc, số trang). Ảnh hỏng được bỏ qua, ghi tên vào skipped."""
    if not pages:
        raise ValueError('Chưa có ảnh nào.')
    if not formats:
        raise ValueError('Chưa chọn định dạng đầu ra.')
    if 'azw3' in formats or 'mobi' in formats:
        find_calibre()
    name = re.sub(r'[\\/:*?"<>|]+', ' ', title).strip(' .') or 'Truyện'
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    before, done = 0, []
    skipped = [] if skipped is None else skipped
    marks, last = [], None  # trang bắt đầu của từng tập, để làm mục lục
    with tempfile.TemporaryDirectory() as tmp:
        sources = ([(str(cover), None)] if cover else []) + list(pages)
        for i, src in enumerate(sources):
            progress(f'Xử lý ảnh {i + 1}/{len(sources)}', 85 * i / len(sources))
            try:
                parts, size, _ = render(src, o, bool(cover) and i == 0)
            except Exception:
                skipped.append(page_name(src))
                continue
            before += size
            if groups and not (cover and i == 0):
                group = groups[i - bool(cover)]
                if group != last:
                    marks.append((len(done) if marks else 0, group))
                    last = group
            for data, w, h in parts:
                f = Path(tmp) / f'{len(done):05d}{suffix(data)}'
                f.write_bytes(data)
                done.append((f, w, h))
        if not done:
            raise ValueError('Không đọc được ảnh nào: ' + ', '.join(skipped[:5]))
        results = export(done, outdir, name, title, formats, bool(o.get('rtl')), tmp, progress, marks)
    return results, before, len(done)


def export(done, outdir, name, title, formats, rtl, tmp, progress, marks=()):
    results = []
    for n, kind in enumerate(formats):
        progress(f'Đang tạo {kind.upper()}...', 85 + 14 * n / len(formats))
        out = free(outdir, name, '.' + kind)
        if kind in ('azw3', 'mobi'):
            if len(marks) > 1:
                source = Path(tmp) / 'azw3.cbc'
                write_cbc(source, done, title, rtl, marks)
            else:
                source = Path(tmp) / 'azw3.cbz'
                write_cbz(source, done, title, rtl)
            write_azw3(out, source, title, rtl)
        else:
            {'cbz': write_cbz, 'epub': write_epub, 'pdf': write_pdf}[kind](out, done, title, rtl, marks)
        results.append(out)
    return results


NEW_COVER, KEEP_VOLUME, REPLACE = 'Chèn bìa mới', 'Lấy bìa của một tập', 'Bỏ bìa các tập, dùng bìa mới'


def merge(books, outdir, title, formats, mode=KEEP_VOLUME, volume=0, art=None, rtl=False, progress=lambda m, p: None, skipped=None, toc=True):
    """Ghép nhiều truyện (CBZ, EPUB, PDF) thành một; giữ nguyên ảnh trang, không nén lại nếu được."""
    if len(books) < 2:
        raise ValueError('Thêm ít nhất 2 tập để ghép.')
    if not formats:
        raise ValueError('Chưa chọn định dạng đầu ra.')
    if mode != KEEP_VOLUME and not art:
        raise ValueError('Chưa chọn ảnh bìa mới.')
    if 'azw3' in formats or 'mobi' in formats:
        find_calibre()
    volumes = [collect([b]) for b in books]
    for book, pages in zip(books, volumes):
        if not pages:
            raise ValueError(f'Không thấy trang ảnh nào trong {Path(book).name}.')
    if mode == REPLACE:
        volumes = [v[1:] for v in volumes]  # trang đầu của mỗi tập là bìa
    pages = [p for v in volumes for p in v]
    owner = {p: Path(b).stem for b, v in zip(books, volumes) for p in v}
    if mode == KEEP_VOLUME:
        start = sum(len(v) for v in volumes[:volume])
        pages.insert(0, pages.pop(start))
    else:
        pages.insert(0, (str(art), None))
    name = re.sub(r'[\\/:*?"<>|]+', ' ', title).strip(' .') or 'Truyện'
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    done, marks, last = [], [], None
    with tempfile.TemporaryDirectory() as tmp:
        for i, page in enumerate(pages):
            progress(f'Ghép trang {i + 1}/{len(pages)}', 85 * i / len(pages))
            try:
                im = load(page)[0]  # mở thử để chắc ảnh không hỏng
                got = original(page)
                if not got:
                    buf = io.BytesIO()
                    im.save(buf, 'JPEG', quality=90, optimize=True)
                    got = buf.getvalue(), im.width, im.height
            except Exception:
                if skipped is not None:
                    skipped.append(page_name(page))
                continue
            group = owner.get(page)
            if group and i and group != last:  # trang đầu là bìa, thuộc tập đầu tiên
                marks.append((len(done) if marks else 0, group))
                last = group
            f = Path(tmp) / f'{len(done):05d}{suffix(got[0])}'
            f.write_bytes(got[0])
            done.append((f, *got[1:]))
        results = export(done, outdir, name, title, formats, rtl, tmp, progress, marks if toc else ())
    return results, len(done)


def estimate(pages, o):
    """Thử tối đa 3 trang để đoán dung lượng: (ảnh gốc, ảnh sau, byte trước, byte dự kiến)."""
    picks = sorted({0, len(pages) // 2, len(pages) - 1}) if len(pages) > 1 else [0]
    before = after = count = 0
    first = None
    for k in picks:
        try:
            parts, size, im = render(pages[k], o)
        except Exception:
            continue
        before += size
        after += sum(len(d) for d, *_ in parts)
        count += 1
        if k == len(pages) // 2 or first is None:
            first = (im, Image.open(io.BytesIO(parts[0][0])))
    if not first:
        raise ValueError('Không đọc được ảnh để xem thử.')
    return first[0], first[1], before * len(pages) // count, after * len(pages) // count


def human(n):
    return f'{n / 1048576:.1f} MB' if n >= 1048576 else f'{max(1, round(n / 1024))} KB'
