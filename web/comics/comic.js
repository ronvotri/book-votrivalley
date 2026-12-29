// Xử lý trang truyện và ghi CBZ, EPUB, PDF (cùng quy tắc với truyen.py)
const IMAGE = /\.(jpe?g|png|webp|bmp|gif)$/i, ARCHIVE = /\.(cbz|zip)$/i, INPUT = /\.(jpe?g|png|webp|bmp|gif|cbz|zip|pdf|epub)$/i;
// [cạnh ngắn tối đa, cạnh dài tối đa, chất lượng JPEG]
const PRESETS = { sharp: [1800, 2560, 0.9], small: [1264, 1680, 0.78] };
const collator = new Intl.Collator('vi', { numeric: true, sensitivity: 'base' });
const natural = (a, b) => collator.compare(a, b);
const byPath = (a, b) => {
  const x = a.split('/'), y = b.split('/');
  for (let i = 0; i < Math.min(x.length, y.length); i++) if (x[i] !== y[i]) return natural(x[i], y[i]);
  return x.length - y.length;
};
const esc = s => s.replace(/[\x00-\x1f]/g, '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const safe = s => s.replace(/[\\/:*?"<>|]+/g, ' ').replace(/^[ .]+|[ .]+$/g, '') || 'Truyện';
const stem = n => n.split('/').pop().replace(/\.[^.]+$/, '');

const PDFJS = 'https://cdn.jsdelivr.net/npm/pdfjs-dist@3.11.174/legacy/build/';
function loadPdfjs() {
  if (window.pdfjsLib) return window.pdfjsLib;
  return new Promise((done, fail) => {
    const script = Object.assign(document.createElement('script'), { src: PDFJS + 'pdf.min.js' });
    script.onload = () => { pdfjsLib.GlobalWorkerOptions.workerSrc = PDFJS + 'pdf.worker.min.js'; done(pdfjsLib); };
    script.onerror = () => { script.remove(); fail(new Error('Không tải được bộ đọc PDF, hãy kiểm tra mạng.')); };
    document.head.append(script);
  });
}

// đường dẫn ảnh trong EPUB theo thứ tự đọc
async function epubImages(zip) {
  const read = p => zip.file(p)?.async('string');
  const join = (base, rel) => decodeURIComponent(new URL(rel, 'http://x/' + encodeURI(base)).pathname.slice(1));
  const xml = s => new DOMParser().parseFromString(s, 'application/xml');
  const tags = (doc, name) => [...doc.getElementsByTagNameNS('*', name)];
  const opf = tags(xml(await read('META-INF/container.xml')), 'rootfile')[0].getAttribute('full-path');
  const doc = xml(await read(opf));
  const items = new Map(tags(doc, 'item').map(i => [i.getAttribute('id'), join(opf, i.getAttribute('href'))]));
  const out = [];
  for (const ref of tags(doc, 'itemref')) {
    const page = items.get(ref.getAttribute('idref'));
    const html = page && await read(page);
    if (!html) continue;
    for (const m of html.matchAll(/(?:src|xlink:href)="([^"]+)"/g)) {
      const image = join(page, m[1].replace(/&amp;/g, '&'));
      if (zip.file(image) && IMAGE.test(image) && out.at(-1) !== image) out.push(image);
    }
  }
  return out;
}

/** Từ các file người dùng chọn → trang: { label, volume, bytes(), render? }. */
async function collect(files, skipped) {
  const out = [];
  const sorted = [...files].filter(f => INPUT.test(f.name))
    .sort((a, b) => byPath(a.webkitRelativePath || '', b.webkitRelativePath || '') || natural(a.name, b.name));
  for (const file of sorted) {
    try {
      const parts = (file.webkitRelativePath || '').split('/');
      const folder = parts.length > 2 ? parts[1] : parts.length === 2 ? parts[0] : '';
      const nested = parts.length > 2;  // nằm trong thư mục con: cả thư mục là một tập
      const volume = nested ? folder : null;
      if (ARCHIVE.test(file.name) || /\.epub$/i.test(file.name)) {
        const zip = await JSZip.loadAsync(file);
        const names = /\.epub$/i.test(file.name) ? await epubImages(zip)
          : Object.keys(zip.files).filter(n => IMAGE.test(n) && !n.startsWith('__MACOSX')).sort(byPath);
        for (const name of names) out.push({ label: `${file.name} › ${name.split('/').pop()}`, volume: volume ?? stem(file.name), size: zip.file(name)._data?.uncompressedSize || 0, bytes: () => zip.file(name).async('uint8array') });
      } else if (/\.pdf$/i.test(file.name)) {
        const pdfjs = await loadPdfjs();
        const doc = await pdfjs.getDocument({ data: await file.arrayBuffer(), isEvalSupported: false }).promise;
        for (let i = 0; i < doc.numPages; i++) out.push({ label: `${file.name} › trang ${i + 1}`, volume: volume ?? stem(file.name), size: file.size / doc.numPages, render: async () => {
          const page = await doc.getPage(i + 1), one = page.getViewport({ scale: 1 });
          const viewport = page.getViewport({ scale: Math.min(4, 2600 / Math.max(one.width, one.height)) });
          const canvas = newCanvas(viewport.width, viewport.height);
          await page.render({ canvasContext: canvas.getContext('2d'), viewport }).promise;
          return canvas;
        } });
      } else {
        out.push({ label: parts.length > 1 ? `${parts.at(-2)} / ${file.name}` : file.name, volume: volume ?? (folder || 'Truyện'), size: file.size, bytes: async () => new Uint8Array(await file.arrayBuffer()) });
      }
    } catch (error) {
      console.error(error);
      skipped.push(file.name);
    }
  }
  return out;
}

// ---------- Chia tập thông minh ----------
const TARGET = 300 * 1048576;  // mỗi file cỡ này thì trình duyệt còn đủ bộ nhớ và máy đọc sách mở nhanh
const volumesOf = pages => {
  const groups = new Map();
  for (const p of pages) (groups.get(p.volume) || groups.set(p.volume, []).get(p.volume)).push(p);
  return [...groups.values()];
};
/** Ước dung lượng ra của từng tập: nén thử vài trang rải đều để lấy tỉ lệ, rồi nhân với dung lượng gốc. */
async function volumeSizes(volumes, o) {
  const pages = volumes.flat();
  const picks = pages.length > 8 ? Array.from({ length: 8 }, (_, i) => pages[Math.floor(i * (pages.length - 1) / 7)]) : pages;
  let before = 0, after = 0, count = 0;
  for (const page of picks) {
    try {
      const got = await render(page, o);
      before += got.size;
      after += got.parts.reduce((s, p) => s + p.data.length, 0);
      count++;
    } catch (error) {
      console.error(error);
    }
  }
  if (!count) throw new Error('Không đọc được ảnh nào.');
  return volumes.map(v => v.reduce((s, p) => s + (p.size && before ? p.size * after / before : after / count), 0));
}
const suggestEach = sizes => Math.max(1, Math.floor(TARGET / Math.max(1, sizes.reduce((a, b) => a + b, 0) / sizes.length)));
/** Gộp mỗi `each` tập thành một phần → [[từ tập, đến tập, trang]], đếm tập từ 1. */
const bundle = (volumes, each) => Array.from({ length: Math.ceil(volumes.length / each) }, (_, k) =>
  [k * each + 1, Math.min((k + 1) * each, volumes.length), volumes.slice(k * each, (k + 1) * each).flat()]);
const span = (a, b) => b > a ? `${a}-${b}` : `${a}`;

const newCanvas = (w, h) => Object.assign(document.createElement('canvas'), { width: Math.max(1, Math.round(w)), height: Math.max(1, Math.round(h)) });
const toBytes = (canvas, type, quality) => new Promise((done, fail) => canvas.toBlob(
  async b => b ? done(new Uint8Array(await b.arrayBuffer())) : fail(new Error('Ảnh quá lớn với trình duyệt này.')), type, quality));
const isPng = d => d[0] === 0x89 && d[1] === 0x50;
const isJpeg = d => d[0] === 0xff && d[1] === 0xd8;

// { rộng, cao, số kênh màu, hướng EXIF } của một JPEG
function jpegInfo(d) {
  let rotated = false;
  for (let i = 2; i + 9 < d.length;) {
    if (d[i] !== 0xff) { i++; continue; }
    const marker = d[i + 1], size = d[i + 2] * 256 + d[i + 3];
    if (marker === 0xe1 && d[i + 4] === 0x45 && d[i + 5] === 0x78) {
      const t = i + 10, le = d[t] === 0x49;
      const u16 = p => le ? d[p] + d[p + 1] * 256 : d[p] * 256 + d[p + 1];
      const ifd = t + (le ? u16(t + 4) : u16(t + 6));
      for (let k = 0; k < u16(ifd); k++) if (u16(ifd + 2 + k * 12) === 0x112) rotated = u16(ifd + 10 + k * 12) > 1;
    }
    if (marker >= 0xc0 && marker <= 0xcf && ![0xc4, 0xc8, 0xcc].includes(marker)) {
      return { height: d[i + 5] * 256 + d[i + 6], width: d[i + 7] * 256 + d[i + 8], channels: d[i + 9], rotated };
    }
    i += 2 + size;
  }
  return null;
}

function cut(canvas, x, y, w, h) {
  const out = newCanvas(w, h);
  out.getContext('2d').drawImage(canvas, x, y, w, h, 0, 0, out.width, out.height);
  return out;
}

const grayData = canvas => {
  const d = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data;
  const out = new Uint8Array(canvas.width * canvas.height);
  for (let i = 0; i < out.length; i++) out[i] = d[i * 4] * 0.299 + d[i * 4 + 1] * 0.587 + d[i * 4 + 2] * 0.114;
  return out;
};

// cắt viền trắng hoặc đen đều màu; giữ nguyên nếu cắt quá nhiều
function trim(canvas) {
  const { width: w, height: h } = canvas, gray = grayData(canvas), corner = gray[2 * w + 2] ?? 255;
  if (corner > 25 && corner < 230) return canvas;
  const columns = new Uint32Array(w), rows = new Uint32Array(h);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) if (Math.abs(gray[y * w + x] - corner) > 30) { columns[x]++; rows[y]++; }
  const first = a => a.findIndex(n => n > 2), last = a => a.length - 1 - [...a].reverse().findIndex(n => n > 2);
  let left = first(columns), top = first(rows);
  if (left < 0 || top < 0) return canvas;
  let right = last(columns) + 1, bottom = last(rows) + 1;
  if (right - left < w * 0.6 || bottom - top < h * 0.6) return canvas;
  const pad = Math.max(4, Math.floor(w / 150));
  left = Math.max(0, left - pad); top = Math.max(0, top - pad);
  right = Math.min(w, right + pad); bottom = Math.min(h, bottom + pad);
  return right - left === w && bottom - top === h ? canvas : cut(canvas, left, top, right - left, bottom - top);
}

// cắt dải webtoon dài, ưu tiên cắt ở dòng trống
function slices(canvas) {
  const { width: w, height: h } = canvas;
  if (h <= w * 2.4) return [canvas];
  const gray = grayData(canvas), step = Math.round(w * 1.5), out = [];
  let top = 0;
  while (h - top > step * 1.3) {
    let at = top + step;
    for (let y = top + step; y > top + Math.round(step * 0.65); y -= 4) {
      const row = gray.subarray(y * w, (y + 1) * w);
      let low = 255, high = 0;
      for (const v of row) { if (v < low) low = v; if (v > high) high = v; }
      if (high - low < 12) { at = y; break; }
    }
    out.push(cut(canvas, 0, top, w, at - top));
    top = at;
  }
  out.push(cut(canvas, 0, top, w, h - top));
  return out;
}

function pieces(canvas, o) {
  let parts = o.webtoon ? slices(canvas) : [canvas];
  if (o.split) parts = parts.flatMap(p => {
    if (p.width <= p.height * 1.15) return [p];
    const half = Math.floor(p.width / 2), two = [cut(p, 0, 0, half, p.height), cut(p, half, 0, p.width - half, p.height)];
    return o.rtl ? two.reverse() : two;
  });
  return parts;
}

function makeGray(canvas) {
  const pen = canvas.getContext('2d'), image = pen.getImageData(0, 0, canvas.width, canvas.height), d = image.data;
  for (let i = 0; i < d.length; i += 4) d[i] = d[i + 1] = d[i + 2] = d[i] * 0.299 + d[i + 1] * 0.587 + d[i + 2] * 0.114;
  pen.putImageData(image, 0, 0);
}

async function encode(canvas, o, png) {
  let [short, long, quality] = PRESETS[o.preset] || PRESETS.sharp;
  if (o.crop) canvas = trim(canvas);
  const [maxW, maxH] = canvas.width > canvas.height ? [long, short] : [short, long];
  const k = Math.min(1, maxW / canvas.width, maxH / canvas.height);
  const sized = newCanvas(canvas.width * k, canvas.height * k), pen = sized.getContext('2d');
  pen.fillStyle = 'white';
  pen.fillRect(0, 0, sized.width, sized.height);
  pen.imageSmoothingQuality = 'high';
  pen.drawImage(canvas, 0, 0, sized.width, sized.height);
  if (o.gray) makeGray(sized);
  let data = await toBytes(sized, 'image/jpeg', k < 1 ? quality : 0.92);
  if (png) {  // png = dung lượng gốc: giữ PNG trừ khi JPEG nhẹ hơn hẳn hoặc PNG mới phình to
    const lossless = await toBytes(sized, 'image/png');
    if (data.length > lossless.length * 0.7 && (lossless.length <= png * 1.1 || lossless.length < data.length)) data = lossless;
  }
  return { data, width: sized.width, height: sized.height, shrunk: k < 1 };
}

async function decode(bytes) {
  const image = await createImageBitmap(new Blob([bytes]), { imageOrientation: 'from-image' });
  const canvas = newCanvas(image.width, image.height), pen = canvas.getContext('2d');
  pen.fillStyle = 'white';  // nền trong suốt → trắng
  pen.fillRect(0, 0, canvas.width, canvas.height);
  pen.drawImage(image, 0, 0);
  image.close();
  return canvas;
}

/** Một trang nguồn → { parts, size, canvas }. Ảnh vừa khung và không phải sửa thì giữ nguyên byte gốc. */
async function render(page, o, whole = false) {
  const bytes = page.bytes ? await page.bytes() : null;
  const canvas = bytes ? await decode(bytes) : await page.render();
  const size = bytes ? bytes.length : page.size || 0;
  const split = whole ? [canvas] : pieces(canvas, o);
  const png = bytes && isPng(bytes) ? bytes.length : 0;
  let kept = null;
  if (png) kept = { data: bytes, width: canvas.width, height: canvas.height };
  else if (bytes && isJpeg(bytes)) {
    const info = jpegInfo(bytes);
    if (info && !info.rotated && (info.channels === 1 || info.channels === 3)) kept = { data: bytes, width: info.width, height: info.height, gray: info.channels === 1 };
  }
  const untouched = !!kept && split.length === 1 && split[0] === canvas && (!o.crop || trim(canvas) === canvas);
  const colorOk = !o.gray || (kept && kept.gray);
  if (untouched && colorOk) {
    const [short, long] = PRESETS[o.preset] || PRESETS.sharp;
    if (Math.max(kept.width, kept.height) <= long && Math.min(kept.width, kept.height) <= short) return { parts: [kept], size, canvas };
  }
  const parts = [];
  for (const p of split) parts.push(await encode(p, o, png));
  // thu nhỏ mà nặng hơn ảnh gốc thì giữ ảnh gốc
  if (untouched && colorOk && parts[0].data.length >= kept.data.length) return { parts: [kept], size, canvas };
  return { parts, size, canvas };
}

const ext = d => isPng(d) ? '.png' : '.jpg';
const pad = n => String(n).padStart(4, '0');
const sections = (total, marks) => marks.map(([start, name], k) => [name, start, k + 1 < marks.length ? marks[k + 1][0] : total]);

async function writeCbz(pages, title, rtl, marks = []) {
  const zip = new JSZip();
  const folders = marks.length > 1 ? sections(pages.length, marks).map(([name, a, b], k) => [`${String(k + 1).padStart(2, '0')} ${safe(name)}/`, a, b]) : [['', 0, pages.length]];
  for (const [folder, a, b] of folders) for (let i = a; i < b; i++) zip.file(folder + pad(i + 1) + ext(pages[i].data), pages[i].data);
  zip.file('ComicInfo.xml', `<?xml version="1.0" encoding="utf-8"?>\n<ComicInfo><Title>${esc(title)}</Title><PageCount>${pages.length}</PageCount>${rtl ? '<Manga>YesAndRightToLeft</Manga>' : ''}</ComicInfo>`);
  return zip.generateAsync({ type: 'blob', mimeType: 'application/vnd.comicbook+zip', compression: 'STORE' });
}

async function writeEpub(pages, title, rtl, marks = []) {
  const zip = new JSZip(), t = esc(title), manifest = [], spine = [];
  const xhtml = (head, body) => `<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><meta charset="utf-8"/><title>${t}</title>${head}</head><body${head ? ' style="margin:0;padding:0"' : ''}>${body}</body></html>`;
  zip.file('mimetype', 'application/epub+zip');
  zip.file('META-INF/container.xml', '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>');
  pages.forEach(({ data, width, height }, i) => {
    const n = pad(i + 1), img = n + ext(data), mime = isPng(data) ? 'image/png' : 'image/jpeg';
    zip.file('OEBPS/img/' + img, data);
    zip.file(`OEBPS/p/${n}.xhtml`, xhtml(`<meta name="viewport" content="width=${width}, height=${height}"/>`, `<img src="../img/${img}" alt="${i + 1}" style="width:${width}px;height:${height}px;display:block"/>`));
    manifest.push(`<item id="i${n}" href="img/${img}" media-type="${mime}"${i ? '' : ' properties="cover-image"'}/><item id="p${n}" href="p/${n}.xhtml" media-type="application/xhtml+xml"/>`);
    spine.push(`<itemref idref="p${n}"/>`);
  });
  const toc = marks.length > 1 ? marks : [[0, title]];
  zip.file('OEBPS/nav.xhtml', xhtml('', '<nav epub:type="toc"><ol>' + toc.map(([i, name]) => `<li><a href="p/${pad(i + 1)}.xhtml">${esc(name)}</a></li>`).join('') + '</ol></nav>'));
  zip.file('OEBPS/content.opf', `<?xml version="1.0" encoding="utf-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">urn:uuid:${crypto.randomUUID?.() || Date.now()}</dc:identifier><dc:title>${t}</dc:title><dc:language>vi</dc:language><meta property="dcterms:modified">2026-01-01T00:00:00Z</meta><meta property="rendition:layout">pre-paginated</meta><meta property="rendition:spread">landscape</meta><meta name="cover" content="i0001"/></metadata><manifest><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>${manifest.join('')}</manifest><spine page-progression-direction="${rtl ? 'rtl' : 'ltr'}">${spine.join('')}</spine></package>`);
  return zip.generateAsync({ type: 'blob', mimeType: 'application/epub+zip', compression: 'STORE' });
}

const utf16 = s => 'FEFF' + [...Array(s.length)].map((_, i) => s.charCodeAt(i).toString(16).padStart(4, '0')).join('');

async function writePdf(pages, title, rtl, marks = []) {
  const chunks = [], offsets = [], encoder = new TextEncoder();
  let length = 0;
  const push = data => { const b = typeof data === 'string' ? encoder.encode(data) : data; chunks.push(b); length += b.length; };
  const obj = (n, body, stream) => {
    offsets[n] = length;
    push(`${n} 0 obj\n${body}\n`);
    if (stream) { push('stream\n'); push(stream); push('\nendstream\n'); }
    push('endobj\n');
  };
  push('%PDF-1.5\n');
  const toc = marks.length > 1 ? marks : [], first = 4 + 3 * pages.length;
  obj(1, `<< /Type /Catalog /Pages 2 0 R${rtl ? ' /ViewerPreferences << /Direction /R2L >>' : ''}${toc.length ? ` /Outlines ${first} 0 R /PageMode /UseOutlines` : ''} >>`);
  obj(2, `<< /Type /Pages /Count ${pages.length} /Kids [${pages.map((_, i) => `${4 + 3 * i} 0 R`).join(' ')}] >>`);
  obj(3, `<< /Title <${utf16(title)}> >>`);
  for (const [i, page] of pages.entries()) {
    let data = page.data;
    if (isPng(data)) data = await toBytes(await decode(data), 'image/jpeg', 0.95);
    const { width, height, channels } = jpegInfo(data), n = 4 + 3 * i;
    const w = (width * 0.48).toFixed(2), h = (height * 0.48).toFixed(2);  // 150 dpi
    const draw = `q ${w} 0 0 ${h} 0 0 cm /Im Do Q`;
    obj(n, `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${w} ${h}] /Contents ${n + 1} 0 R /Resources << /XObject << /Im ${n + 2} 0 R >> >> >>`);
    obj(n + 1, `<< /Length ${draw.length} >>`, draw);
    obj(n + 2, `<< /Type /XObject /Subtype /Image /Width ${width} /Height ${height} /ColorSpace ${channels === 1 ? '/DeviceGray' : '/DeviceRGB'} /BitsPerComponent 8 /Filter /DCTDecode /Length ${data.length} >>`, data);
  }
  if (toc.length) {
    obj(first, `<< /Type /Outlines /First ${first + 1} 0 R /Last ${first + toc.length} 0 R /Count ${toc.length} >>`);
    toc.forEach(([page, name], k) => {
      const n = first + 1 + k;
      obj(n, `<< /Title <${utf16(name)}> /Parent ${first} 0 R${k ? ` /Prev ${n - 1} 0 R` : ''}${k + 1 < toc.length ? ` /Next ${n + 1} 0 R` : ''} /Dest [${4 + 3 * page} 0 R /Fit] >>`);
    });
  }
  const start = length, total = offsets.length;
  push(`xref\n0 ${total}\n0000000000 65535 f \n`);
  for (let n = 1; n < total; n++) push(`${String(offsets[n]).padStart(10, '0')} 00000 n \n`);
  push(`trailer\n<< /Size ${total} /Root 1 0 R /Info 3 0 R >>\nstartxref\n${start}\n%%EOF\n`);
  return new Blob(chunks, { type: 'application/pdf' });
}

const WRITERS = { cbz: writeCbz, epub: writeEpub, pdf: writePdf };
