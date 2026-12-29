// Cùng cách nhận quảng cáo với bản Windows: ảnh giống hệt nhau ở nhiều tập, khác khổ trang truyện thì được tick sẵn.
const IMAGE = /\.(jpe?g|png|webp|gif|bmp)$/i;
const TYPES = { jpg: 'image/jpeg', jpeg: 'image/jpeg', png: 'image/png', webp: 'image/webp', gif: 'image/gif', bmp: 'image/bmp' };
let sources = [], groups = [], pages = [];

const extOf = name => name.slice(name.lastIndexOf('.') + 1).toLowerCase().replace('jpeg', 'jpg');
const status = (vi, en) => { $('status').textContent = T(vi, en); };
if (!('webkitdirectory' in document.createElement('input')) || /iPad|iPhone|iPod/.test(navigator.userAgent)) $('folderpick').hidden = true;

function choose(files, asFolder) {
  if (!files.length) return;
  sources = asFolder ? [{ name: files[0].webkitRelativePath.split('/')[0], files }] : files.map(f => ({ name: f.name.replace(/\.[^.]+$/, ''), zip: f }));
  $('chosen').textContent = asFolder ? `${sources[0].name} (${files.length} file)` : files.map(f => f.name).join(', ');
  groups = []; pages = [];
  $('groups').replaceChildren(); $('results').replaceChildren(); $('cut').hidden = true;
}
$('zips').onchange = e => choose([...e.target.files], false);
$('folder').onchange = e => choose([...e.target.files], true);

// Mọi ảnh của một nguồn: { path, read() }
async function entries(source) {
  if (source.zip) {
    const zip = await JSZip.loadAsync(source.zip);
    return Object.values(zip.files).filter(f => !f.dir && IMAGE.test(f.name) && !f.name.includes('__MACOSX'))
      .map(f => ({ path: f.name, read: () => f.async('uint8array') }));
  }
  return source.files.filter(f => IMAGE.test(f.name) && !f.webkitRelativePath.includes('_removed_ads'))
    .map(f => ({ path: f.webkitRelativePath.split('/').slice(1).join('/'), read: async () => new Uint8Array(await f.arrayBuffer()) }));
}

async function sizeImage(data, ext) {
  try {
    const bitmap = await createImageBitmap(new Blob([data], { type: TYPES[ext] }));
    const size = [bitmap.width, bitmap.height];
    bitmap.close();
    return size;
  } catch {
    return [0, 0];
  }
}

const most = list => {
  const count = new Map();
  for (const x of list) count.set(x, (count.get(x) || 0) + 1);
  return [...count].sort((a, b) => b[1] - a[1])[0][0];
};

async function scan() {
  if (!sources.length) return status('Hãy chọn file trước.', 'Choose a file first.');
  pages = []; groups = [];
  $('groups').replaceChildren(); $('results').replaceChildren(); $('cut').hidden = true;
  const all = [];
  for (const [index, source] of sources.entries()) {
    for (const item of await entries(source)) {
      const folder = item.path.slice(0, item.path.lastIndexOf('/') + 1);
      all.push({ ...item, source: index, volume: `${index}/${folder}` });
    }
  }
  if (!all.length) return status('Không thấy ảnh nào.', 'No images found.');
  for (const [i, page] of all.entries()) {
    const data = await page.read();
    page.ext = extOf(page.path);
    page.hash = [...new Uint8Array(await crypto.subtle.digest('SHA-256', data))].map(b => b.toString(16).padStart(2, '0')).join('');
    [page.w, page.h] = await sizeImage(data, extOf(page.path));
    pages.push(page);
    if (i % 10 === 0) {
      $('bar').value = (i + 1) / all.length;
      status(`Đang quét ${i + 1}/${all.length}`, `Scanning ${i + 1}/${all.length}`);
    }
  }
  $('bar').value = 1;

  const standard = most(pages.filter(p => p.w).map(p => `${p.w}x${p.h}`));
  const standardExt = most(pages.map(p => p.ext));
  const [sw, sh] = standard.split('x').map(Number);
  const odd = p => p.w && (p.w / p.h < (sw / sh) * 0.85 || p.w / p.h > (sw / sh) * 1.15);
  const byHash = new Map();
  for (const p of pages) byHash.set(p.hash, [...(byHash.get(p.hash) || []), p]);
  const minimum = Math.max(2, Number($('min').value) || 3);
  for (const items of byHash.values()) {
    const volumes = new Set(items.map(p => p.volume)).size;
    const first = items[0];
    if (volumes >= minimum) {
      const picked = (first.w && `${first.w}x${first.h}` !== standard) || first.ext !== standardExt || odd(first);
      groups.push({ items, volumes, picked });
    } else if ($('odd').checked && (odd(first) || first.ext !== standardExt)) {
      groups.push({ items, volumes, picked: false });
    }
  }
  groups.sort((a, b) => b.picked - a.picked || b.items.length - a.items.length);
  await show();
  const total = new Set(pages.map(p => p.volume)).size;
  if (groups.length) {
    status(`${pages.length} ảnh, ${total} tập: tìm thấy ${groups.length} nhóm. Xem lại rồi bấm Lọc.`,
      `${pages.length} images, ${total} volumes: ${groups.length} groups found. Check them, then remove.`);
  } else if (total < minimum) {
    status(`Chỉ có ${total} tập nên chưa nhận ra được quảng cáo. Hãy chọn thêm tập.`, `Only ${total} volume(s), not enough to recognise ads. Add more.`);
  } else status(`${pages.length} ảnh, không thấy quảng cáo lặp lại.`, `${pages.length} images, no repeated ads found.`);
}

async function show() {
  for (const group of groups) {
    const first = group.items[0];
    const card = document.createElement('label');
    const img = new Image();
    img.loading = 'lazy';
    img.src = URL.createObjectURL(new Blob([await first.read()], { type: TYPES[first.ext] }));
    const box = Object.assign(document.createElement('input'), { type: 'checkbox', checked: group.picked });
    box.onchange = () => { group.picked = box.checked; };
    const info = T(`${group.items.length} ảnh ở ${group.volumes} tập · ${first.w}×${first.h}`, `${group.items.length} images in ${group.volumes} volumes · ${first.w}×${first.h}`);
    const line = document.createElement('span');
    line.append(box, ` ${info}`);
    card.append(img, line);
    $('groups').append(card);
  }
  $('cut').hidden = !groups.length;
}

async function cut() {
  const removed = new Set(groups.filter(g => g.picked).flatMap(g => g.items));
  if (!removed.size) return status('Chưa tick ảnh nào.', 'Nothing is ticked.');
  $('results').replaceChildren();
  let made = 0;
  for (const [index, source] of sources.entries()) {
    const kept = pages.filter(p => p.source === index && !removed.has(p));
    if (!kept.length) continue;
    status(`Đang đóng gói ${source.name}...`, `Packing ${source.name}...`);
    const zip = new JSZip();
    for (const p of kept) zip.file(p.path, await p.read());
    const blob = await zip.generateAsync({ type: 'blob', compression: 'STORE' }, m => { $('bar').value = m.percent / 100; });
    saveLink($('results'), blob, `${source.name}-sach.${source.zip && /\.zip$/i.test(source.zip.name) ? 'zip' : 'cbz'}`);
    made += 1;
  }
  status(`Đã bỏ ${removed.size} ảnh. Bấm để tải ${made} file.`, `Removed ${removed.size} images. Tap to download ${made} file(s).`);
}

const run = task => async () => {
  $('go').disabled = $('cut').disabled = true;
  try {
    await task();
  } catch (e) {
    status(`Lỗi: ${e.message}. Truyện quá lớn thì hãy chọn ít tập hơn.`, `Error: ${e.message}. For large comics, choose fewer volumes.`);
  }
  $('go').disabled = $('cut').disabled = false;
};
$('go').onclick = run(scan);
$('cut').onclick = run(cut);
