// Phần chung của các trang web nhỏ (RemoveAD, DownPic): ngôn ngữ, Discord, Donate, bảng "Có gì mới".
const UI = localStorage.getItem('ui') === 'en' ? 'en' : 'vi';
const T = (vi, en) => (UI === 'en' ? en : vi);
const $ = id => document.getElementById(id);
const sizeOf = bytes => (bytes < 1048576 ? `${Math.round(bytes / 1024)} KB` : `${(bytes / 1048576).toFixed(1)} MB`);

function saveLink(box, blob, name) {
  const link = Object.assign(document.createElement('a'), { href: URL.createObjectURL(blob), download: name });
  link.textContent = `${T('Tải', 'Download')} ${name} (${sizeOf(blob.size)})`;
  box.append(link);
}

document.documentElement.lang = UI;
if (UI === 'en') {
  for (const el of document.querySelectorAll('[data-en]')) el.textContent = el.dataset.en;
}
$('ui').textContent = UI === 'en' ? '🌐 VI' : '🌐 EN';
$('ui').onclick = () => { localStorage.setItem('ui', UI === 'en' ? 'vi' : 'en'); location.reload(); };
$('discord').onclick = () => window.open('https://discord.gg/z36Hb9775K', '_blank', 'noopener');
$('donate').onclick = () => $('support').showModal();
$('close').onclick = () => $('support').close();
$('copy').onclick = async () => {
  await navigator.clipboard.writeText('0161000887445');
  $('copy').textContent = T('Đã chép', 'Copied');
};
const seenKey = `${document.body.dataset.app}.seen`;
if (localStorage.getItem(seenKey) !== '1.0') $('news').showModal?.();
$('gotit').onclick = () => $('news').close();
$('news').onclose = () => localStorage.setItem(seenKey, '1.0');
