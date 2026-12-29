// Địa chỉ trạm trung gian (worker.js). Để trống thì chỉ tải được từ trang cho phép lấy trực tiếp.
const PROXY = 'https://votrivalley-downpic.ronbuff08-0a9.workers.dev';
const EXT = { 'image/jpeg': 'jpg', 'image/png': 'png', 'image/webp': 'webp', 'image/gif': 'gif', 'image/bmp': 'bmp', 'image/avif': 'avif' };
const LAZY = ['data-src', 'data-lazy-src', 'data-original', 'data-url', 'data-full-url'];

const status = text => { $('status').textContent = text; };
const log = text => { $('log').hidden = false; $('log').textContent += `${text}\n`; $('log').scrollTop = 1e9; };
const wait = ms => new Promise(r => setTimeout(r, ms));

async function get(url, referer) {
  const address = PROXY ? `${PROXY}?url=${encodeURIComponent(url)}&ref=${encodeURIComponent(referer || '')}` : url;
  let last;
  for (let attempt = 0; attempt < 3; attempt++) {
    if (attempt) await wait(1500 * attempt);
    try {
      const response = await fetch(address, { referrerPolicy: PROXY ? 'strict-origin-when-cross-origin' : 'no-referrer' });
      if (response.ok) return response;
      last = new Error(`HTTP ${response.status}`);
      if (response.status < 500 && response.status !== 429) break;
    } catch (e) {
      last = e;
    }
  }
  throw last;
}

// Địa chỉ ảnh lớn nhất trong srcset
function biggest(set) {
  let best = null, size = -1;
  for (const m of (set || '').matchAll(/(\S+?)(?:\s+([\d.]+)[wx])?\s*(?:,\s+|,?$)/g)) {
    const value = parseFloat(m[2] || '1');
    if (value > size) { size = value; best = m[1]; }
  }
  return best;
}

function collect(html, base) {
  const doc = new DOMParser().parseFromString(html, 'text/html');
  const images = new Set(), pdfs = new Set();
  const add = (set, address) => {
    if (!address) return;
    try {
      const full = new URL(address.trim(), base);
      if (/^https?:$/.test(full.protocol)) set.add(full.href);
    } catch { /* địa chỉ hỏng */ }
  };
  const path = address => address.split(/[?#]/)[0];
  for (const el of doc.querySelectorAll('img, a[href], iframe[src], embed[src]')) {
    if (el.tagName === 'IMG') {
      const lazy = LAZY.map(a => el.getAttribute(a)).find(Boolean);
      add(images, biggest(el.getAttribute('data-srcset') || el.getAttribute('srcset')) || lazy || el.getAttribute('src'));
    } else {
      const address = el.getAttribute('href') || el.getAttribute('src');
      if (/\.pdf$/i.test(path(address))) add(pdfs, address);
      else if (el.tagName === 'A' && /\.(jpe?g|png|webp|gif|avif|bmp)$/i.test(path(address))) add(images, address);
    }
  }
  return { images: [...images], pdfs: [...pdfs] };
}

const safe = name => name.replace(/[<>:"/\\|?*\x00-\x1f]+/g, '_').replace(/^[ ._]+|[ ._]+$/g, '').slice(0, 90) || 'trang-web';

function folderFor(address) {
  const url = new URL(address);
  const parts = url.pathname.split('/').filter(Boolean).slice(-2).map(p => { try { return decodeURIComponent(p); } catch { return p; } });
  return (parts.length ? parts : [url.hostname]).map(safe).join('/');
}

async function tooSmall(blob, minimum) {
  if (!minimum) return false;
  try {
    const bitmap = await createImageBitmap(blob);
    const small = bitmap.width < minimum || bitmap.height < minimum;
    bitmap.close();
    return small;
  } catch {
    return false;
  }
}

async function page(address, zip) {
  const response = await get(address);
  const type = response.headers.get('Content-Type') || '';
  const final = response.headers.get('X-Final-Url') || address;
  const folder = folderFor(address);
  if (!type.includes('text/html')) {
    zip.file(`${folder}${type.includes('pdf') && !/\.pdf$/i.test(folder) ? '.pdf' : ''}`, await response.blob());
    return { saved: 1, missing: 0 };
  }
  const found = collect(await response.text(), final);
  if (!found.images.length && !found.pdfs.length) log(T('  Không thấy ảnh nào (trang có thể nạp ảnh bằng JavaScript).', '  No images found (the page may load them with JavaScript).'));
  let number = 0, saved = 0, missing = 0;
  for (const [i, url] of found.images.entries()) {
    $('bar').value = i / found.images.length;
    status(T(`Đang tải ${i + 1}/${found.images.length}`, `Downloading ${i + 1}/${found.images.length}`));
    try {
      const image = await get(url, final);
      const blob = await image.blob();
      const ext = EXT[blob.type.split(';')[0]];
      if (!ext || await tooSmall(blob, Number($('minpx').value) || 0)) continue;
      number += 1;
      zip.file(`${folder}/${String(number).padStart(3, '0')}.${ext}`, blob);
      saved += 1;
    } catch (e) {
      number += 1;  // giữ chỗ để thấy ngay trang bị thiếu
      missing += 1;
      log(T(`  Thiếu trang ${number}: ${e.message}`, `  Page ${number} missing: ${e.message}`));
    }
  }
  for (const [i, url] of found.pdfs.entries()) {
    try {
      zip.file(`${folder}/file-${i + 1}.pdf`, await (await get(url, final)).blob());
      saved += 1;
    } catch (e) {
      missing += 1;
      log(T(`  Không tải được PDF: ${e.message}`, `  Could not download the PDF: ${e.message}`));
    }
  }
  return { saved, missing };
}

if (!PROXY) {
  status(T('Hiện bản web chỉ tải được từ trang cho phép lấy trực tiếp; trang khác hãy dùng bản Windows.',
    'For now the web version only works with sites that allow direct access; use the Windows app for others.'));
}

$('go').onclick = async () => {
  const urls = $('urls').value.split(/\s+/).filter(u => /^https?:\/\//i.test(u));
  if (!urls.length) return status(T('Hãy dán địa chỉ trang web.', 'Paste a web page address.'));
  $('go').disabled = true;
  $('results').replaceChildren();
  $('log').textContent = '';
  const zip = new JSZip();
  let saved = 0, missing = 0;
  for (const [i, url] of urls.entries()) {
    log(`[${i + 1}/${urls.length}] ${url}`);
    try {
      const done = await page(url, zip);
      saved += done.saved;
      missing += done.missing;
      log(T(`  Lưu ${done.saved}, thiếu ${done.missing}`, `  Saved ${done.saved}, missing ${done.missing}`));
    } catch (e) {
      missing += 1;
      const blocked = !PROXY && e instanceof TypeError;
      log(blocked ? T('  Trang này không cho lấy trực tiếp; hãy dùng bản Windows.', '  This site does not allow direct access; use the Windows app.')
        : T(`  Không mở được: ${e.message}`, `  Could not open: ${e.message}`));
    }
  }
  $('bar').value = 1;
  if (saved) {
    saveLink($('results'), await zip.generateAsync({ type: 'blob', compression: 'STORE' }), 'downpic.zip');
  }
  status(T(`Xong: ${saved} file, thiếu ${missing}.`, `Done: ${saved} file(s), ${missing} missing.`));
  $('go').disabled = false;
};
