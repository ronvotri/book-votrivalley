const $ = id => document.getElementById(id);
let tab = 'make', pages = [], books = [], art = null, joinArt = null, busy = false, suggested = '', joinSuggested = '';
const lost = [];

translatePage();
$('ui').textContent = UI === 'en' ? '🌐 VI' : '🌐 EN';
$('ui').onclick = () => { if (!busy) { localStorage.setItem('ui', UI === 'en' ? 'vi' : 'en'); location.reload(); } };
const status = (text, value) => {
  $('status').textContent = t(text);
  if (value !== undefined) { $('bar').value = value; $('percent').textContent = Math.round(value * 100) + '%'; }
};

// nhớ lựa chọn giữa các lần mở
for (const id of ['sections', 'joinsections', 'preset']) {
  const saved = localStorage.getItem('comics.' + id);
  if (saved && [...$(id).options].some(o => o.value === saved)) $(id).value = saved;
  $(id).addEventListener('change', () => localStorage.setItem('comics.' + id, $(id).value));
}
for (const id of ['gray', 'crop', 'split', 'rtl', 'webtoon', 'cbz', 'epub', 'pdf']) {
  const saved = localStorage.getItem('comics.' + id);
  if (saved !== null) $(id).checked = saved === '1';
  $(id).addEventListener('change', () => localStorage.setItem('comics.' + id, $(id).checked ? '1' : '0'));
}

document.querySelectorAll('nav button').forEach(b => b.onclick = () => {
  if (busy) return;
  tab = b.dataset.tab;
  document.querySelectorAll('nav button').forEach(x => x.classList.toggle('on', x === b));
  $('make').hidden = tab !== 'make';
  $('merge').hidden = tab !== 'merge';
  $('go').textContent = t(tab === 'make' ? '▶ Tạo truyện' : '▶ Ghép truyện');
});

// gợi ý chia tập: tính lại khi danh sách hoặc chất lượng đổi
let plan = { volumes: [], sizes: [], best: 1 }, planTimer = 0, planRound = 0;
const perFile = () => Math.max(1, Math.min(Math.floor(+$('each').value) || plan.best, Math.max(1, plan.volumes.length)));
function showPlan() {
  const rows = plan.volumes.length > 1 ? bundle(plan.volumes, perFile()).map(([a, b], k) => {
    const size = plan.sizes.slice(a - 1, b).reduce((x, y) => x + y, 0);
    return Object.assign(document.createElement('div'), { textContent: t(`Phần ${k + 1}: tập ${span(a, b)} · khoảng ${human(size)}`) });
  }) : [];
  $('plan').replaceChildren(...rows);
}
function planSoon() {
  $('smart').hidden = $('sections').value !== 'smart';
  clearTimeout(planTimer);
  if (!$('smart').hidden) planTimer = setTimeout(recount, 200);
}
async function recount() {
  const round = ++planRound, volumes = volumesOf(pages);
  plan = { volumes, sizes: [], best: 1 };
  showPlan();
  if (volumes.length < 2) { $('tip').textContent = t('Thêm thư mục có nhiều tập để xem gợi ý chia.'); return; }
  $('tip').textContent = t('Đang ước dung lượng...');
  try {
    const sizes = await volumeSizes(volumes, options());
    if (round !== planRound) return;
    const best = suggestEach(sizes), total = human(sizes.reduce((a, b) => a + b, 0));
    plan = { volumes, sizes, best };
    $('each').value = Math.min(best, volumes.length);
    $('tip').textContent = t(best < volumes.length ? `${volumes.length} tập, khoảng ${total}. Gợi ý: ${best} tập mỗi file.`
      : `${volumes.length} tập, khoảng ${total}. Đủ nhỏ để gộp một file.`);
    showPlan();
  } catch (error) {
    if (round === planRound) $('tip').textContent = t(error.message);
  }
}
$('each').oninput = showPlan;
$('less').onclick = () => { $('each').value = Math.max(1, perFile() - 1); showPlan(); };
$('more').onclick = () => { $('each').value = Math.min(perFile() + 1, Math.max(1, plan.volumes.length)); showPlan(); };
$('usebest').onclick = () => { $('each').value = plan.best; showPlan(); };
for (const id of ['sections', 'preset', 'gray', 'crop', 'split', 'webtoon']) $(id).addEventListener('change', planSoon);
$('sections').value === 'smart' && setTimeout(planSoon);

function show(id, selected = []) {
  const list = id === 'pages' ? pages : books;
  $(id).replaceChildren(...list.map((x, i) => new Option(id === 'pages' ? t(x.label) : x.name, i, false, selected.includes(i))));
  if (id === 'pages') {
    const volumes = new Set(pages.map(p => p.volume)).size;
    $('count').textContent = pages.length ? t(`${pages.length} trang · ${volumes} tập`) : t('Chưa có trang nào');
    const title = pages.length ? pages[0].root : '';
    if ($('title').value === suggested) $('title').value = suggested = title;
    planSoon();
  } else {
    const title = books.length ? `${stem(books[0].name)} ${UI === 'en' ? '(merged)' : '(ghép)'}` : '';
    if ($('jointitle').value === joinSuggested) $('jointitle').value = joinSuggested = title;
    const at = $('coverbook').value;
    $('coverbook').replaceChildren(...(books.length ? books : [0]).map((_, i) => new Option(t(`Tập ${i + 1}`), i)));
    if (+at < books.length) $('coverbook').value = at;
  }
}

// nút Lên / Xuống / Bỏ / Xóa hết cho cả hai danh sách
for (const row of document.querySelectorAll('[data-list]')) {
  const id = row.dataset.list;
  for (const [label, action] of [['Lên', -1], ['Xuống', 1], ['Bỏ', 0], ['Xóa hết', null]]) {
    const button = Object.assign(document.createElement('button'), { type: 'button', className: 'soft', textContent: t(label) });
    button.onclick = () => {
      if (busy) return;
      const list = id === 'pages' ? pages : books, picked = [...$(id).selectedOptions].map(o => +o.value);
      if (action === null) { list.length = 0; return show(id); }
      if (action === 0) { for (const i of picked.reverse()) list.splice(i, 1); return show(id); }
      if (!picked.length || picked[0] + action < 0 || picked.at(-1) + action >= list.length) return;
      for (const i of action < 0 ? picked : [...picked].reverse()) [list[i], list[i + action]] = [list[i + action], list[i]];
      show(id, picked.map(i => i + action));
    };
    row.append(button);
  }
}

async function addPages(input) {
  const files = [...input.files];
  input.value = '';
  if (!files.length || busy) return;
  busy = true;
  status('Đang đọc file...', 0);
  try {
    const skipped = [], found = await collect(files, skipped);
    const root = files[0].webkitRelativePath ? files[0].webkitRelativePath.split('/')[0] : stem(files[0].name);
    pages.push(...found.map(p => ({ ...p, root })));
    show('pages');
    status(skipped.length ? `Bỏ qua: ${skipped.join(', ')}` : found.length ? 'Sẵn sàng' : 'Không tìm thấy trang truyện nào.');
  } finally {
    busy = false;
  }
}
// chọn file xong mới xử lý: giữ bản sao danh sách vì input bị xóa ngay
$('files').onchange = e => addPages(e.target);
$('folder').onchange = e => addPages(e.target);
if (!('webkitdirectory' in $('folder'))) $('folder').parentElement.onclick = () => status('Trình duyệt này không chọn được thư mục, hãy chọn nhiều file.');
$('parts').onchange = e => { books.push(...e.target.files); e.target.value = ''; show('books'); };

$('art').onchange = e => { art = e.target.files[0] || art; $('artname').textContent = art ? art.name : t('Bìa: trang đầu'); };
$('joinart').onchange = e => { joinArt = e.target.files[0] || joinArt; $('joinname').textContent = joinArt ? joinArt.name : t('Chưa chọn ảnh bìa'); };
$('covermode').onchange = () => {
  const own = $('covermode').value === 'book';
  $('coverbook').hidden = !own;
  $('coverpick').hidden = own;
  $('joinname').hidden = own;
};

const options = () => ({ preset: $('preset').value, gray: $('gray').checked, crop: $('crop').checked, split: $('split').checked, rtl: $('rtl').checked, webtoon: $('webtoon').checked });
const human = n => n >= 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`;
const filePage = file => ({ label: file.name, bytes: async () => new Uint8Array(await file.arrayBuffer()) });

$('try').onclick = async () => {
  if (busy) return;
  if (!pages.length) return status('Thêm ảnh trước đã.');
  busy = true;
  try {
    const picks = [...new Set([0, Math.floor(pages.length / 2), pages.length - 1])];
    let before = 0, after = 0, count = 0, sample = null;
    for (const i of picks) {
      const got = await render(pages[i], options());
      before += got.size;
      after += got.parts.reduce((s, p) => s + p.data.length, 0);
      count++;
      if (!sample || i === Math.floor(pages.length / 2)) sample = got;
    }
    const figure = (title, node) => { const f = document.createElement('figure'); f.append(node, t(title)); return f; };
    const result = Object.assign(new Image(), { src: URL.createObjectURL(new Blob([sample.parts[0].data])) });
    $('preview').replaceChildren(figure('Trước', sample.canvas), figure('Sau', result));
    const total = n => human(n * pages.length / count);
    status(before ? `Ảnh gốc ${total(before)} → sau khi nén khoảng ${total(after)} (ước tính)` : 'Sẵn sàng');
  } catch (error) {
    status('Lỗi: ' + error.message);
  } finally {
    busy = false;
  }
};

function offer(name, blob) {
  $('results').append(Object.assign(document.createElement('a'), { href: URL.createObjectURL(blob), download: name, textContent: t('Tải ' + name) }));
}

async function output(done, title, formats, rtl, marks) {
  for (const kind of formats) {
    status(`Đang tạo ${kind.toUpperCase()}...`);
    offer(`${safe(title)}.${kind}`, await WRITERS[kind](done, title, rtl, marks));
  }
}

async function make(formats) {
  const o = options(), mode = $('sections').value, title = $('title').value.trim() || pages[0].root || 'Truyện';
  let groups = new Map();
  for (const p of pages) {
    const key = mode === 'split' ? p.volume : '';
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(p);
  }
  if (mode === 'smart') {
    const volumes = volumesOf(pages);
    const parts = bundle(volumes, plan.volumes.length > 1 ? perFile() : Math.max(1, volumes.length));
    if (parts.length > 1) groups = new Map(parts.map(([a, b, list], k) => [t(`Phần ${k + 1} (tập ${span(a, b)})`), list]));
  }
  let index = 0;
  const total = pages.length, skipped = [];
  for (const [volume, list] of groups) {
    const done = [], marks = [];
    let last = null;
    for (const page of art ? [filePage(art), ...list] : list) {
      const cover = art && page.volume === undefined;
      status(`Xử lý ảnh ${Math.min(index + 1, total)}/${total}`, index / total * 0.9);
      if (!cover) index++;
      try {
        const got = await render(page, o, cover);
        if (!cover && (mode === 'toc' || mode === 'smart') && page.volume !== last) { marks.push([marks.length ? done.length : 0, page.volume]); last = page.volume; }
        done.push(...got.parts);
      } catch (error) {
        console.error(error);
        skipped.push(page.label);
      }
    }
    if (!done.length) throw new Error('Không đọc được ảnh nào.');
    await output(done, groups.size > 1 ? `${title} - ${volume}` : title, formats, o.rtl, marks);
  }
  return skipped;
}

async function merge(formats) {
  const mode = $('covermode').value, skipped = [];
  const volumes = [];
  for (const book of books) {
    const found = await collect([book], skipped);
    if (!found.length) throw new Error('Không tìm thấy trang truyện nào.');
    volumes.push(mode === 'replace' ? found.slice(1) : found);
  }
  const list = volumes.flatMap((v, k) => v.map(p => ({ ...p, volume: stem(books[k].name) })));
  if (mode === 'book') {
    const start = volumes.slice(0, +$('coverbook').value).reduce((s, v) => s + v.length, 0);
    list.unshift(...list.splice(start, 1));
  } else {
    list.unshift(filePage(joinArt));
  }
  const done = [], marks = [];
  let last = null;
  // ghép giữ nguyên ảnh: khung rất lớn để không thu nhỏ
  for (const [i, page] of list.entries()) {
    status(`Ghép trang ${i + 1}/${list.length}`, i / list.length * 0.9);
    try {
      const bytes = page.bytes ? await page.bytes() : null;
      const info = bytes && isJpeg(bytes) ? jpegInfo(bytes) : null;
      let part;
      if (info && !info.rotated && info.channels !== 4) part = { data: bytes, width: info.width, height: info.height };
      else {
        const canvas = bytes ? await decode(bytes) : await page.render();
        part = { data: bytes && isPng(bytes) ? bytes : await toBytes(canvas, 'image/jpeg', 0.9), width: canvas.width, height: canvas.height };
      }
      if (page.volume && i && page.volume !== last) { marks.push([marks.length ? done.length : 0, page.volume]); last = page.volume; }
      done.push(part);
    } catch (error) {
      console.error(error);
      skipped.push(page.label);
    }
  }
  const title = $('jointitle').value.trim() || joinSuggested;
  await output(done, title, formats, $('joinrtl').checked, $('joinsections').value === 'toc' ? marks : []);
  return skipped;
}

$('go').onclick = async () => {
  if (busy) return;
  const formats = ['cbz', 'epub', 'pdf'].filter(k => $(k).checked);
  if (!formats.length) return status('Chọn ít nhất một định dạng.');
  if (tab === 'make' && !pages.length) return status('Thêm ảnh trước đã.');
  if (tab === 'merge' && books.length < 2) return status('Thêm ít nhất 2 tập để ghép.');
  if (tab === 'merge' && $('covermode').value !== 'book' && !joinArt) return status('Chưa chọn ảnh bìa mới.');
  busy = true;
  $('go').disabled = true;
  $('results').replaceChildren();
  try {
    const skipped = await (tab === 'make' ? make(formats) : merge(formats));
    status(skipped.length ? `Bỏ qua: ${skipped.join(', ')}` : 'Xong rồi! Bấm để tải về.', 1);
  } catch (error) {
    console.error(error);
    status('Lỗi: ' + (error.message || error));
  } finally {
    busy = false;
    $('go').disabled = false;
  }
};

// hiện một lần sau mỗi bản cập nhật
const VERSION = '1.7';
const NEWS_ID = VERSION;  // đổi mỗi lần có tin mới
if ($('news').querySelector('li') && localStorage.getItem('comics.seen') !== NEWS_ID) $('news').showModal();
$('seen').onclick = () => $('news').close();
$('news').addEventListener('close', () => localStorage.setItem('comics.seen', NEWS_ID));

$('discord').onclick = () => window.open('https://discord.gg/z36Hb9775K', '_blank', 'noopener');
$('donate').onclick = () => $('support').showModal();
$('close').onclick = () => $('support').close();
$('copy').onclick = async () => { await navigator.clipboard.writeText('0161000887445'); $('copy').textContent = t('Đã chép'); };
