// Bảng VotriValley Apps của bản web: chỉ liệt kê bản web.
(() => {
  const en = localStorage.getItem('ui') === 'en', T = (vi, e) => (en ? e : vi);
  const SITE = 'https://ronvotri.github.io/book-votrivalley/';
  // trang nhỏ (RemoveAD, DownPic) khai báo data-app và data-base trên thẻ script
  const current = document.currentScript.dataset.app || 'books';
  const base = document.currentScript.dataset.base || '';
  const apps = [
    ['books', 'VotriValley Books', T('Sách scan → ebook chữ, ghép sách', 'Scanned books → text ebooks, merge'), SITE],
    ['comics', 'VotriValley Comics', T('Ảnh, PDF → ebook truyện tranh', 'Images, PDF → comic ebooks'), SITE + 'comics/'],
    ['reader', 'VotriValley Reader', T('Đọc sách, truyện và nhớ chỗ đang đọc', 'Read books and comics, keeps your place'), SITE + 'reader/'],
    ['removead', 'VotriValley RemoveAD', T('Lọc ảnh quảng cáo trong truyện', 'Remove ad images from comics'), SITE + 'removead/'],
    ['downpic', 'VotriValley DownPic', T('Tải ảnh và PDF từ trang web', 'Download images and PDFs from web pages'), SITE + 'downpic/'],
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
    } else side = el('a', { className: 'open', href: url, textContent: T('Mở', 'Open') });
    dialog.append(el('div', { className: 'app' }, el('img', { src: `${base}hub_${({ removead: 'cleaner', downpic: 'downloader' })[id] || id}.png`, alt: '' }),
      el('div', {}, el('b', { textContent: name }), el('small', { textContent: about })), side));
  }
  const close = el('button', { type: 'button', className: 'soft', textContent: T('Đóng', 'Close') });
  close.onclick = () => dialog.close();
  dialog.append(close);
  const open = el('button', { type: 'button', id: 'apps', title: 'VotriValley Apps' }, el('img', { src: `${base}apps.png`, alt: 'VotriValley Apps' }));
  open.onclick = () => (window.Android?.apps ? window.Android.apps(en) : dialog.showModal());
  document.querySelector('header .links').append(open);
  document.body.append(dialog);

})();
