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

const toText = (title, list) => '\ufeff' + title + '\n\n' + list.map(c => [c.title, ...c.blocks].join('\n\n')).join('\n\n\n') + '\n';

const page = (title, body) => `<?xml version="1.0" encoding="utf-8"?><!DOCTYPE html><html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" lang="vi"><head><title>${esc(title)}</title></head><body>${body}</body></html>`;
const url = p => p.split('/').map(encodeURIComponent).join('/');

class Epub {
  constructor(title) {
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
  chapter(name, title, body) {
    this.add(name, page(title, body), 'application/xhtml+xml', true);
    this.toc.push([title, name]);
  }
  async blob() {
    const uid = 'urn:uuid:' + crypto.randomUUID();
    this.add('nav.xhtml', page('Mục lục', `<nav epub:type="toc"><h1>Mục lục</h1><ol>${this.toc.map(([t, p]) => `<li><a href="${esc(url(p))}">${esc(t)}</a></li>`).join('')}</ol></nav>`), 'application/xhtml+xml', false, 'nav');
    const ncx = this.add('toc.ncx', `<?xml version="1.0" encoding="utf-8"?><ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1"><head><meta name="dtb:uid" content="${uid}"/></head><docTitle><text>${esc(this.title)}</text></docTitle><navMap>${this.toc.map(([t, p], i) => `<navPoint id="n${i}" playOrder="${i + 1}"><navLabel><text>${esc(t)}</text></navLabel><content src="${esc(url(p))}"/></navPoint>`).join('')}</navMap></ncx>`, 'application/x-dtbncx+xml');
    this.zip.file('OEBPS/content.opf', `<?xml version="1.0" encoding="utf-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="id">${uid}</dc:identifier><dc:title>${esc(this.title)}</dc:title><dc:language>vi</dc:language><meta property="dcterms:modified">${new Date().toISOString().slice(0, 19)}Z</meta></metadata><manifest>${this.items.join('')}</manifest><spine toc="${ncx}">${this.spine.join('')}</spine></package>`);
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
  return { zip, read, items: [...items.values()], spine };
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

async function merge(files, title) {
  const out = new Epub(title), text = [];
  for (const [n, file] of files.entries()) {
    const label = file.name.replace(/\.[^.]+$/, ''), pre = `b${n}/`;
    text.push(`===== ${label} =====`);
    if (file.name.toLowerCase().endsWith('.txt')) {
      const raw = (await file.text()).replace(/^\ufeff/, '').replace(/\r\n/g, '\n');
      const parts = raw.split(/\n\s*\n/.test(raw) ? /\n\s*\n/ : /\n/).filter(s => s.trim());
      out.chapter(pre + 'text.xhtml', label, `<h1>${esc(label)}</h1>` + parts.map(p => `<p>${esc(p.trim())}</p>`).join(''));
      text.push(raw.trim());
      continue;
    }
    const book = await openEpub(file);
    const spine = new Set(book.spine.map(s => s.path));
    for (const i of book.items) {
      if (i.type === 'application/x-dtbncx+xml' || i.props.split(' ').includes('nav') || spine.has(i.path) || !book.zip.file(i.path)) continue;
      out.add(pre + i.path, await book.read(i.path, 'uint8array'), i.type);
    }
    for (const [k, s] of book.spine.entries()) {
      out.add(pre + s.path, await book.read(s.path, 'uint8array'), s.type, true, s.props.split(' ').filter(p => p !== 'nav').join(' '));
      if (k === 0) out.toc.push([label, pre + s.path]);
      text.push(...htmlText(await book.read(s.path)));
    }
  }
  return { epub: await out.blob(), txt: text.join('\n\n') + '\n' };
}
