"""Tự cập nhật từ GitHub Releases. Chỉ tải bản mới về, không gửi dữ liệu nào về truyện."""
import hashlib, json, os, re, subprocess, sys, tempfile, urllib.request, zipfile
from pathlib import Path

VERSION = '1.5'
REPO = 'ronvotri/book-votrivalley'  # chung repo với Books
PREFIX = 'comics-v'  # thẻ phát hành của riêng Comics
ASSET = 'VotriValleyComics-Windows.zip'
EXE = 'Votri Valley Comics.exe'


def number(tag):
    return tuple(int(x) for x in re.findall(r'\d+', tag))


def fetch(url, timeout):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'VotriValleyComics'}),
                                  timeout=timeout)


def newer():
    """Thông tin bản mới hơn, hoặc None. Lỗi mạng thì im lặng."""
    try:
        with fetch(f'https://api.github.com/repos/{REPO}/releases?per_page=50', 6) as r:
            mine = [d for d in json.load(r) if d['tag_name'].startswith(PREFIX) and not d.get('draft')]
        data = max(mine, key=lambda d: number(d['tag_name']), default=None)
        if not data or number(data['tag_name']) <= number(VERSION):
            return None
        asset = next((a for a in data.get('assets', []) if a['name'] == ASSET), {})
        return dict(tag=data['tag_name'][len('comics-'):], page=f'https://github.com/{REPO}/releases/tag/{data["tag_name"]}',
                    url=asset.get('browser_download_url'), digest=asset.get('digest'))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def download(info, progress):
    """Tải và giải nén bản mới, trả về thư mục chứa file exe."""
    tmp = Path(tempfile.mkdtemp(prefix='votri-capnhat-'))
    package, digest = tmp / ASSET, hashlib.sha256()
    with fetch(info['url'], 60) as r, package.open('wb') as f:
        total, done = int(r.headers.get('Content-Length') or 0), 0
        while chunk := r.read(1 << 18):
            f.write(chunk)
            digest.update(chunk)
            done += len(chunk)
            progress(done / total if total else 0)
    if info.get('digest') and info['digest'] != 'sha256:' + digest.hexdigest():
        raise RuntimeError('File tải về bị lỗi (sai mã kiểm tra). Hãy thử lại.')
    with zipfile.ZipFile(package) as z:
        z.extractall(tmp / 'new')
    found = next((tmp / 'new').rglob(EXE), None)
    if not found:
        raise RuntimeError('Bản tải về không có file chạy.')
    return found.parent


SCRIPT = r'''@echo off
chcp 65001 >nul
:wait
tasklist /fi "PID eq %VOTRI_PID%" /nh | find "%VOTRI_PID%" >nul && (ping -n 2 127.0.0.1 >nul & goto wait)
robocopy "%VOTRI_NEW%" "%VOTRI_APP%" /e /r:10 /w:1 >nul
if exist "%VOTRI_APP%\%VOTRI_EXE%" start "" "%VOTRI_APP%\%VOTRI_EXE%"
'''


def apply(new, app, pid):
    """Chạy tiến trình phụ: đợi app tắt, chép đè bản mới rồi mở lại. Không xóa file của người dùng."""
    script = Path(tempfile.mkdtemp(prefix='votri-thay-')) / 'capnhat.bat'
    script.write_text(SCRIPT, encoding='utf-8')
    env = dict(os.environ, VOTRI_PID=str(pid), VOTRI_NEW=str(new), VOTRI_APP=str(app), VOTRI_EXE=EXE)
    subprocess.Popen(['cmd', '/c', str(script)], env=env, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def can_self_update(app, info):
    """Chỉ tự thay file khi chạy bản exe và thư mục app ghi được."""
    if not (getattr(sys, 'frozen', False) and info.get('url')):
        return False
    try:
        with tempfile.TemporaryFile(dir=app):
            return True
    except OSError:
        return False
