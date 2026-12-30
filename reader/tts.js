// Đọc to bằng giọng miễn phí có sẵn trên máy. Trình duyệt dùng speechSynthesis; app Android gọi giọng của hệ thống.
const speech = (() => {
  const android = !!window.Android?.speak;
  const marks = /[ăâđêôơưàảãáạằẳẵắặầẩẫấậèẻẽéẹềểễếệìỉĩíịòỏõóọồổỗốộờởỡớợùủũúụừửữứựỳỷỹýỵ]/i;
  // giọng nghe tự nhiên hơn thì đứng trước
  const better = name => (/natural|neural|online/i.test(name) ? 3 : /enhanced|premium|nâng cao|network/i.test(name) ? 2 : /google/i.test(name) ? 1 : 0);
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

  function pick(lang) {
    const mine = best(lang);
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

  // thanh phát: nút phát/tạm dừng đổi hình theo trạng thái
  function panel() {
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
    if (!on) return;
    on = paused = false;
    setSleep(0);
    silence();
    highlight(null);
    panel();
  }

  function start() {
    queue = pieces();
    const top = $('view').getBoundingClientRect().top;
    at = Math.max(0, queue.findIndex(p => p.node.getBoundingClientRect().bottom > top + 10));
    on = true;
    paused = false;
    panel();
    silence();
    next();
  }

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
      highlight(queue[at]?.node);
      queue[at]?.node.scrollIntoView({ block: 'center' });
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

  return { best, start, stop, pause, skip, restart, sleep, get on() { return on; }, get paused() { return paused; } };
})();
