// Bảng VotriValley Apps của bản web: chỉ liệt kê bản web.
(() => {
  const en = localStorage.getItem('ui') === 'en', T = (vi, e) => (en ? e : vi);
  const SITE = 'https://ronvotri.github.io/book-votrivalley/';
  const PC = 'https://github.com/ronvotri/book-votrivalley/releases?expanded=true&q=';
  const current = 'comics';
  const apps = [
    ['books', 'VotriValley Books', T('Sách scan → ebook chữ, ghép sách', 'Scanned books → text ebooks, merge'), SITE],
    ['comics', 'VotriValley Comics', T('Ảnh, PDF → ebook truyện tranh', 'Images, PDF → comic ebooks'), SITE + 'comics/'],
    ['removead', 'VotriValley RemoveAD', T('Lọc ảnh quảng cáo trong truyện', 'Remove ad images from comics'), null],
    ['downpic', 'VotriValley DownPic', T('Tải ảnh và PDF từ trang web', 'Download images and PDFs from web pages'), null],
  ];
  const el = (tag, props = {}, ...kids) => {
    const node = Object.assign(document.createElement(tag), props);
    node.append(...kids);
    return node;
  };
  const dialog = el('dialog', { id: 'hub' }, el('h2', { textContent: 'VotriValley Apps' }));
  for (const [id, name, about, url] of apps) {
    let side;
    if (id === current) {
      side = el('button', { type: 'button', className: 'open', textContent: T('Mở', 'Open') });
      side.onclick = () => dialog.close();
    } else if (url) side = el('a', { className: 'open', href: url, textContent: T('Mở', 'Open') });
    else side = el('a', { className: 'open', href: PC + id, target: '_blank', rel: 'noopener', textContent: T('Tải về', 'Download') });
    dialog.append(el('div', { className: 'app' }, el('img', { src: `hub_${({ removead: 'cleaner', downpic: 'downloader' })[id] || id}.png`, alt: '' }),
      el('div', {}, el('b', { textContent: name }), el('small', { textContent: about })), side));
  }
  const close = el('button', { type: 'button', className: 'soft', textContent: T('Đóng', 'Close') });
  close.onclick = () => dialog.close();
  dialog.append(close);
  const open = el('button', { type: 'button', id: 'apps', title: 'VotriValley Apps' }, el('img', { src: 'apps.png', alt: 'VotriValley Apps' }));
  open.onclick = () => dialog.showModal();
  document.querySelector('header .links').append(open);
  document.body.append(dialog);

  // Đổi link "Tải về" thành file tải thẳng của bản mới nhất; không hỏi được GitHub thì giữ trang phát hành
  const files = { removead: 'VotriValley-RemoveAD.exe', downpic: 'VotriValley-DownPic.exe' };
  fetch('https://api.github.com/repos/ronvotri/book-votrivalley/releases?per_page=100')
    .then(r => (r.ok ? r.json() : []))
    .then(releases => {
      for (const [id, file] of Object.entries(files)) {
        const newest = releases.filter(d => d.tag_name.startsWith(`${id}-v`) && !d.draft)
          .sort((a, b) => b.tag_name.localeCompare(a.tag_name, 'en', { numeric: true }))[0];
        const asset = newest && newest.assets.find(a => a.name === file);
        const link = dialog.querySelector(`a.open[href="${PC + id}"]`);
        if (asset && link) {
          link.href = asset.browser_download_url;
          link.removeAttribute('target');
        }
      }
    })
    .catch(() => {});
})();
