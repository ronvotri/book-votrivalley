const $ = id => document.getElementById(id);
let tab = 'scan', source = [], queue = [], busy = false;

translatePage();
$('ui').textContent = UI === 'en' ? '🌐 VI' : '🌐 EN';
$('ui').onclick = () => { if (!busy) { localStorage.setItem('ui', UI === 'en' ? 'vi' : 'en'); location.reload(); } };

const status = (text, value) => {
  $('status').textContent = t(text);
  if (value !== undefined) { $('bar').value = value; $('percent').textContent = Math.round(value * 100) + '%'; }
};

document.querySelectorAll('nav button').forEach(b => b.onclick = () => {
  if (busy) return;
  tab = b.dataset.tab;
  $('covermode').hidden = tab !== 'merge';
  $('scanonly').hidden = tab !== 'scan';
  document.querySelectorAll('nav button').forEach(x => x.classList.toggle('on', x === b));
  $('scan').hidden = tab !== 'scan';
  $('merge').hidden = tab !== 'merge';
  $('go').textContent = tab === 'scan' ? t('▶ Bắt đầu OCR') : t('▶ Ghép sách');
  showCover();
});

const choose = files => {
  if (!files.length) return;
  source = [...files].sort((a, b) => a.name.localeCompare(b.name, 'vi', { numeric: true }));
  $('chosen').textContent = source.length === 1 ? source[0].name : t(`${source.length} ảnh`);
};
$('book').onchange = e => choose(e.target.files);
$('images').onchange = e => choose(e.target.files);

// tên file ghép lấy theo quyển đầu tiên
const joined = () => `${queue[0].name.replace(/\.[^.]+$/, '')} ${UI === 'en' ? '(merged)' : '(ghép)'}`;
const showQueue = () => {
  $('queue').replaceChildren(...queue.map(f => Object.assign(document.createElement('li'), { textContent: f.name })));
  $('coverbook').replaceChildren(...(queue.length ? queue : [null]).map((_, i) => new Option(i + 1, i)));
};

// Bìa: ảnh mới người dùng chọn, và cách dùng khi ghép
let newCover = null;
function showCover() {
  const fromBook = tab === 'merge' && $('covermode').value === 'book';
  $('coverbook').hidden = !fromBook;
  $('coverpick').hidden = fromBook;
  $('covername').textContent = fromBook ? t('Dùng bìa của quyển đã chọn') : newCover ? newCover.name
    : t(tab === 'scan' ? 'Giữ bìa gốc' : 'Chưa chọn ảnh bìa');
}
$('covermode').onchange = showCover;
$('coverfile').onchange = e => { newCover = e.target.files[0] || newCover; e.target.value = ''; showCover(); };
const coverChoice = () => tab === 'merge' && $('covermode').value === 'book'
  ? { mode: 'book', index: +$('coverbook').value } : { mode: $('covermode').value, file: newCover };

$('lang').value = localStorage.getItem('lang') === 'eng' ? 'eng' : 'vie';
$('lang').onchange = () => localStorage.setItem('lang', $('lang').value);
// nhớ lựa chọn làm sạch giữa các lần mở
for (const id of ['ads', 'typos']) {
  $(id).checked = localStorage.getItem(id) !== '0';
  $(id).onchange = () => localStorage.setItem(id, $(id).checked ? '1' : '0');
}
$('rules').value = localStorage.getItem('rules') || '';
$('rules').oninput = () => localStorage.setItem('rules', $('rules').value);
const cleanRules = () => $('ads').checked || $('typos').checked
  ? { text: $('rules').value, ads: $('ads').checked, typos: $('typos').checked } : null;

$('discord').onclick = () => DISCORD ? window.open(DISCORD, '_blank', 'noopener') : status('Link Discord sẽ được cập nhật sau.');
$('donate').onclick = () => $('support').showModal();
$('close').onclick = () => $('support').close();
$('copy').onclick = async () => { await navigator.clipboard.writeText('0161000887445'); $('copy').textContent = t('Đã chép'); };
const DISCORD = 'https://discord.gg/z36Hb9775K';
$('parts').onchange = e => { queue.push(...e.target.files); e.target.value = ''; showQueue(); };
$('clear').onclick = () => { if (!busy) { queue = []; showQueue(); } };

// pdf.js 3 bản legacy: bản 4 dùng cú pháp mà iOS trước 16.4 không hiểu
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

// Trả về số trang và hàm lấy ảnh từng trang, để không giữ cả cuốn trong bộ nhớ
async function pages() {
  const first = source[0], name = first.name.toLowerCase();
  if (name.endsWith('.pdf')) {
    const pdfjs = await loadPdfjs();
    const doc = await pdfjs.getDocument({ data: await first.arrayBuffer(), isEvalSupported: false }).promise;
    return { count: doc.numPages, get: async i => {
      const p = await doc.getPage(i + 1), viewport = p.getViewport({ scale: 1600 / p.getViewport({ scale: 1 }).width });
      const canvas = Object.assign(document.createElement('canvas'), { width: viewport.width, height: viewport.height });
      await p.render({ canvasContext: canvas.getContext('2d'), viewport }).promise;
      return canvas;
    } };
  }
  const blobs = name.endsWith('.epub') ? await epubImages(first) : source;
  if (!blobs.length) throw new Error('EPUB này không có ảnh trang (có thể đã là sách chữ).');
  return { count: blobs.length, get: async i => {
    const image = await createImageBitmap(blobs[i]);
    const scale = image.width < 1400 || image.width > 2400 ? 1600 / image.width : 1;
    const canvas = Object.assign(document.createElement('canvas'), { width: image.width * scale, height: image.height * scale });
    canvas.getContext('2d').drawImage(image, 0, 0, canvas.width, canvas.height);
    return canvas;
  } };
}

async function convert() {
  status('Đang tải bộ nhận dạng chữ...', 0);
  const worker = await Tesseract.createWorker($('lang').value);
  try {
    await worker.setParameters({ tessedit_pageseg_mode: '4' });
    const book = await pages(), texts = [];
    for (let i = 0; i < book.count; i++) {
      status(`Đang nhận dạng ${i + 1}/${book.count}. Giữ trang này mở.`, i / book.count);
      texts.push((await worker.recognize(fixDropCaps(await book.get(i)))).data.text.normalize('NFC'));
    }
    const title = source.length === 1 ? source[0].name.replace(/\.[^.]+$/, '') : 'Sách từ ảnh';
    const english = $('lang').value === 'eng';
    let rules = cleanRules();
    if (rules && english) rules = { ...rules, typos: false };  // sửa lỗi chính tả chỉ dành cho tiếng Việt
    let body = texts;
    if (rules !== null) {
      const lines = texts.map(t => t.split('\n')), clean = cleaner(rules, lines);
      body = lines.map(page => page.map(l => l.trim() ? clean(l) || null : l).filter(l => l !== null).join('\n'));
    }
    const list = chapters(body), epub = new Epub(title, english ? 'en' : 'vi');
    const first = await book.get(0);
    await epub.cover(await prepareCover(newCover || first, first));
    list.forEach((c, i) => epub.chapter(`ch${i}.xhtml`, c.title, `<h1>${esc(c.title)}</h1>` + c.blocks.map(p => `<p>${esc(p)}</p>`).join('')));
    return { title: title + ' - OCR', txt: toText(title, list), epub: await epub.blob() };
  } finally {
    await worker.terminate();
  }
}

// Trình duyệt tự dàn trang tiếng Việt; người dùng chọn "Lưu dưới dạng PDF" trong hộp thoại In
function offerPdf(title, text) {
  const button = Object.assign(document.createElement('button'), { type: 'button', textContent: t('Lưu PDF (chọn "Lưu dưới dạng PDF")') });
  button.onclick = () => {
    const frame = Object.assign(document.createElement('iframe'), { hidden: true });
    frame.srcdoc = `<!DOCTYPE html><meta charset="utf-8"><title>${esc(title)}</title><style>@page{size:A5;margin:14mm}body{font:12pt/1.45 Georgia,"Times New Roman",serif}p{margin:0 0 .7em;text-align:justify}</style>`
      + text.replace(/^\ufeff/, '').split(/\n\s*\n/).map(p => `<p>${esc(p.trim())}</p>`).join('');
    frame.onload = () => { frame.contentWindow.focus(); frame.contentWindow.print(); };
    document.body.append(frame);
  };
  $('results').append(button);
}

function offer(name, blob) {
  const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(blob), download: name, textContent: t('Tải ' + name) });
  $('results').append(a);
}

$('go').onclick = async () => {
  if (!$('txt').checked && !$('epub').checked && !$('pdf').checked) return status('Hãy chọn ít nhất một định dạng.');
  if (tab === 'scan' && !source.length) return status('Hãy chọn sách trước.');
  if (tab === 'merge') {
    const mode = $('covermode').value;
    if (!queue.length || (queue.length < 2 && mode === 'book')) return status('Cần ít nhất 2 file để ghép (1 file nếu chỉ thay bìa).');
    if (mode !== 'book' && !newCover) return status('Hãy chọn ảnh bìa mới.');
  }
  busy = true;
  $('go').disabled = true;
  $('results').replaceChildren();
  try {
    const result = tab === 'scan' ? await convert() : { title: joined(), ...await merge(queue, joined(), coverChoice(), null, $('sections').value === 'toc') };
    if ($('epub').checked) offer(result.title + '.epub', result.epub);
    if ($('txt').checked) offer(result.title + '.txt', new Blob([result.txt], { type: 'text/plain;charset=utf-8' }));
    if ($('pdf').checked) offerPdf(result.title, result.txt);
    status('Xong rồi! Bấm để tải về.', 1);
  } catch (error) {
    console.error(error);
    status('Lỗi: ' + (error.message || error));
  } finally {
    busy = false;
    $('go').disabled = false;
  }
};

$('sections').value = localStorage.getItem('sections') === 'joined' ? 'joined' : 'toc';
$('sections').onchange = () => localStorage.setItem('sections', $('sections').value);

// bảng "Có gì mới": hiện một lần sau mỗi bản cập nhật
const VERSION = '1.8';
if ($('news').querySelector('li') && localStorage.getItem('seen') !== VERSION) $('news').showModal?.();
$('gotit').onclick = () => $('news').close();
$('news').onclose = () => localStorage.setItem('seen', VERSION);
