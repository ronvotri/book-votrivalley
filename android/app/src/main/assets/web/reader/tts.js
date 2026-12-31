// Đọc to bằng giọng miễn phí có sẵn trên máy. Trình duyệt dùng speechSynthesis; app Android gọi giọng của hệ thống.
const speech = (() => {
  const android = !!window.Android?.speak;
  const marks = /[ăâđêôơưàảãáạằẳẵắặầẩẫấậèẻẽéẹềểễếệìỉĩíịòỏõóọồổỗốộờởỡớợùủũúụừửữứựỳỷỹýỵ]/i;
  // giọng nghe tự nhiên hơn thì đứng trước
  const better = name => (/thử nghiệm/.test(name) ? 4 : /natural|neural|online/i.test(name) ? 3 : /enhanced|premium|nâng cao|network/i.test(name) ? 2 : /google/i.test(name) ? 1 : 0);
  let queue = [], at = 0, on = false, paused = false, turn = 0;
  let timer = null, until = 0, mode = 0;  // hẹn giờ tắt: số phút hoặc 'chapter'

  const voices = () => {
    const list = android ? JSON.parse(window.Android.voices()) : (window.speechSynthesis?.getVoices() || []).map(v => ({ name: v.name, lang: v.lang, raw: v }));
    return list.sort((a, b) => better(b.name) - better(a.name));
  };

  // Tối đa 5 giọng một ngôn ngữ. Một giọng có bản tải sẵn và bản cần mạng thì chỉ giữ một: có mạng lấy bản hay hơn.
  const base = name => name.replace(' · network', '').replace(/-(local|network)$/, '').replace(/\s*\(.*\)$/, '');
  function best(lang) {
    const chosen = new Map();
    for (const voice of voices().filter(v => v.lang.toLowerCase().startsWith(lang))) {
      const key = base(voice.name), old = chosen.get(key);
      const online = /network|online/i.test(voice.name), usable = navigator.onLine || !online;
      if (usable && (!old || (!navigator.onLine && /network|online/i.test(old.name)))) chosen.set(key, voice);
    }
    return [...chosen.values()].slice(0, 5).map((v, i) => ({ ...v,
      label: /-x-|^[a-z]{2}[-_]/i.test(v.name) ? T(`Giọng ${i + 1}`, `Voice ${i + 1}`) : base(v.name).replace(/^Microsoft\s+|\s+Online$/g, '') }));
  }

  // Trình duyệt nạp danh sách giọng chậm: hỏi trước một lần, và khi cần thì đợi tối đa 2 giây
  if (!android) window.speechSynthesis?.getVoices();
  const ready = () => new Promise(resolve => {
    if (android || !window.speechSynthesis || window.speechSynthesis.getVoices().length) return resolve();
    let waited = 0;
    const check = setInterval(() => {
      waited += 100;
      if (window.speechSynthesis.getVoices().length || waited >= 2000) { clearInterval(check); resolve(); }
    }, 100);
  });

  function pick(lang) {
    const mine = best(lang);
    return mine.find(v => v.name === prefs.voice) || mine[0];
  }

  // Từng câu của chương. Câu quá ngắn gộp với câu sau, câu quá dài cắt ở dấu phẩy.
  function pieces() {
    const blocks = 'p,h1,h2,h3,h4,h5,h6,li,pre,blockquote,td,th,div,dt,dd,figcaption';
    let nodes = [...$('content').querySelectorAll(blocks)].filter(n => !n.querySelector(blocks) && n.textContent.trim());
    if (!nodes.length && $('content').textContent.trim()) nodes = [$('content')];
    const out = [];
    for (const node of nodes) {
      const all = node.textContent;
      let start = 0, end = 0;
      const push = () => {
        const text = all.slice(start, end).replace(/\s+/g, ' ').trim();
        if (text) out.push({ node, start, end, text });
        start = end;
      };
      for (const sentence of all.match(/[^.!?…;]+[.!?…;"”’)]*\s*|[.!?…;"”’)]+\s*/g) || []) {
        let rest = sentence.length;
        while (rest > 220) {
          push();
          const head = all.slice(end, end + 220);
          const cut = head.lastIndexOf(',') > 60 ? head.lastIndexOf(',') + 1 : head.lastIndexOf(' ') > 60 ? head.lastIndexOf(' ') + 1 : 220;
          end += cut; rest -= cut; push();
        }
        end += rest;
        if (all.slice(start, end).trim().length >= 25) push();
      }
      push();
    }
    return out;
  }

  // vùng chữ của một câu trong đoạn
  function rangeOf(piece) {
    const range = document.createRange(), walker = document.createTreeWalker(piece.node, NodeFilter.SHOW_TEXT);
    let from = 0, begun = false;
    for (let text = walker.nextNode(); text; text = walker.nextNode()) {
      const to = from + text.length;
      if (!begun && to > piece.start) { range.setStart(text, piece.start - from); begun = true; }
      if (begun && to >= piece.end) { range.setEnd(text, piece.end - from); return range; }
      from = to;
    }
    return null;
  }

  function highlight(piece) {
    // đang bôi đen để tô màu thì đừng đụng vào chữ
    if (!$('selbar').hidden) return;
    for (const old of $('content').querySelectorAll('.said')) {
      const parent = old.parentNode;
      while (old.firstChild) parent.insertBefore(old.firstChild, old);
      parent.removeChild(old);
      parent.normalize();
    }
    if (!piece || !piece.node.isConnected) return;
    const walker = document.createTreeWalker(piece.node, NodeFilter.SHOW_TEXT), parts = [];
    let from = 0;
    for (let text = walker.nextNode(); text && from < piece.end; text = walker.nextNode()) {
      const to = from + text.length;
      if (to > piece.start && text.textContent.trim()) parts.push([text, Math.max(0, piece.start - from), Math.min(text.length, piece.end - from)]);
      from = to;
    }
    for (const [text, start, end] of parts) {
      const inside = start ? text.splitText(start) : text;
      if (end - start < inside.length) inside.splitText(end - start);
      const span = document.createElement('span');
      span.className = 'said';
      inside.parentNode.insertBefore(span, inside);
      span.appendChild(inside);
    }
    // cuộn theo để câu đang đọc nằm giữa màn hình
    const said = $('content').querySelector('.said');
    if (said) said.scrollIntoView({ block: 'center' });
  }

  function say(text) {
    const mine = ++turn;
    const lang = marks.test($('content').textContent.slice(0, 3000)) ? 'vi' : 'en';
    const voice = pick(lang);
    if (!voice) {
      stop();
      alert(T('Máy chưa có giọng tiếng Việt. Windows: mở bằng Microsoft Edge, hoặc Cài đặt → Thời gian & Ngôn ngữ → Giọng nói → Thêm giọng → Tiếng Việt. Android: Cài đặt → Chuyển văn bản thành giọng nói. iPhone: Cài đặt → Trợ năng → Nội dung được đọc → Giọng nói → Tiếng Việt.',
        'No voice for this language. Add one in your device settings under text-to-speech / spoken content.'));
      return;
    }
    const done = () => { if (on && mine === turn) { at += 1; next(); } };
    window.ttsDone = id => { if (id === mine) done(); };
    if (android) {
      window.Android.speak(text, voice.name, prefs.rate || 1, mine);
      if (window.Android.prepare) window.Android.prepare(queue[at + 1]?.text || '', voice.name, prefs.rate || 1);
      return;
    }
    const u = new SpeechSynthesisUtterance(text);
    Object.assign(u, { voice: voice.raw, lang: voice.lang, rate: prefs.rate || 1, onend: done, onerror: e => { if (e.error !== 'interrupted' && e.error !== 'canceled') done(); } });
    window.current = u;  // giữ tham chiếu, không thì Chrome quên gọi onend
    window.speechSynthesis.speak(u);
  }

  async function next() {
    if (!on || paused || !now) return;
    if (until && Date.now() >= until) return ring();
    if (at >= queue.length) {
      if (mode === 'chapter') return ring();
      if (now.at + 1 >= now.data.count) return stop();
      await go(now.at + 1, 0);
      if (!on || !now) return;
      if (paused) { queue = pieces(); at = 0; return; }
      queue = pieces();
      at = 0;
      if (!queue.length) { at = 1; return next(); }
    }
    highlight(queue[at]);
    // nhớ chỗ đang nghe để lần sau nghe tiếp
    now.book.heard = { at: now.at, i: at, text: queue[at].text.slice(0, 60) };
    putBook(now.book);
    say(queue[at].text);
  }

  function silence() {
    turn += 1;
    if (android) window.Android.stopSpeaking();
    else window.speechSynthesis?.cancel();
  }

  function setSleep(value) {
    clearTimeout(timer);
    mode = value;
    until = typeof value === 'number' && value ? Date.now() + value * 60000 : 0;
    if (until) timer = setTimeout(ring, value * 60000);
  }

  // hết giờ thì tạm dừng, bấm phát là đọc tiếp
  function ring() {
    if (!on) return;
    setSleep(0);
    paused = true;
    silence();
    panel();
  }

  function sleep() {
    const choices = [0, 15, 30, 60, 'chapter'];
    setSleep(choices[(choices.indexOf(mode) + 1) % choices.length]);
    panel();
  }

  // Trên web, màn hình tự tắt thì giọng bị ngắt: đang đọc thì giữ màn hình sáng. App Android đã đọc được khi tắt màn hình.
  let lock = null;
  async function awake() {
    const want = !android && on && !paused;
    if (want && !lock && navigator.wakeLock && document.visibilityState === 'visible') {
      try {
        lock = 'asking';
        const got = await navigator.wakeLock.request('screen');
        lock = got;
        got.addEventListener('release', () => { if (lock === got) lock = null; });
        if (!on || paused) awake();
      } catch { lock = null; }
    } else if (!want && lock && lock !== 'asking') {
      const old = lock;
      lock = null;
      old.release();
    }
  }
  document.addEventListener('visibilitychange', awake);

  // thanh phát: nút phát/tạm dừng đổi hình theo trạng thái
  function panel() {
    awake();
    $('player').hidden = !on;
    $('p-play').textContent = paused ? '▶' : '⏸';
    $('p-rate').textContent = `${prefs.rate || 1}×`;
    $('p-sleep').textContent = mode === 'chapter' ? T('Hết chương', 'Chapter') : mode ? `${mode}′` : '⏲';
    $('p-sleep').classList.toggle('on', !!mode);
    $('listen').classList.toggle('on', on);
    // app Android: thông báo có nút phát, giữ đọc khi khóa màn hình
    if (window.Android?.player) {
      if (on) window.Android.player(now?.book.name || 'VotriValley Reader', !paused);
      else window.Android.playerStop();
    }
  }

  function stop() {
    $('readhere').hidden = true;
    if (!on) return;
    on = paused = false;
    setSleep(0);
    silence();
    highlight(null);
    panel();
  }

  const short = text => (text.length > 60 ? `${text.slice(0, 60)}…` : text);
  const onScreen = piece => {
    const range = piece && rangeOf(piece);
    if (!range) return false;
    const view = $('view').getBoundingClientRect(), box = range.getBoundingClientRect();
    return box.bottom > view.top + 10 && box.top < view.bottom - 10;
  };

  // bắt đầu đọc từ câu thứ index của chương đang mở
  function begin(index) {
    queue = pieces();
    at = Math.max(0, Math.min(index, queue.length - 1));
    on = true;
    paused = false;
    $('readhere').hidden = true;
    panel();
    silence();
    next();
  }

  const indexOfPiece = piece => pieces().findIndex(p => p.node === piece.node && p.start === piece.start);

  function ask(text, yes, yesDo, no, noDo) {
    $('rh-text').textContent = text;
    $('rh-yes').textContent = yes;
    $('rh-no').textContent = no;
    $('rh-yes').onclick = () => { $('readhere').hidden = true; yesDo(); };
    $('rh-no').onclick = () => { $('readhere').hidden = true; if (noDo) noDo(); };
    $('readhere').hidden = false;
  }

  async function start() {
    const book = now;
    await ready();
    if (now !== book || !now || on) return;
    queue = pieces();
    const top = $('view').getBoundingClientRect().top;
    const here = Math.max(0, queue.findIndex(p => { const r = rangeOf(p); return r && r.getBoundingClientRect().bottom > top + 10; }));
    const heard = now.book.heard;
    if (!heard) return begin(here);
    if (heard.at === now.at && onScreen(queue[heard.i])) return begin(heard.i);
    ask(T(`Lần trước bạn nghe tới: “${short(heard.text)}”`, `Last time you listened up to: “${short(heard.text)}”`),
      T('Nghe tiếp chỗ đó', 'Continue there'), async () => {
        if (now.at !== heard.at) await go(heard.at, 0);
        if (now === book) begin(heard.i);
      }, T('Nghe từ trang này', 'Start from this page'), () => begin(here));
  }

  // câu nằm dưới ngón tay
  function pieceAt(x, y) {
    return pieces().find(piece => {
      const box = piece.node.getBoundingClientRect();
      if (y < box.top - 4 || y > box.bottom + 4) return false;
      const range = rangeOf(piece);
      return !!range && [...range.getClientRects()].some(r => x >= r.left - 4 && x <= r.right + 4 && y >= r.top - 4 && y <= r.bottom + 4);
    });
  }

  // chạm vào một câu: hỏi có đọc từ đó không. Trả về true nếu cú chạm đã được dùng.
  function tap(x, y) {
    if (!now || now.data.kind !== 'text') return false;
    const open = !$('readhere').hidden;
    $('readhere').hidden = true;
    const piece = pieceAt(x, y);
    if (!piece) return open;
    const use = () => { const i = indexOfPiece(piece); if (i >= 0) begin(i); };
    if (on) {
      const current = queue[Math.min(at, queue.length - 1)];
      ask(T(`Đang đọc ở: “${short(current ? current.text : '')}”. Chuyển sang “${short(piece.text)}”?`, `Reading at: “${short(current ? current.text : '')}”. Jump to “${short(piece.text)}”?`),
        T('▶ Đọc chỗ mới', '▶ Read there'), use, T('Giữ chỗ cũ', 'Stay'));
    } else ask(`“${short(piece.text)}”`, T('▶ Đọc từ đây', '▶ Read from here'), use, T('Đóng', 'Close'));
    return true;
  }

  // đang bôi đen: nút ▶ đọc luôn từ câu đó
  $('sel-read').onpointerdown = e => e.preventDefault();
  $('sel-read').onclick = async () => {
    const selection = window.getSelection();
    if (!selection.rangeCount) return;
    const rect = selection.getRangeAt(0).getClientRects()[0];
    const piece = rect && pieceAt(rect.left + 2, rect.top + rect.height / 2);
    selection.removeAllRanges();
    $('selbar').hidden = true;
    await ready();
    const i = piece ? indexOfPiece(piece) : -1;
    if (i >= 0) begin(i);
  };

  // tạm dừng rồi phát lại thì đọc lại đúng đoạn đang dở
  function pause() {
    if (!on) return;
    paused = !paused;
    panel();
    if (paused) silence();
    else next();
  }

  function skip(step) {
    if (!on) return;
    silence();
    at = Math.max(0, Math.min(queue.length, at + step));
    if (paused) {
      at = Math.min(at, queue.length - 1);
      highlight(queue[at]);
    } else next();
  }

  // đổi giọng hoặc tốc độ khi đang đọc thì đọc lại đoạn đang đứng
  const restart = () => {
    panel();
    if (on && !paused) { silence(); next(); }
  };

  window.playerCommand = command => {
    if (command === 'stop') stop();
    else if (command === 'next') skip(1);
    else if (command === 'prev') skip(-1);
    else if ((command === 'pause') !== paused) pause();
  };

  return { tap, ready, best, start, stop, pause, skip, restart, sleep, get on() { return on; }, get paused() { return paused; } };
})();
