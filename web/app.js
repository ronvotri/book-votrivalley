const $ = id => document.getElementById(id);
let tab = 'scan', source = [], queue = [], busy = false;

const status = (text, value) => {
  $('status').textContent = text;
  if (value !== undefined) { $('bar').value = value; $('percent').textContent = Math.round(value * 100) + '%'; }
};

document.querySelectorAll('nav button').forEach(b => b.onclick = () => {
  if (busy) return;
  tab = b.dataset.tab;
  document.querySelectorAll('nav button').forEach(x => x.classList.toggle('on', x === b));
  $('scan').hidden = tab !== 'scan';
  $('merge').hidden = tab !== 'merge';
  $('go').textContent = tab === 'scan' ? '▶ Bắt đầu OCR' : '▶ Ghép file';
});

const choose = files => {
  if (!files.length) return;
  source = [...files].sort((a, b) => a.name.localeCompare(b.name, 'vi', { numeric: true }));
  $('chosen').textContent = source.length === 1 ? source[0].name : `${source.length} ảnh`;
};
$('book').onchange = e => choose(e.target.files);
$('images').onchange = e => choose(e.target.files);

// tên file ghép lấy theo quyển đầu tiên
const joined = () => `${queue[0].name.replace(/\.[^.]+$/, '')} (ghép)`;
const showQueue = () => $('queue').replaceChildren(...queue.map(f => Object.assign(document.createElement('li'), { textContent: f.name })));
$('parts').onchange = e => { queue.push(...e.target.files); e.target.value = ''; showQueue(); };
$('clear').onclick = () => { if (!busy) { queue = []; showQueue(); } };

// Trả về số trang và hàm lấy ảnh từng trang, để không giữ cả cuốn trong bộ nhớ
async function pages() {
  const first = source[0], name = first.name.toLowerCase();
  if (name.endsWith('.pdf')) {
    const pdfjs = await import('https://cdn.jsdelivr.net/npm/pdfjs-dist@4.8.69/build/pdf.min.mjs');
    pdfjs.GlobalWorkerOptions.workerSrc = 'https://cdn.jsdelivr.net/npm/pdfjs-dist@4.8.69/build/pdf.worker.min.mjs';
    const doc = await pdfjs.getDocument({ data: await first.arrayBuffer() }).promise;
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
  status('Đang tải bộ nhận dạng tiếng Việt...', 0);
  const worker = await Tesseract.createWorker('vie');
  try {
    await worker.setParameters({ tessedit_pageseg_mode: '4' });
    const book = await pages(), texts = [];
    for (let i = 0; i < book.count; i++) {
      status(`Đang nhận dạng ${i + 1}/${book.count}. Giữ trang này mở.`, i / book.count);
      texts.push((await worker.recognize(await book.get(i))).data.text.normalize('NFC'));
    }
    const title = source.length === 1 ? source[0].name.replace(/\.[^.]+$/, '') : 'Sách từ ảnh';
    const list = chapters(texts), epub = new Epub(title);
    list.forEach((c, i) => epub.chapter(`ch${i}.xhtml`, c.title, `<h1>${esc(c.title)}</h1>` + c.blocks.map(p => `<p>${esc(p)}</p>`).join('')));
    return { title: title + ' - OCR', txt: toText(title, list), epub: await epub.blob() };
  } finally {
    await worker.terminate();
  }
}

// Trình duyệt tự dàn trang tiếng Việt; người dùng chọn "Lưu dưới dạng PDF" trong hộp thoại In
function offerPdf(title, text) {
  const button = Object.assign(document.createElement('button'), { type: 'button', textContent: 'Lưu PDF (chọn "Lưu dưới dạng PDF")' });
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
  const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(blob), download: name, textContent: 'Tải ' + name });
  $('results').append(a);
}

$('go').onclick = async () => {
  if (!$('txt').checked && !$('epub').checked && !$('pdf').checked) return status('Hãy chọn ít nhất một định dạng.');
  if (tab === 'scan' && !source.length) return status('Hãy chọn sách trước.');
  if (tab === 'merge' && queue.length < 2) return status('Cần ít nhất 2 file để ghép.');
  busy = true;
  $('go').disabled = true;
  $('results').replaceChildren();
  try {
    const result = tab === 'scan' ? await convert() : { title: joined(), ...await merge(queue, joined()) };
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
