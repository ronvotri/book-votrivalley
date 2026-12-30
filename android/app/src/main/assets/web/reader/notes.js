// Tô màu và ghi chú. Mỗi mục nhớ chương và vị trí chữ trong chương, nên đổi cỡ chữ vẫn đúng chỗ.
const notes = (() => {
  const COLORS = ['yellow', 'green', 'pink'];
  let picked = null;   // đoạn đang bôi đen
  let editing = null;  // mục đang sửa

  const list = () => now.book.notes || (now.book.notes = []);

  // vị trí của một điểm trong chữ của cả chương
  function offset(node, at) {
    const range = document.createRange();
    range.selectNodeContents($('content'));
    range.setEnd(node, at);
    return range.toString().length;
  }

  function wrap(note) {
    const walker = document.createTreeWalker($('content'), NodeFilter.SHOW_TEXT);
    const parts = [];
    let from = 0;
    for (let node = walker.nextNode(); node && from < note.end; node = walker.nextNode()) {
      const to = from + node.length;
      if (to > note.start && node.textContent.trim()) parts.push([node, Math.max(0, note.start - from), Math.min(node.length, note.end - from)]);
      from = to;
    }
    for (const [node, start, end] of parts) {
      const inside = start ? node.splitText(start) : node;
      if (end - start < inside.length) inside.splitText(end - start);
      const mark = document.createElement('mark');
      mark.className = `${note.color}${note.note ? ' noted' : ''}`;
      mark.dataset.id = note.id;
      inside.replaceWith(mark);
      mark.append(inside);
    }
  }

  function clear() {
    for (const mark of $('content').querySelectorAll('mark')) mark.replaceWith(...mark.childNodes);
    $('content').normalize();
  }

  function paint() {
    if (!now || now.data.kind !== 'text') return;
    clear();
    for (const note of list().filter(n => n.at === now.at)) wrap(note);
  }

  function watch() {
    const selection = window.getSelection();
    picked = null;
    if (now?.data.kind === 'text' && selection.rangeCount && !selection.isCollapsed) {
      const range = selection.getRangeAt(0);
      if ($('content').contains(range.commonAncestorContainer)) {
        const start = offset(range.startContainer, range.startOffset), end = offset(range.endContainer, range.endOffset);
        const text = range.toString().replace(/\s+/g, ' ').trim();
        if (text && end > start) picked = { at: now.at, start, end, text };
      }
    }
    $('selbar').hidden = !picked;
  }

  function add(color) {
    if (!picked) return;
    // chồng lên mục cũ thì gộp làm một
    const hit = list().filter(n => n.at === picked.at && n.start < picked.end && n.end > picked.start);
    const note = { id: `${Date.now()}`, at: picked.at, start: picked.start, end: picked.end, color, text: picked.text,
      note: hit.map(n => n.note).filter(Boolean).join('\n') };
    for (const old of hit) {
      note.start = Math.min(note.start, old.start);
      note.end = Math.max(note.end, old.end);
      list().splice(list().indexOf(old), 1);
    }
    if (hit.length) {
      clear();
      const all = $('content').textContent;
      note.text = all.slice(note.start, note.end).replace(/\s+/g, ' ').trim();
    }
    note.text = note.text.slice(0, 200);
    list().push(note);
    list().sort((a, b) => a.at - b.at || a.start - b.start);
    window.getSelection().removeAllRanges();
    $('selbar').hidden = true;
    paint();
    putBook(now.book);
    return note;
  }

  function edit(id) {
    editing = list().find(n => n.id === id);
    if (!editing) return;
    $('quote').textContent = editing.text;
    $('notetext').value = editing.note;
    $('notedlg').showModal();
  }

  function finish(update) {
    if (now && editing) {
      update(editing);
      paint();
      putBook(now.book);
    }
    editing = null;
    $('notedlg').close();
  }

  async function show(note) {
    if (note.at !== now.at) await go(note.at, 0);
    $('content').querySelector(`mark[data-id="${CSS.escape(note.id)}"]`)?.scrollIntoView({ block: 'center' });
    remember();
  }

  // dữ liệu từ file sao lưu là dữ liệu lạ: chỉ nhận đúng kiểu
  const clean = items => (Array.isArray(items) ? items : []).map(n => ({ id: String(Number(n.id) || Date.now()), at: Number(n.at) || 0,
    start: Number(n.start) || 0, end: Number(n.end) || 0, color: COLORS.includes(n.color) ? n.color : 'yellow',
    text: String(n.text || '').slice(0, 200), note: String(n.note || '').slice(0, 2000) }));

  document.addEventListener('selectionchange', watch);
  for (const button of document.querySelectorAll('#selbar button:not(#sel-read)')) {
    button.onpointerdown = e => e.preventDefault();  // giữ nguyên chỗ đang bôi đen
    button.onclick = () => {
      const color = button.dataset.color;
      const note = add(color || 'yellow');
      if (!color && note) edit(note.id);
    };
  }
  $('notesave').onclick = () => finish(n => { n.note = $('notetext').value.trim().slice(0, 2000); });
  $('notedelete').onclick = () => finish(n => list().splice(list().indexOf(n), 1));
  $('noteclose').onclick = () => finish(() => {});

  return { paint, edit, show, clean };
})();
