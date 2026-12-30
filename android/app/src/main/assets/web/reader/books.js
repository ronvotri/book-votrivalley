// Mở sách: EPUB, TXT thành các chương chữ; CBZ, PDF, truyện EPUB thành các trang ảnh.
// File sách là dữ liệu không tin cậy: chỉ chép lại thẻ và thuộc tính an toàn.
const IMAGE_NAME = /\.(jpe?g|png|webp|gif|bmp|avif)$/i;
const MIME = { jpg: 'image/jpeg', jpeg: 'image/jpeg', png: 'image/png', webp: 'image/webp', gif: 'image/gif', bmp: 'image/bmp', avif: 'image/avif', svg: 'image/svg+xml' };
const extension = name => name.slice(name.lastIndexOf('.') + 1).toLowerCase();
const byName = new Intl.Collator('vi', { numeric: true, sensitivity: 'base' });

// Đọc từng file trong ZIP mà không nạp cả sách vào bộ nhớ; máy đời cũ thì dùng JSZip.
async function openZip(blob) {
  try {
    new DecompressionStream('deflate-raw');
    const tailStart = Math.max(0, blob.size - 65557);
    const tail = new DataView(await blob.slice(tailStart).arrayBuffer());
    let end = -1;
    for (let i = tail.byteLength - 22; i >= 0; i--) if (tail.getUint32(i, true) === 0x06054b50) { end = i; break; }
    if (end < 0) throw new Error('zip');
    const count = tail.getUint16(end + 10, true), size = tail.getUint32(end + 12, true), offset = tail.getUint32(end + 16, true);
    if (count === 0xffff || offset === 0xffffffff) throw new Error('zip64');
    const list = new DataView(await blob.slice(offset, offset + size).arrayBuffer());
    const files = new Map();
    const decoder = new TextDecoder();
    for (let at = 0, n = 0; n < count; n++) {
      const method = list.getUint16(at + 10, true), packed = list.getUint32(at + 20, true), plain = list.getUint32(at + 24, true);
      const nameLength = list.getUint16(at + 28, true), extra = list.getUint16(at + 30, true), comment = list.getUint16(at + 32, true);
      const local = list.getUint32(at + 42, true);
      const name = decoder.decode(new Uint8Array(list.buffer, at + 46, nameLength));
      if (!name.endsWith('/')) files.set(name, { method, packed, plain, local });
      at += 46 + nameLength + extra + comment;
    }
    return {
      names: [...files.keys()],
      size: name => files.get(name)?.plain || 0,
      async blob(name, type) {
        const file = files.get(name);
        if (!file) throw new Error(name);
        const head = new DataView(await blob.slice(file.local, file.local + 30).arrayBuffer());
        const start = file.local + 30 + head.getUint16(26, true) + head.getUint16(28, true);
        const data = blob.slice(start, start + file.packed);
        if (file.method === 0) return new Blob([data], { type });
        const stream = data.stream().pipeThrough(new DecompressionStream('deflate-raw'));
        return new Blob([await new Response(stream).blob()], { type });
      },
      async text(name) { return (await this.blob(name)).text(); },
    };
  } catch (e) {
    const zip = await JSZip.loadAsync(blob);
    return {
      names: Object.values(zip.files).filter(f => !f.dir).map(f => f.name),
      size: name => zip.file(name)?._data?.uncompressedSize || 0,
      blob: async (name, type) => new Blob([await zip.file(name).async('uint8array')], { type }),
      text: name => zip.file(name).async('string'),
    };
  }
}

// Đường dẫn trong EPUB: nối theo thư mục của file đang đọc.
function join(base, href) {
  const parts = base.split('/').slice(0, -1);
  let path = href.split('#')[0];
  try { path = decodeURIComponent(path); } catch { /* giữ nguyên */ }
  for (const part of path.split('/')) {
    if (part === '..') parts.pop();
    else if (part && part !== '.') parts.push(part);
  }
  return parts.join('/');
}

const xml = text => new DOMParser().parseFromString(text, 'application/xml');
const html = text => new DOMParser().parseFromString(text, 'text/html');
const tags = (node, name) => [...node.getElementsByTagNameNS('*', name)];

const KEEP = new Set(['p', 'div', 'span', 'br', 'hr', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'em', 'strong', 'b', 'i', 'u', 's', 'sup', 'sub',
  'small', 'ul', 'ol', 'li', 'blockquote', 'pre', 'code', 'table', 'thead', 'tbody', 'tr', 'td', 'th', 'caption', 'figure', 'figcaption',
  'ruby', 'rt', 'rp', 'dl', 'dt', 'dd', 'section', 'article']);
const SKIP = new Set(['script', 'style', 'iframe', 'object', 'embed', 'form', 'template', 'noscript', 'head', 'title', 'meta', 'link', 'audio', 'video']);

// Chép cây thẻ, chỉ giữ thẻ trong danh sách và không giữ thuộc tính nào ngoài ảnh.
function clean(node, into, image) {
  for (const child of node.childNodes) {
    if (child.nodeType === 3) into.append(child.textContent);
    else if (child.nodeType === 1) {
      const name = child.localName.toLowerCase();
      if (SKIP.has(name)) continue;
      if (name === 'img' || name === 'image') {
        const src = child.getAttribute('src') || child.getAttribute('xlink:href') || child.getAttribute('href');
        const made = src && image(src);
        if (made) into.append(made);
        continue;
      }
      if (KEEP.has(name)) {
        const copy = document.createElement(name);
        clean(child, copy, image);
        into.append(copy);
      } else clean(child, into, image);
    }
  }
}

async function epub(file) {
  const zip = await openZip(file);
  const container = xml(await zip.text('META-INF/container.xml'));
  const opfPath = tags(container, 'rootfile')[0].getAttribute('full-path');
  const opf = xml(await zip.text(opfPath));
  const items = new Map(tags(opf, 'item').map(i => [i.getAttribute('id'), {
    path: join(opfPath, i.getAttribute('href') || ''), type: i.getAttribute('media-type') || '', props: i.getAttribute('properties') || '' }]));
  const have = new Set(zip.names);
  const spine = tags(opf, 'itemref').map(r => items.get(r.getAttribute('idref'))).filter(i => i && have.has(i.path));
  const title = tags(opf, 'title')[0]?.textContent.trim();
  const rtl = tags(opf, 'spine')[0]?.getAttribute('page-progression-direction') === 'rtl';

  const coverMeta = tags(opf, 'meta').find(m => m.getAttribute('name') === 'cover')?.getAttribute('content');
  const coverItem = [...items.values()].find(i => i.props.includes('cover-image')) || items.get(coverMeta);
  const pictures = [...items.values()].filter(i => i.type.startsWith('image/') && have.has(i.path));
  const cover = coverItem && have.has(coverItem.path) ? coverItem : pictures[0];

  // Mục lục: nav.xhtml (EPUB 3) hoặc toc.ncx (EPUB 2)
  const labels = [];
  const nav = [...items.values()].find(i => i.props.includes('nav'));
  const ncx = [...items.values()].find(i => i.type === 'application/x-dtbncx+xml');
  if (nav && have.has(nav.path)) {
    const doc = html(await zip.text(nav.path));
    const box = [...doc.querySelectorAll('nav')].find(n => (n.getAttribute('epub:type') || '').includes('toc')) || doc.querySelector('nav');
    for (const a of box?.querySelectorAll('a[href]') || []) labels.push([join(nav.path, a.getAttribute('href')), a.textContent.trim()]);
  }
  if (!labels.length && ncx && have.has(ncx.path)) {
    for (const point of tags(xml(await zip.text(ncx.path)), 'navPoint')) {
      const src = tags(point, 'content')[0]?.getAttribute('src');
      if (src) labels.push([join(ncx.path, src), tags(point, 'text')[0]?.textContent.trim()]);
    }
  }

  // Truyện tranh đóng EPUB: mỗi trang là một ảnh, hầu như không có chữ
  const sample = [...new Set([0, 1, 2, Math.floor(spine.length / 2), spine.length - 1])].filter(i => spine[i]);
  let comic = spine.length > 2;
  for (const i of sample) {
    const doc = html(await zip.text(spine[i].path));
    if (doc.body.textContent.trim().length > 60 || doc.querySelectorAll('img, image').length !== 1) { comic = comic && i === 0; }
  }

  const tocFor = index => labels.map(([path, label]) => [index.get(path), label]).filter(([at]) => at !== undefined);
  const coverBlob = () => (cover ? zip.blob(cover.path, cover.type) : null);
  if (comic) {
    const pages = [], index = new Map();
    for (const item of spine) {
      index.set(item.path, pages.length);
      const doc = html(await zip.text(item.path));
      for (const el of doc.querySelectorAll('img, image')) {
        const src = el.getAttribute('src') || el.getAttribute('xlink:href') || el.getAttribute('href');
        const path = src && join(item.path, src);
        if (path && have.has(path)) pages.push(path);
      }
    }
    return { kind: 'pages', title, rtl, count: pages.length, toc: tocFor(index), cover: coverBlob,
      page: i => zip.blob(pages[i], MIME[extension(pages[i])]) };
  }
  const index = new Map(spine.map((item, i) => [item.path, i]));
  return {
    kind: 'text', title, rtl, count: spine.length, toc: tocFor(index), cover: coverBlob,
    weights: spine.map(i => Math.max(200, zip.size(i.path))),
    async chapter(i, url) {
      const item = spine[i];
      const doc = html(await zip.text(item.path));
      const box = document.createDocumentFragment();
      const waiting = [];
      clean(doc.body, box, src => {
        const path = join(item.path, src);
        if (!have.has(path)) return null;
        const img = document.createElement('img');
        img.alt = '';
        waiting.push(zip.blob(path, MIME[extension(path)]).then(b => { img.src = url(b); return Promise.race([img.decode().catch(() => {}), new Promise(done => setTimeout(done, 1500))]); }));
        return img;
      });
      await Promise.all(waiting);
      return box;
    },
  };
}

async function txt(file) {
  const bytes = new Uint8Array(await file.arrayBuffer());
  const encoding = bytes[0] === 0xff && bytes[1] === 0xfe ? 'utf-16le' : bytes[0] === 0xfe && bytes[1] === 0xff ? 'utf-16be' : 'utf-8';
  const lines = new TextDecoder(encoding).decode(bytes).split(/\r?\n/).map(l => l.trim()).filter(Boolean);
  const heading = /^(chương|chapter|hồi|phần|quyển|tập)\s+([\divxlc]+|một|hai|ba)\b|^=====.+=====$/i;
  const chapters = [];
  for (const line of lines) {
    const starts = line.length < 90 && heading.test(line);
    const last = chapters[chapters.length - 1];
    if (starts || !last || last.lines.length >= 300) chapters.push({ label: starts ? line.replace(/=====/g, '').trim() : '', lines: [line] });
    else last.lines.push(line);
  }
  if (!chapters.length) throw new Error('empty');
  return {
    kind: 'text', count: chapters.length, cover: () => null,
    toc: chapters.map((c, i) => [i, c.label]).filter(([, label]) => label),
    weights: chapters.map(c => c.lines.reduce((n, l) => n + l.length, 0) || 1),
    async chapter(i) {
      const box = document.createDocumentFragment();
      for (const [n, line] of chapters[i].lines.entries()) {
        const el = document.createElement(n === 0 && chapters[i].label ? 'h2' : 'p');
        el.textContent = line.replace(/=====/g, '').trim();
        box.append(el);
      }
      return box;
    },
  };
}

async function cbz(file) {
  const zip = await openZip(file);
  const pages = zip.names.filter(n => IMAGE_NAME.test(n) && !n.startsWith('__MACOSX')).sort(byName.compare);
  if (!pages.length) throw new Error('empty');
  const toc = [];
  let folder = null;
  for (const [i, name] of pages.entries()) {
    const now = name.slice(0, name.lastIndexOf('/'));
    if (now !== folder) toc.push([i, now.split('/').pop().replace(/^\d+\s+/, '')]);
    folder = now;
  }
  const page = i => zip.blob(pages[i], MIME[extension(pages[i])]);
  return { kind: 'pages', count: pages.length, toc: toc.length > 1 ? toc : [], cover: () => page(0), page };
}

async function pdf(file) {
  pdfjsLib.GlobalWorkerOptions.workerSrc = window.Android ? '../lib/pdf.worker.min.js'
    : 'https://cdn.jsdelivr.net/npm/pdfjs-dist@2.16.105/legacy/build/pdf.worker.min.js';
  const data = await file.arrayBuffer();
  // isEvalSupported: false để file PDF lạ không chạy được mã
  const doc = await pdfjsLib.getDocument({ data, isEvalSupported: false }).promise;
  const draw = async (i, width) => {
    const sheet = await doc.getPage(i + 1);
    const base = sheet.getViewport({ scale: 1 });
    const viewport = sheet.getViewport({ scale: Math.min(4, width / base.width) });
    const canvas = document.createElement('canvas');
    canvas.width = Math.floor(viewport.width);
    canvas.height = Math.floor(viewport.height);
    await sheet.render({ canvasContext: canvas.getContext('2d'), viewport }).promise;
    return canvas;
  };
  const outline = await doc.getOutline().catch(() => null);
  const toc = [];
  for (const entry of outline || []) {
    try {
      const dest = typeof entry.dest === 'string' ? await doc.getDestination(entry.dest) : entry.dest;
      toc.push([await doc.getPageIndex(dest[0]), entry.title]);
    } catch { /* mục không trỏ vào trang nào */ }
  }
  return {
    kind: 'pages', count: doc.numPages, toc,
    page: i => draw(i, Math.min(2200, window.innerWidth * (window.devicePixelRatio || 1) * 1.2)),
    cover: async () => new Promise(async done => (await draw(0, 300)).toBlob(done, 'image/jpeg', 0.8)),
  };
}

const OPENERS = { epub, txt, cbz, zip: cbz, pdf };
