"""Tự cập nhật cho app một file exe, lấy bản mới từ GitHub Releases. Chỉ tải về, không gửi dữ liệu nào đi."""
import hashlib
import json
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import urllib.request
import webbrowser
from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk

REPO = 'ronvotri/book-votrivalley'


def number(tag):
    return tuple(int(x) for x in re.findall(r'\d+', tag))


def fetch(url, timeout):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'VotriValleyApps'}),
                                  timeout=timeout)


def newer(prefix, asset, version):
    """Bản mới hơn của đúng app này, hoặc None. Lỗi mạng thì im lặng."""
    try:
        with fetch(f'https://api.github.com/repos/{REPO}/releases?per_page=100', 6) as r:
            mine = [d for d in json.load(r) if d['tag_name'].startswith(prefix) and not d.get('draft')]
        data = max(mine, key=lambda d: number(d['tag_name']), default=None)
        if not data or number(data['tag_name']) <= number(version):
            return None
        got = next(a for a in data['assets'] if a['name'] == asset)
        return dict(tag=data['tag_name'][len(prefix):], url=got['browser_download_url'], digest=got.get('digest'),
                    page=f'https://github.com/{REPO}/releases/tag/{data["tag_name"]}')
    except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration):
        return None


def download(info, progress):
    target = Path(tempfile.mkdtemp(prefix='votri-capnhat-')) / 'moi.exe'
    digest = hashlib.sha256()
    with fetch(info['url'], 60) as r, target.open('wb') as f:
        total, done = int(r.headers.get('Content-Length') or 0), 0
        while chunk := r.read(1 << 18):
            f.write(chunk)
            digest.update(chunk)
            done += len(chunk)
            progress(done / total if total else 0)
    if (total and done != total) or (info.get('digest') and info['digest'] != 'sha256:' + digest.hexdigest()):
        raise RuntimeError('File tải về bị lỗi. Hãy thử lại.')
    return target


SCRIPT = r'''@echo off
chcp 65001 >nul
set /a TRY=0
:wait
%SystemRoot%\System32\tasklist.exe /fi "PID eq %VOTRI_PID%" /nh | %SystemRoot%\System32\find.exe "%VOTRI_PID%" >nul && (%SystemRoot%\System32\ping.exe -n 2 127.0.0.1 >nul & goto wait)
:copy
copy /y "%VOTRI_NEW%" "%VOTRI_APP%" >nul 2>&1 && goto done
set /a TRY+=1
if %TRY% lss 30 (%SystemRoot%\System32\ping.exe -n 2 127.0.0.1 >nul & goto copy)
:done
start "" "%VOTRI_APP%"
'''


def apply(new, app, pid):
    """Tiến trình phụ: đợi app tắt, chép đè file exe rồi mở lại."""
    script = Path(tempfile.mkdtemp(prefix='votri-thay-')) / 'capnhat.bat'
    script.write_text(SCRIPT, encoding='utf-8')
    env = dict(os.environ, VOTRI_PID=str(pid), VOTRI_NEW=str(new), VOTRI_APP=str(app),
               PYINSTALLER_RESET_ENVIRONMENT='1')
    subprocess.Popen(['cmd', '/c', str(script)], env=env, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


def watch(window, name, prefix, asset, version, english, busy):
    """Kiểm tra ở luồng nền khi mở app; có bản mới thì hỏi rồi tải."""
    if not getattr(sys, 'frozen', False):
        return
    T = lambda vi, en: en if english else vi
    events = queue.Queue()
    threading.Thread(target=lambda: events.put(('found', newer(prefix, asset, version))), daemon=True).start()
    bar = []

    def poll():
        while not events.empty():
            kind, got = events.get()
            if kind == 'found':
                if not got or busy():
                    return
                if not messagebox.askyesno(name, T(f'Đã có bản mới {got["tag"]}. Cập nhật ngay? App sẽ tự mở lại.',
                                                   f'Version {got["tag"]} is out. Update now? The app restarts.')):
                    return
                if not os.access(Path(sys.executable).parent, os.W_OK):
                    return webbrowser.open(got['page'])
                box = ctk.CTkToplevel(window)
                box.title(T('Đang cập nhật', 'Updating'))
                box.geometry('420x100')
                box.transient(window)
                box.protocol('WM_DELETE_WINDOW', lambda: None)
                box.after(150, box.grab_set)
                bar.append(ctk.CTkProgressBar(box, progress_color='#2F7A45'))
                bar[0].set(0)
                bar[0].pack(fill='x', padx=24, pady=36)

                def work(info=got):
                    try:
                        events.put(('done', download(info, lambda v: events.put(('bar', v)))))
                    except Exception as ex:
                        events.put(('error', str(ex)))

                threading.Thread(target=work, daemon=True).start()
            elif kind == 'bar':
                bar[0].set(got)
            elif kind == 'error':
                bar[0].master.destroy()
                return messagebox.showerror(name, T(f'Không cập nhật được: {got}', f'Update failed: {got}'))
            else:
                apply(got, sys.executable, os.getpid())
                return window.destroy()
        window.after(200, poll)

    poll()


def news(window, app, version, lines, english):
    """Bảng Có gì mới, hiện một lần sau mỗi bản cập nhật."""
    if not lines:
        return
    seen = Path(os.environ.get('APPDATA', Path.home())) / 'VotriValley' / f'seen_{app}.txt'
    if seen.is_file() and seen.read_text(encoding='utf-8') == version:
        return
    d = ctk.CTkToplevel(window, fg_color='#FDF6EC')
    d.title("What's new" if english else 'Có gì mới')
    d.geometry('480x210')
    d.transient(window)
    ctk.CTkLabel(d, text="🆕 What's new" if english else '🆕 Có gì mới', text_color='#3B2A24',
                 font=('Segoe UI', 20, 'bold'), anchor='w').pack(fill='x', padx=26, pady=(18, 8))
    ctk.CTkLabel(d, text=lines, text_color='#3B2A24', font=('Segoe UI', 14), anchor='w',
                 justify='left').pack(fill='x', padx=26)

    def close():
        try:
            seen.parent.mkdir(parents=True, exist_ok=True)
            seen.write_text(version, encoding='utf-8')
        except OSError:
            pass
        d.destroy()

    d.protocol('WM_DELETE_WINDOW', close)
    ctk.CTkButton(d, text='Got it' if english else 'Đã hiểu', command=close, width=140, fg_color='#2F7A45',
                  hover_color='#256338').pack(pady=16)
    d.after(150, d.grab_set)
