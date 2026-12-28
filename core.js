// Dọn chữ OCR, ghi và ghép EPUB (dùng JSZip).
const END = /[.!?:”"…]\W{0,3}$/;
const BULLET = /^([+•*❖-]\s|\d{1,2}[.)]\s|—)/;
const esc = s => s.replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g, '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const isCaps = s => { const l = s.match(/\p{L}/gu) || []; return l.length > 3 && l.filter(c => c !== c.toLowerCase()).length > l.length * 0.85; };

function stripHeader(text) {
  const lines = text.trim().split('\n').map(l => l.trim());
  if (lines.length > 1 && lines[0].length < 70 && /^\W*\d{1,4}\b|\b\d{1,4}\W*$/.test(lines[0])) lines.shift();
  while (lines.length && /^\W*\d{0,4}\W*$/.test(lines.at(-1))) lines.pop();
  return lines.join('\n');
}

function duplicates(texts) {
  const sets = texts.map(t => {
    const w = t.toLowerCase().match(/[\p{L}\p{N}]+/gu) || [];
    return new Set(w.slice(3).map((_, i) => w.slice(i, i + 4).join(' ')));
  });
  const drop = new Set();
  for (let b = 0; b < sets.length; b++) for (let a = Math.max(0, b - 4); a < b; a++) {
    const min = Math.min(sets[a].size, sets[b].size);
    if (drop.has(a) || min < 30) continue;
    if ([...sets[a]].filter(x => sets[b].has(x)).length > 0.55 * min) { drop.add(b); break; }
  }
  return drop;
}

function paragraphs(text) {
  const out = [];
  for (const block of text.split(/\n\s*\n/)) {
    let cur = '', caps = false;
    for (const line of block.split('\n').map(l => l.trim())) {
      if (!/[\p{L}\p{N}]/u.test(line)) continue;
      if (cur && (BULLET.test(line) || (isCaps(line) !== caps && line.length > 8))) { out.push(cur); cur = ''; }
      cur += (cur ? ' ' : '') + line;
      caps = isCaps(line);
    }
    if (cur) out.push(cur);
  }
  return out;
}

function chapters(texts) {
  const cleaned = texts.map(stripHeader), drop = duplicates(cleaned);
  const out = [{ title: 'Đầu sách', blocks: [] }];
  cleaned.forEach((text, i) => {
    if (drop.has(i)) return;
    const lines = text.split('\n').filter(l => (l.match(/\p{L}/gu) || []).length > 1);
    while (lines.length && /^[IVXL|!. ]{1,6}$/.test(lines[0].trim())) lines.shift();
    let n = 0;
    while (n < lines.length && isCaps(lines[n])) n++;
    const title = lines.slice(0, n).join(' ').trim();
    if (i > 4 && lines.length <= 12 && text.length <= 500 && title.length >= 5 && title.length <= 90) {
      out.push({ title, blocks: paragraphs(lines.slice(n).join('\n')) });
      return;
    }
    const blocks = out.at(-1).blocks;
    paragraphs(text).forEach((p, j) => {
      const last = blocks.at(-1);
      if (j === 0 && last && !END.test(last) && p[0] === p[0].toLowerCase() && /\p{L}/u.test(p[0])) blocks[blocks.length - 1] += ' ' + p;
      else blocks.push(p);
    });
  });
  return out.filter(c => c.blocks.length || c.title !== 'Đầu sách');
}

// Không dùng lookbehind (?<…): Safari trước iOS 16.4 không đọc được
// Làm sạch: bỏ watermark và dòng lặp, sửa vài lỗi OCR chắc chắn, áp danh sách riêng (cùng quy tắc với loc.py)
const URL_RE = String.raw`(?:https?\s*:\s*\/\s*\/\s*(?:www\s*\.\s*)?|www\s*\.\s*)[\w-]+(?:\.[\w-]+)+(?:\/[\w./?=&%#-]*[\w/])?`;
const PROMO = String.raw`(?:(?:xem|tải|đọc|download)(?:\s+thêm)?(?:\s+(?:nhiều\s+)?(?:e-?book|sách|truyện))(?:\s+(?:miễn\s+phí|hay))?(?:\s+(?:tại|ở))?\s*[:\-]?\s*)`;
// số trang đứng trước watermark; nhóm 1 là ký tự ngăn cách, phải giữ lại
const PAGE_NO = String.raw`(?:(^|[^\p{L}\p{N}_/])\d{1,4}\s+)?`;
const VIET = 'àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ';
const NG = new RegExp(String.raw`(^|[^\p{L}\p{N}_])([a-z${VIET}]*[aeiouy${VIET}]n)[69](?![\p{L}\p{N}_])`, 'giu');
const domain = u => u.toLowerCase().replace(/\s/g, '').replace(/^https?:\/\/|^www\.|\/.*$/g, '');
const lineKey = l => l.toLowerCase().replace(/[^\p{L}]+/gu, ' ').trim();
const escapeRe = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

// extra: danh sách riêng, hoặc { text, ads, typos }
function cleaner(extra = '', pages = []) {
  const { text = '', ads = true, typos = true } = typeof extra === 'string' ? { text: extra } : extra;
  if (!ads) pages = [];
  const rules = text.split('\n').map(l => l.trim()).map(l => {
    const at = l.indexOf('='), old = (at < 0 ? l : l.slice(0, at)).trim();
    return old.length > 1 && (at < 0 ? ads : typos) && [new RegExp(old.split(/\s+/).map(escapeRe).join('\\s+'), 'giu'), at < 0 ? '' : l.slice(at + 1).trim()];
  }).filter(Boolean);
  const lines = new Map(), sites = new Map();
  const bump = (map, k) => map.set(k, (map.get(k) || 0) + 1);
  for (const page of pages) {
    new Set(page.map(lineKey).filter(k => k.length >= 12)).forEach(k => bump(lines, k));
    new Set(page.flatMap(l => (l.match(new RegExp(URL_RE, 'gi')) || []).map(domain))).forEach(d => bump(sites, d));
  }
  const need = Math.max(5, Math.floor(pages.length / 4));
  const repeated = new Set([...lines].filter(([, n]) => n >= need).map(([k]) => k));
  const marks = new Set([...sites].filter(([, n]) => n >= 3).map(([k]) => k));
  return value => {
    if (repeated.has(lineKey(value))) return '';
    let out = ads ? value.replace(new RegExp(PAGE_NO + PROMO + URL_RE, 'giu'), (m, before) => before || '') : value;
    if (marks.size) out = out.replace(new RegExp(PAGE_NO + '(' + URL_RE + ')', 'giu'), (m, before, u) => marks.has(domain(u)) ? before || '' : m);
    if (typos) out = out.replace(NG, (_, before, w) => before + w + (w === w.toUpperCase() ? 'G' : 'g'));
    for (const [re, to] of rules) out = out.replace(re, () => to);
    return out === value ? value : out.replace(/[ \t]{2,}/g, ' ').trim();
  };
}

// Làm sạch phần chữ của một trang XHTML, giữ nguyên thẻ
function cleanXhtml(html, clean) {
  const at = Math.max(0, html.indexOf('<body'));
  return html.slice(0, at) + html.slice(at)
    .replace(/>([^<]+)</g, (m, t) => t.trim() ? `>${clean(t)}<` : m)
    .replace(/<(p|a)\b[^>]*>\s*<\/\1>/g, '');
}

const toText = (title, list) => '\ufeff' + title + '\n\n' + list.map(c => [c.title, ...c.blocks].join('\n\n')).join('\n\n\n') + '\n';

const page = (title, body, lang = 'vi') => `<?xml version="1.0" encoding="utf-8"?><!DOCTYPE html><html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="${lang}"><head><title>${esc(title)}</title></head><body>${body}</body></html>`;
const url = p => p.split('/').map(encodeURIComponent).join('/');

class Epub {
  constructor(title, lang = 'vi') {
    this.lang = lang;
    this.title = title; this.zip = new JSZip(); this.items = []; this.spine = []; this.toc = [];
    this.zip.file('mimetype', 'application/epub+zip', { compression: 'STORE' });
    this.zip.file('META-INF/container.xml', '<?xml version="1.0"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>');
  }
  add(name, data, type, inSpine = false, props = '') {
    const id = 'x' + this.items.length;
    this.zip.file('OEBPS/' + name, data);
    this.items.push(`<item id="${id}" href="${esc(url(name))}" media-type="${esc(type)}"${props ? ` properties="${esc(props)}"` : ''}/>`);
    if (inSpine) this.spine.push(`<itemref idref="${id}"/>`);
    return id;
  }
  // phải gọi trước khi thêm chương để bìa đứng đầu sách
  async cover(jpeg) {
    this.coverId = this.add('cover.jpg', new Uint8Array(await jpeg.arrayBuffer()), 'image/jpeg', false, 'cover-image');
    this.add('cover_page.xhtml', page('Bìa', '<div style="text-align:center"><img src="cover.jpg" alt="Bìa" style="max-width:100%;max-height:100%"/></div>'), 'application/xhtml+xml', true);
  }
  chapter(name, title, body) {
    this.add(name, page(title, body, this.lang), 'application/xhtml+xml', true);
    this.toc.push([title, name]);
  }
  async blob() {
    const uid = 'urn:uuid:' + crypto.randomUUID();
    this.add('nav.xhtml', page('Mục lục', `<nav epub:type="toc"><h1>Mục lục</h1><ol>${this.toc.map(([t, p]) => `<li><a href="${esc(url(p))}">${esc(t)}</a></li>`).join('')}</ol></nav>`), 'application/xhtml+xml', false, 'nav');
    const ncx = this.add('toc.ncx', `<?xml version="1.0" encoding="utf-8"?><ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1"><head><meta name="dtb:uid" content="${uid}"/></head><docTitle><text>${esc(this.title)}</text></docTitle><navMap>${this.toc.map(([t, p], i) => `<navPoint id="n${i}" playOrder="${i + 1}"><navLabel><text>${esc(t)}</text></navLabel><content src="${esc(url(p))}"/></navPoint>`).join('')}</navMap></ncx>`, 'application/x-dtbncx+xml');
    this.zip.file('OEBPS/content.opf', `<?xml version="1.0" encoding="utf-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">${uid}</dc:identifier><dc:title>${esc(this.title)}</dc:title><dc:language>${this.lang}</dc:language><meta property="dcterms:modified">${new Date().toISOString().slice(0, 19)}Z</meta>${this.coverId ? `<meta name="cover" content="${this.coverId}"/>` : ''}</metadata><manifest>${this.items.join('')}</manifest><spine toc="${ncx}">${this.spine.join('')}</spine></package>`);
    return this.zip.generateAsync({ type: 'blob', mimeType: 'application/epub+zip', compression: 'DEFLATE' });
  }
}

const xml = s => new DOMParser().parseFromString(s, 'application/xml');
const tags = (doc, name) => [...doc.getElementsByTagNameNS('*', name)];
const join = (base, rel) => new URL(rel, 'http://x/' + base).pathname.slice(1).split('/').map(decodeURIComponent).join('/');

async function openEpub(file) {
  const zip = await JSZip.loadAsync(file);
  const read = (p, type = 'string') => { const f = zip.file(p); if (!f) throw new Error('EPUB thiếu file ' + p); return f.async(type); };
  const opf = tags(xml(await read('META-INF/container.xml')), 'rootfile')[0].getAttribute('full-path');
  const doc = xml(await read(opf));
  const items = new Map(tags(doc, 'item').map(i => [i.getAttribute('id'), { path: join(url(opf), i.getAttribute('href')), type: i.getAttribute('media-type'), props: i.getAttribute('properties') || '' }]));
  const spine = tags(doc, 'itemref').map(r => items.get(r.getAttribute('idref'))).filter(x => x && zip.file(x.path));
  const meta = tags(doc, 'meta').find(m => m.getAttribute('name') === 'cover');
  const declared = [...items.values()].find(i => i.props.split(' ').includes('cover-image')) || items.get(meta?.getAttribute('content'));
  return { zip, read, items: [...items.values()], spine, declared };
}

async function epubImages(file) {
  const book = await openEpub(file), out = [];
  for (const s of book.spine) {
    const html = await book.read(s.path);
    for (const m of html.matchAll(/(?:<img\b[^>]*?\ssrc|<image\b[^>]*?href)="([^"]+)"/g)) {
      const p = join(url(s.path), m[1]);
      if (book.zip.file(p)) out.push(await book.read(p, 'blob'));
    }
  }
  return out;
}

function htmlText(html) {
  const doc = new DOMParser().parseFromString(html.replace(/<\/(p|div|h[1-6]|li|tr|blockquote)>|<br\s*\/?>/gi, '$&\n\n'), 'text/html');
  return doc.body.textContent.split(/\n\s*\n/).map(s => s.replace(/\s+/g, ' ').trim()).filter(Boolean);
}

const IMAGES = /<(?:img|image)\b[^>]*?(?:src|xlink:href)="([^"]+)"[^>]*\/?>/g;
const pageImages = (book, path, html) => [...html.matchAll(IMAGES)].map(m => ({ tag: m[0], path: join(url(path), m[1]) }))
  .filter(x => book.zip.file(x.path));

async function coverPath(book) {
  if (book.declared?.type.startsWith('image/') && book.zip.file(book.declared.path)) return book.declared.path;
  const first = book.spine[0];
  if (!first) return null;
  const html = await book.read(first.path);
  return htmlText(html.replace(/<head[\s\S]*?<\/head>/i, '')).join('').length < 2 ? pageImages(book, first.path, html)[0]?.path : null;
}

async function sourceCover(file) {
  if (!file.name.toLowerCase().endsWith('.epub')) return null;
  const book = await openEpub(file), path = await coverPath(book);
  return path ? book.read(path, 'blob') : null;
}

// Đưa ảnh về đúng khổ sách, thêm viền thay vì cắt
async function prepareCover(source, like) {
  const image = source instanceof Blob ? await createImageBitmap(source) : source;
  let size = like instanceof Blob ? await createImageBitmap(like) : like;
  if (!size || size.height <= size.width) size = { width: 1200, height: 1800 };
  const height = Math.min(2400, Math.max(1600, size.height)), width = Math.round(size.width * height / size.height);
  const canvas = Object.assign(document.createElement('canvas'), { width, height }), pen = canvas.getContext('2d');
  pen.drawImage(image, 0, 0, 1, 1, 0, 0, 1, 1);
  const [r, g, b] = pen.getImageData(0, 0, 1, 1).data;
  pen.fillStyle = `rgb(${r},${g},${b})`;
  pen.fillRect(0, 0, width, height);
  const k = Math.min(width / image.width, height / image.height);
  pen.drawImage(image, (width - image.width * k) / 2, (height - image.height * k) / 2, image.width * k, image.height * k);
  return new Promise(done => canvas.toBlob(done, 'image/jpeg', 0.9));
}

async function sourcePages(files) {
  const pages = [];
  for (const f of files) {
    if (f.name.toLowerCase().endsWith('.txt')) {
      const parts = (await f.text()).split(/\r?\n\s*\n|\r?\n/);
      for (let i = 0; i < parts.length; i += 15) pages.push(parts.slice(i, i + 15));
      continue;
    }
    const book = await openEpub(f);
    for (const s of book.spine) pages.push(htmlText(await book.read(s.path)));
  }
  return pages;
}

// parts: chia phần theo tập; false = đọc liền, không chèn tên quyển
async function merge(files, title, choice = { mode: 'book', index: 0 }, rules = null, parts = true) {
  const clean = rules === null ? null : cleaner(rules, await sourcePages(files));
  const tidy = list => clean ? list.map(clean).filter(Boolean) : list;
  const out = new Epub(title), text = [], strip = choice.mode === 'replace';
  const covers = [];
  for (const f of files) covers.push(await sourceCover(f));
  if (choice.mode === 'book') {
    const own = covers[choice.index];
    if (!own && choice.index) throw new Error('Quyển đã chọn không có ảnh bìa.');
    if (own) await out.cover(own);
  } else {
    await out.cover(await prepareCover(choice.file, covers.find(Boolean)));
  }
  for (const [n, file] of files.entries()) {
    const label = file.name.replace(/\.[^.]+$/, ''), pre = `b${n}/`;
    if (parts) text.push(`===== ${label} =====`);
    if (file.name.toLowerCase().endsWith('.txt')) {
      const raw = (await file.text()).replace(/^\ufeff/, '').replace(/\r\n/g, '\n');
      const blocks = raw.split(/\n\s*\n/.test(raw) ? /\n\s*\n/ : /\n/).filter(s => s.trim());
      const kept = tidy(blocks.map(p => p.trim()));
      out.chapter(pre + 'text.xhtml', label, (parts ? `<h1>${esc(label)}</h1>` : '') + kept.map(p => `<p>${esc(p)}</p>`).join(''));
      text.push(clean ? kept.join('\n\n') : raw.trim());
      continue;
    }
    const book = await openEpub(file);
    const old = strip ? await coverPath(book) : null;
    const oldData = old ? await book.read(old, 'base64') : null;
    const dropped = new Set(), trimmed = new Map();
    for (const s of old ? book.spine : []) {
      let html = await book.read(s.path);
      const images = pageImages(book, s.path, html), same = [];
      for (const x of images) if (await book.read(x.path, 'base64') === oldData) same.push(x);
      if (!same.length) continue;
      const words = htmlText(html.replace(/<head[\s\S]*?<\/head>/i, '')).join('');
      if (words.length < 2 && same.length === images.length) dropped.add(s.path);
      else trimmed.set(s.path, same.reduce((h, x) => h.replace(x.tag, ''), html));
    }
    const spine = new Set(book.spine.map(s => s.path));
    for (const i of book.items) {
      if (i.type === 'application/x-dtbncx+xml' || i.props.split(' ').includes('nav') || spine.has(i.path) || i.path === old || !book.zip.file(i.path)) continue;
      out.add(pre + i.path, await book.read(i.path, 'uint8array'), i.type);
    }
    for (const [k, s] of book.spine.filter(s => !dropped.has(s.path)).entries()) {
      let data = trimmed.get(s.path);
      if (clean) data = cleanXhtml(data ?? await book.read(s.path), clean);
      out.add(pre + s.path, data ?? await book.read(s.path, 'uint8array'), s.type, true, s.props.split(' ').filter(p => p !== 'nav').join(' '));
      if (k === 0) out.toc.push([label, pre + s.path]);
      text.push(...tidy(htmlText(await book.read(s.path))));
    }
  }
  if (!parts && files.length > 1 && out.toc.length) out.toc = [[title, out.toc[0][1]]];
  return { epub: await out.blob(), txt: text.join('\n\n') + '\n' };
}
