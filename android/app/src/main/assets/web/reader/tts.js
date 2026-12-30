// Đọc to bằng giọng miễn phí có sẵn trên máy. Trình duyệt dùng speechSynthesis; app Android gọi giọng của hệ thống.
const speech = (() => {
  const android = !!window.Android?.speak;
  const marks = /[ăâđêôơưàảãáạằẳẵắặầẩẫấậèẻẽéẹềểễếệìỉĩíịòỏõóọồổỗốộờởỡớợùủũúụừửữứựỳỷỹýỵ]/i;
  // giọng nghe tự nhiên hơn thì đứng trước
  const better = name => (/natural|neural|online/i.test(name) ? 3 : /enhanced|premium|nâng cao|network/i.test(name) ? 2 : /google/i.test(name) ? 1 : 0);
  let queue = [], at = 0, on = false, turn = 0;

  const voices = () => {
    const list = android ? JSON.parse(window.Android.voices()) : (window.speechSynthesis?.getVoices() || []).map(v => ({ name: v.name, lang: v.lang, raw: v }));
    return list.sort((a, b) => better(b.name) - better(a.name));
  };

  function pick(lang) {
    const mine = voices().filter(v => v.lang.toLowerCase().startsWith(lang));
    return mine.find(v => v.name === prefs.voice) || mine[0];
  }

  // Các đoạn chữ của chương, đoạn dài cắt theo câu để máy không bỏ dở
  function pieces() {
    const blocks = 'p,h1,h2,h3,h4,h5,h6,li,pre,blockquote,td,th,div,dt,dd,figcaption';
    let nodes = [...$('content').querySelectorAll(blocks)].filter(n => !n.querySelector(blocks) && n.textContent.trim());
    if (!nodes.length && $('content').textContent.trim()) nodes = [$('content')];
    const out = [];
    for (const node of nodes) {
      let part = '';
      for (const sentence of node.textContent.replace(/\s+/g, ' ').trim().match(/[^.!?…;]+[.!?…;"”’)]*\s*|[.!?…;"”’)]+\s*/g) || []) {
        if (part && part.length + sentence.length > 220) { out.push({ node, text: part }); part = ''; }
        part += sentence;
      }
      if (part.trim()) out.push({ node, text: part });
    }
    return out;
  }

  const highlight = node => {
    for (const old of $('content').querySelectorAll('.speaking')) old.classList.remove('speaking');
    node?.classList.add('speaking');
  };

  function say(text) {
    const mine = ++turn;
    const lang = marks.test($('content').textContent.slice(0, 3000)) ? 'vi' : 'en';
    const voice = pick(lang);
    if (!voice) {
      stop();
      alert(T('Máy chưa có giọng tiếng Việt. Android: Cài đặt → Chuyển văn bản thành giọng nói. iPhone: Cài đặt → Trợ năng → Nội dung được đọc → Giọng nói → Tiếng Việt.',
        'No voice for this language. Add one in your device settings under text-to-speech / spoken content.'));
      return;
    }
    const done = () => { if (on && mine === turn) { at += 1; next(); } };
    window.ttsDone = id => { if (id === mine) done(); };
    if (android) return window.Android.speak(text, voice.name, prefs.rate || 1, mine);
    const u = new SpeechSynthesisUtterance(text);
    Object.assign(u, { voice: voice.raw, lang: voice.lang, rate: prefs.rate || 1, onend: done, onerror: e => { if (e.error !== 'interrupted' && e.error !== 'canceled') done(); } });
    window.current = u;  // giữ tham chiếu, không thì Chrome quên gọi onend
    window.speechSynthesis.speak(u);
  }

  async function next() {
    if (!on || !now) return;
    if (at >= queue.length) {
      if (now.at + 1 >= now.data.count) return stop();
      await go(now.at + 1, 0);
      if (!on || !now) return;
      queue = pieces();
      at = 0;
      if (!queue.length) { at = 1; return next(); }
    }
    const { node, text } = queue[at];
    highlight(node);
    node.scrollIntoView({ block: 'center' });
    say(text);
  }

  function silence() {
    turn += 1;
    if (android) window.Android.stopSpeaking();
    else window.speechSynthesis?.cancel();
  }

  function stop() {
    if (!on) return;
    on = false;
    silence();
    highlight(null);
    $('listen').classList.remove('on');
    $('listen').textContent = '🔊';
  }

  function start() {
    queue = pieces();
    const top = $('view').getBoundingClientRect().top;
    at = Math.max(0, queue.findIndex(p => p.node.getBoundingClientRect().bottom > top + 10));
    on = true;
    $('listen').classList.add('on');
    $('listen').textContent = '⏸';
    silence();
    next();
  }

  // đổi giọng, tốc độ hoặc nhảy trang khi đang đọc thì đọc lại từ chỗ đang đứng
  const restart = () => { if (on) { stop(); start(); } };

  return { voices, start, stop, restart, toggle: () => (on ? stop() : start()), get on() { return on; } };
})();
