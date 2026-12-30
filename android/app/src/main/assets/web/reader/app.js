// Tủ sách và màn hình đọc. Sách và tiến trình nằm trong IndexedDB của máy.
if (!Element.prototype.replaceChildren) {
  Element.prototype.replaceChildren = function (...nodes) { this.textContent = ''; this.append(...nodes); };
}

const db = new Promise((done, fail) => {
  const request = indexedDB.open('votrivalley-reader', 1);
  request.onupgradeneeded = () => {
    request.result.createObjectStore('books', { keyPath: 'id' });
    request.result.createObjectStore('files');
  };
  request.onsuccess = () => done(request.result);
  request.onerror = () => fail(request.error);
});

async function store(name, mode, action) {
  const base = await db;
  return new Promise((done, fail) => {
    const tx = base.transaction(name, mode);
    const request = action(tx.objectStore(name));
    tx.oncomplete = () => done(request?.result);
    tx.onerror = tx.onabort = () => fail(tx.error);
  });
}
const allBooks = () => store('books', 'readonly', s => s.getAll());
const putBook = book => store('books', 'readwrite', s => s.put(book));

const say = (vi, en) => { $('message').textContent = vi ? T(vi, en) : ''; };
const prefs = Object.assign({ size: 19, font: 'serif', theme: 'sepia', fit: 'page' }, JSON.parse(localStorage.getItem('reader.prefs') || '{}'));
const savePrefs = () => localStorage.setItem('reader.prefs', JSON.stringify(prefs));
const percentOf = book => Math.round((book.percent || 0) * 100);

// ---------- Tủ sách ----------

let covers = [];
function coverOf(book) {
  const box = Object.assign(document.createElement('div'), { className: 'cover' });
  if (book.cover) {
    const address = URL.createObjectURL(book.cover);
    covers.push(address);
    box.append(Object.assign(new Image(), { src: address, alt: '' }));
  } else {
    // sách không có bìa: vẽ bìa màu theo tên
    const hue = [...book.name].reduce((n, c) => (n * 31 + c.codePointAt(0)) % 360, 7);
    box.style.background = `linear-gradient(150deg, hsl(${hue} 38% 46%), hsl(${hue} 42% 30%))`;
    box.classList.add('plain');
    box.append(Object.assign(document.createElement('span'), { textContent: book.name }), Object.assign(document.createElement('i'), { textContent: book.type.toUpperCase() }));
  }
  return box;
}

const stateOf = book => (book.opened ? T(`Đã đọc ${percentOf(book)}%`, `${percentOf(book)}% read`) : T('Chưa đọc', 'Not started'));
const line = book => Object.assign(document.createElement('progress'), { max: 100, value: percentOf(book) });

async function shelf() {
  const books = (await allBooks()).sort((a, b) => (b.opened || b.added) - (a.opened || a.added));
  covers.forEach(URL.revokeObjectURL);
  covers = [];
  $('shelf').replaceChildren();

  const last = books.find(b => b.opened);
  $('resume').hidden = !last;
  if (last) {
    const text = document.createElement('div');
    text.append(Object.assign(document.createElement('small'), { textContent: T('Đọc tiếp', 'Continue reading') }),
      Object.assign(document.createElement('b'), { textContent: last.name }), line(last),
      Object.assign(document.createElement('em'), { textContent: stateOf(last) }));
    $('resume').replaceChildren(coverOf(last), text);
    $('resume').onclick = () => read(last.id);
  }

  if (!books.length) {
    const empty = Object.assign(document.createElement('div'), { className: 'empty' });
    empty.append(Object.assign(new Image(), { src: 'cat.png', alt: '' }),
      Object.assign(document.createElement('b'), { textContent: T('Tủ sách đang trống', 'Your shelf is empty') }),
      Object.assign(document.createElement('p'), { textContent: T('Bấm "Thêm sách" để mở EPUB, PDF, TXT hoặc CBZ.', 'Tap "Add books" to open EPUB, PDF, TXT or CBZ.') }));
    $('shelf').append(empty);
  }
  for (const book of books) {
    const card = Object.assign(document.createElement('div'), { className: 'book', tabIndex: 0 });
    const drop = Object.assign(document.createElement('button'), { type: 'button', className: 'drop', textContent: '✕', title: T('Bỏ khỏi tủ', 'Remove') });
    drop.onclick = async e => {
      e.stopPropagation();
      if (!confirm(T(`Bỏ "${book.name}" khỏi tủ sách? File gốc của bạn không bị xóa.`, `Remove "${book.name}" from the shelf? Your original file is kept.`))) return;
      await store('books', 'readwrite', s => s.delete(book.id));
      await store('files', 'readwrite', s => s.delete(book.id));
      shelf();
    };
    card.onclick = () => read(book.id);
    card.onkeydown = e => { if (e.key === 'Enter') read(book.id); };
    card.append(coverOf(book), Object.assign(document.createElement('b'), { textContent: book.name }),
      Object.assign(document.createElement('small'), { textContent: stateOf(book) }), line(book), drop);
    $('shelf').append(card);
  }
}

$('more').onclick = () => $('menu').showModal();
$('menuclose').onclick = () => $('menu').close();

$('files').onchange = async e => {
  const picked = [...e.target.files];
  e.target.value = '';
  navigator.storage?.persist?.();
  const known = new Set((await allBooks()).map(b => `${b.file}|${b.size}`));
  const bad = [];
  for (const [i, file] of picked.entries()) {
    say(`Đang thêm ${i + 1}/${picked.length}: ${file.name}`, `Adding ${i + 1}/${picked.length}: ${file.name}`);
    const type = file.name.slice(file.name.lastIndexOf('.') + 1).toLowerCase();
    if (!OPENERS[type]) { bad.push(file.name); continue; }
    if (known.has(`${file.name}|${file.size}`)) continue;
    try {
      const opened = await OPENERS[type](file);
      const id = `${Date.now()}-${i}-${Math.random().toString(36).slice(2, 8)}`;
      const cover = await opened.cover();
      await store('files', 'readwrite', s => s.put(file, id));
      await putBook({ id, file: file.name, size: file.size, type: type === 'zip' ? 'cbz' : type, cover: cover && await thumbnail(cover),
        name: file.name.replace(/\.[^.]+$/, ''), added: Date.now(), marks: [], rtl: !!opened.rtl });
    } catch (error) {
      bad.push(error?.name === 'QuotaExceededError' ? `${file.name} (${T('máy hết chỗ', 'out of space')})` : file.name);
    }
  }
  if (bad.length) say(`Không thêm được: ${bad.join(', ')}`, `Could not add: ${bad.join(', ')}`);
  else say('');
  shelf();
};

async function thumbnail(blob) {
  try {
    const bitmap = await createImageBitmap(blob);
    const k = Math.min(1, 320 / bitmap.width);
    const canvas = Object.assign(document.createElement('canvas'), { width: Math.round(bitmap.width * k), height: Math.round(bitmap.height * k) });
    canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    bitmap.close();
    return await new Promise(done => canvas.toBlob(done, 'image/jpeg', 0.8));
  } catch {
    return null;
  }
}

// ---------- Đọc ----------

let now = null;  // { book, data, at, urls, ticket }

async function read(id) {
  const book = await store('books', 'readonly', s => s.get(id));
  const file = await store('files', 'readonly', s => s.get(id));
  say('Đang mở sách...', 'Opening...');
  try {
    const data = await OPENERS[book.type](file);
    say('');
    now = { book, data, at: 0, urls: [], ticket: 0 };
    book.opened = Date.now();
    $('library').hidden = true;
    $('reader').hidden = false;
    $('reader').classList.remove('clean');
    window.Android?.reading(true);
    document.body.classList.add('reading');
    $('title').textContent = book.name;
    history.pushState({ reading: true }, '');
    apply();
    $('listen').hidden = data.kind !== 'text';
    const last = book.progress || { at: 0, frac: 0 };
    await go(Math.min(last.at, data.count - 1), last.frac);
    $('view').focus();
  } catch (e) {
    close();
    say(`Không mở được sách này: ${e.message}`, `Could not open this book: ${e.message}`);
  }
}

function apply() {
  $('reader').dataset.theme = prefs.theme;
  $('content').className = now?.data.kind === 'text' ? `text ${prefs.font}` : `pages ${prefs.fit === 'width' ? 'width' : ''}`;
  $('content').style.setProperty('--size', `${prefs.size}px`);
  $('font').value = prefs.font;
  $('theme').value = prefs.theme;
  $('fit').value = prefs.fit;
  $('direction').value = now?.book.rtl ? 'rtl' : 'ltr';
}

const release = urls => urls.forEach(URL.revokeObjectURL);

// Mở chương/trang "at", đặt vị trí cuộn ở tỉ lệ "frac" (1 = cuối).
async function go(at, frac = 0) {
  $('readhere').hidden = true;
  if (!now || at < 0 || at >= now.data.count) return;
  const session = now, ticket = ++session.ticket;
  const urls = [];
  const url = blob => { const u = URL.createObjectURL(blob); urls.push(u); return u; };
  let node;
  try {
    if (session.data.kind === 'text') node = await session.data.chapter(at, url);
    else {
      const page = await session.data.page(at);
      if (page instanceof Blob) {
        node = new Image();
        node.alt = '';
        node.src = url(page);
        await node.decode().catch(() => {});
      } else node = page;
    }
  } catch (e) {
    node = Object.assign(document.createElement('p'), { textContent: T(`Trang này bị lỗi: ${e.message}`, `This page is broken: ${e.message}`) });
  }
  if (now !== session || ticket !== session.ticket) return release(urls);
  release(session.urls);
  session.urls = urls;
  session.at = at;
  $('content').replaceChildren(node);
  if (typeof notes !== 'undefined') notes.paint();
  const view = $('view');
  view.scrollTop = frac * Math.max(0, view.scrollHeight - view.clientHeight);
  remember();
}

function position() {
  const view = $('view');
  const room = view.scrollHeight - view.clientHeight;
  return { at: now.at, frac: room > 0 ? view.scrollTop / room : 0 };
}

function progress(where) {
  const { data } = now;
  if (data.kind === 'pages') return data.count > 1 ? where.at / (data.count - 1) : 1;
  const total = data.weights.reduce((a, b) => a + b, 0);
  const before = data.weights.slice(0, where.at).reduce((a, b) => a + b, 0);
  const view = $('view');
  const frac = view.scrollHeight > view.clientHeight ? where.frac : 1;
  return Math.min(1, (before + data.weights[where.at] * (where.at === data.count - 1 ? frac : where.frac)) / total);
}

let timer = null;
function remember(wait = false) {
  if (!now) return;
  const where = position();
  now.book.progress = where;
  now.book.percent = progress(where);
  $('slider').value = Math.round(now.book.percent * 1000);
  $('where').textContent = now.data.kind === 'pages' ? `${now.at + 1}/${now.data.count}` : `${percentOf(now.book)}%`;
  $('mark').classList.toggle('on', now.book.marks.some(m => near(m, where)));
  clearTimeout(timer);
  const book = now.book;
  if (wait) timer = setTimeout(() => putBook(book), 400);
  else putBook(book);
}

const near = (a, b) => a.at === b.at && (now.data.kind === 'pages' || Math.abs(a.frac - b.frac) < 0.02);

function turn(step) {
  if (!now) return;
  const view = $('view');
  const room = view.scrollHeight - view.clientHeight;
  const screen = view.clientHeight - (now.data.kind === 'text' ? prefs.size * 2 : 40);
  if (step > 0) {
    if (view.scrollTop < room - 4) view.scrollTop += screen;
    else return go(now.at + 1, 0);
  } else if (view.scrollTop > 4) view.scrollTop -= screen;
  else return go(now.at - 1, 1);
  remember(true);
}
// Android gọi vào đây khi bấm nút âm lượng hoặc nút lật trang
window.turnPage = step => turn(step);

function close() {
  if (!now && $('reader').hidden) return;
  speech.stop();
  if (now) {
    remember();
    release(now.urls);
  }
  now = null;
  window.Android?.reading(false);
  $('content').replaceChildren();
  $('reader').hidden = true;
  $('library').hidden = false;
  document.body.classList.remove('reading');
  for (const id of ['toc', 'settings', 'notedlg']) if ($(id).open) $(id).close();
  $('selbar').hidden = true;
  shelf();
}

window.onpopstate = close;
$('back').onclick = () => history.back();
$('next').onclick = () => { speech.stop(); turn(1); };
$('prev').onclick = () => { speech.stop(); turn(-1); };
$('listen').onclick = () => (speech.on ? speech.stop() : speech.start());
$('p-play').onclick = () => speech.pause();
$('p-back').onclick = () => speech.skip(-1);
$('p-fwd').onclick = () => speech.skip(1);
$('p-stop').onclick = () => speech.stop();
$('p-sleep').onclick = () => speech.sleep();
$('p-rate').onclick = () => {
  const rates = [0.8, 1, 1.25, 1.5, 2];
  prefs.rate = rates[(rates.indexOf(prefs.rate || 1) + 1) % rates.length];
  savePrefs();
  speech.restart();
};
$('view').onscroll = () => remember(true);
$('view').onclick = e => {
  if (!now || String(window.getSelection())) return;
  const marked = e.target.closest('mark');
  if (marked) return notes.edit(marked.dataset.id);
  const x = e.clientX / window.innerWidth;
  const forward = now.book.rtl ? x < 0.3 : x > 0.7;
  const backward = now.book.rtl ? x > 0.7 : x < 0.3;
  if (forward) turn(1);
  else if (backward) turn(-1);
  else if (!speech.tap(e.clientX, e.clientY)) {
    const where = position();
    $('reader').classList.toggle('clean');
    requestAnimationFrame(() => { const v = $('view'); v.scrollTop = where.frac * Math.max(0, v.scrollHeight - v.clientHeight); });
  }
};
document.addEventListener('keydown', e => {
  if (!now || document.querySelector('dialog[open]')) return;
  const rtl = now.book.rtl;
  const forward = ['PageDown', ' ', rtl ? 'ArrowLeft' : 'ArrowRight'];
  const backward = ['PageUp', rtl ? 'ArrowRight' : 'ArrowLeft'];
  if (forward.includes(e.key)) { e.preventDefault(); turn(1); }
  if (backward.includes(e.key)) { e.preventDefault(); turn(-1); }
});
$('slider').onchange = () => {
  if (!now) return;
  const target = $('slider').value / 1000;
  const { data } = now;
  if (data.kind === 'pages') return go(Math.round(target * (data.count - 1)));
  const total = data.weights.reduce((a, b) => a + b, 0);
  let left = target * total, at = 0;
  while (at < data.count - 1 && left > data.weights[at]) left -= data.weights[at++];
  go(at, Math.min(1, left / data.weights[at]));
};
window.addEventListener('resize', () => { if (now && now.data.kind === 'pages') apply(); });
document.addEventListener('visibilitychange', () => { if (now && document.hidden) remember(); });

// ---------- Mục lục, đánh dấu, cách đọc ----------

function entry(label, action, on) {
  const button = Object.assign(document.createElement('button'), { type: 'button', textContent: label, className: on ? 'on' : '' });
  button.onclick = () => { $('toc').close(); action(); };
  return button;
}

$('tocopen').onclick = () => {
  const { book, data, at } = now;
  const toc = data.toc.length ? data.toc : [];
  const current = toc.filter(([i]) => i <= at).pop();
  $('tocmarks').replaceChildren(...book.marks.map(m => entry(`🔖 ${m.label}`, () => go(m.at, m.frac))));
  $('toclist').replaceChildren(...toc.map(item => entry(item[1] || `${item[0] + 1}`, () => go(item[0]), item === current)));
  $('tocnotes').replaceChildren(...(book.notes || []).map(n => entry(`🖍 ${n.text.slice(0, 80)}${n.note ? ` — ${n.note.slice(0, 80)}` : ''}`, () => notes.show(n))));
  if (!toc.length) $('toclist').append(Object.assign(document.createElement('p'), { textContent: T('Sách này không có mục lục.', 'This book has no contents.') }));
  $('toc').showModal();
};
$('mark').onclick = () => {
  const where = position();
  const marks = now.book.marks;
  const found = marks.findIndex(m => near(m, where));
  if (found >= 0) marks.splice(found, 1);
  else {
    const chapter = now.data.toc.filter(([i]) => i <= now.at).pop()?.[1];
    const spot = now.data.kind === 'pages' ? T(`Trang ${now.at + 1}`, `Page ${now.at + 1}`) : `${Math.round(progress(where) * 100)}%`;
    marks.push({ ...where, label: chapter ? `${chapter} · ${spot}` : spot });
    marks.sort((a, b) => a.at - b.at || a.frac - b.frac);
  }
  remember();
};
$('tocclose').onclick = () => $('toc').close();
$('setopen').onclick = () => {
  const list = speech.best('vi');
  $('voice').replaceChildren(new Option(T('Giọng đọc: tự chọn giọng hay nhất', 'Voice: best available'), ''),
    ...list.map(v => new Option(v.label, v.name)));
  $('voice').value = list.some(v => v.name === prefs.voice) ? prefs.voice : '';
  $('rate').value = String(prefs.rate || 1);
  $('settings').showModal();
};
$('voice').onchange = () => { prefs.voice = $('voice').value; savePrefs(); speech.restart(); };
$('rate').onchange = () => { prefs.rate = Number($('rate').value); savePrefs(); speech.restart(); };
$('setclose').onclick = () => $('settings').close();

// chọn giọng ngay trên thanh phát, bấm là đọc lại câu đang đứng bằng giọng mới
function voiceList() {
  const list = speech.best('vi');
  const chosen = list.some(v => v.name === prefs.voice) ? prefs.voice : '';
  $('voicelist').replaceChildren(...[{ name: '', label: T('Tự chọn giọng hay nhất', 'Best available') }, ...list].map(v => {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = v.label;
    button.className = v.name === chosen ? 'on' : '';
    button.onclick = () => { prefs.voice = v.name; savePrefs(); voiceList(); speech.restart(); };
    return button;
  }));
  $('voicehint').textContent = list.length > 1 ? '' : T('Máy này mới có một giọng tiếng Việt. Trên máy tính, mở bằng Microsoft Edge sẽ có thêm giọng tự nhiên. Trên Android, tải thêm trong Cài đặt → Chuyển văn bản thành giọng nói.',
    'This device has only one Vietnamese voice. On a computer, Microsoft Edge offers more natural ones. On Android, add voices under Settings → Text-to-speech.');
}
$('p-voice').onclick = async () => { await speech.ready(); voiceList(); $('voicedlg').showModal(); };
$('voiceclose').onclick = () => $('voicedlg').close();

function change(update) {
  const where = position();
  update();
  savePrefs();
  apply();
  requestAnimationFrame(() => { const v = $('view'); v.scrollTop = where.frac * Math.max(0, v.scrollHeight - v.clientHeight); remember(true); });
}
$('smaller').onclick = () => change(() => { prefs.size = Math.max(13, prefs.size - 2); });
$('bigger').onclick = () => change(() => { prefs.size = Math.min(39, prefs.size + 2); });
for (const id of ['font', 'theme', 'fit']) $(id).onchange = () => change(() => { prefs[id] = $(id).value; });
$('direction').onchange = () => change(() => { now.book.rtl = $('direction').value === 'rtl'; });

// ---------- Xuất / nhập tiến trình ----------

$('export').onclick = async () => {
  $('menu').close();
  const books = (await allBooks()).filter(b => b.opened).map(({ file, size, progress, percent, marks, notes: list, opened, rtl }) =>
    ({ file, size, progress, percent, marks, notes: list, opened, rtl }));
  if (!books.length) return say('Chưa có tiến trình nào để xuất.', 'Nothing to export yet.');
  const text = JSON.stringify({ app: 'votrivalley-reader', books }, null, 1);
  if (window.Android) {
    window.Android.save('votrivalley-reader.json', text);
    return say('Đã lưu vào thư mục Downloads.', 'Saved to Downloads.');
  }
  const link = Object.assign(document.createElement('a'), { href: URL.createObjectURL(new Blob([text], { type: 'application/json' })), download: 'votrivalley-reader.json' });
  link.click();
};

$('import').onchange = async e => {
  const file = e.target.files[0];
  e.target.value = '';
  if (!file) return;
  $('menu').close();
  try {
    const saved = JSON.parse(await file.text());
    if (saved.app !== 'votrivalley-reader') throw new Error('app');
    const mine = await allBooks();
    let done = 0;
    for (const item of saved.books) {
      const book = mine.find(b => b.file === item.file && b.size === item.size);
      if (!book || (book.opened || 0) >= item.opened) continue;  // giữ tiến trình mới hơn
      const marks = (Array.isArray(item.marks) ? item.marks : []).map(m => ({ at: Number(m.at) || 0, frac: Number(m.frac) || 0, label: String(m.label) }));
      Object.assign(book, { progress: { at: Number(item.progress?.at) || 0, frac: Number(item.progress?.frac) || 0 },
        percent: Number(item.percent) || 0, marks, notes: notes.clean(item.notes), opened: Number(item.opened) || 0, rtl: !!item.rtl });
      await putBook(book);
      done += 1;
    }
    say(`Đã cập nhật tiến trình ${done} cuốn.`, `Updated ${done} book(s).`);
    shelf();
  } catch {
    say('File này không phải file tiến trình của Reader.', 'This is not a Reader progress file.');
  }
};

if ('serviceWorker' in navigator && location.protocol === 'https:' && !window.Android) navigator.serviceWorker.register('sw.js');
shelf();
