"""Nút "VotriValley Apps": mở app đã có trên máy, hoặc dẫn tới chỗ tải. Cùng một file cho mọi app."""
import json
import os
import subprocess
import sys
import webbrowser
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk
from PIL import Image

CARD, FIELD, LINE, SOFT = '#FDF6EC', '#E9EBD5', '#EADCCB', '#F9F0E3'
GREEN, GREEN_HOVER, INK = '#2F7A45', '#256338', '#3B2A24'
STORE = Path(os.environ.get('APPDATA', Path.home())) / 'VotriValley' / 'apps.json'
RELEASES = 'https://github.com/ronvotri/book-votrivalley/releases'
SITE = 'https://ronvotri.github.io/book-votrivalley/'
ASSETS = Path(getattr(sys, '_MEIPASS', Path(__file__).parent)) / 'assets'


def picture(name, size):
    return ctk.CTkImage(Image.open(ASSETS / f'{name}.png'), size=(size, size))


def button(master, command, size=40):
    """Nút tròn mở bảng VotriValley Apps."""
    return ctk.CTkButton(master, text='', image=picture('apps', size // 2 - 2), command=command, width=size,
                         height=size, corner_radius=size // 2, border_spacing=0, fg_color=GREEN,
                         hover_color=GREEN_HOVER)

# id, tên, mô tả (Việt, Anh), file chạy, tên thư mục thường gặp, trang tải (None = chưa phát hành), bản web
APPS = [
    ('books', 'VotriValley Books', 'Sách scan → ebook chữ, ghép sách', 'Scanned books → text ebooks, merge',
     'Votri Valley Books.exe', ['Votri Valley Books'], RELEASES + '/latest', SITE),
    ('comics', 'VotriValley Comics', 'Ảnh, PDF → ebook truyện tranh', 'Images, PDF → comic ebooks',
     'Votri Valley Comics.exe', ['Votri Valley Comics'], RELEASES + '?q=comics&expanded=true', SITE + 'comics/'),
    ('cleaner', 'VotriValley RemoveAD', 'Lọc ảnh quảng cáo trong truyện', 'Remove ad images from comics',
     'VotriValley RemoveAD.exe', ['comic-ad-cleaner', 'VotriValley RemoveAD'],
     RELEASES + '?q=removead&expanded=true', None),
    ('downloader', 'VotriValley DownPic', 'Tải ảnh và PDF từ trang web', 'Download images and PDFs from web pages',
     'VotriValley DownPic.exe', ['tai-anh-web', 'VotriValley DownPic'],
     RELEASES + '?q=downpic&expanded=true', None),
]


def saved():
    try:
        return json.loads(STORE.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def remember(app_id, path):
    data = saved()
    if data.get(app_id) == str(path):
        return
    data[app_id] = str(path)
    try:
        STORE.parent.mkdir(parents=True, exist_ok=True)
        STORE.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    except OSError:
        pass


def register(app_id):
    """App đã đóng gói tự ghi chỗ của mình, để các app khác mở được."""
    if getattr(sys, 'frozen', False):
        remember(app_id, sys.executable)


def find(app_id, exe, folders):
    path = saved().get(app_id)
    if path and Path(path).is_file():
        return Path(path)
    # các app để cạnh nhau trong cùng một thư mục
    here = Path(sys.executable if getattr(sys, 'frozen', False) else __file__).resolve().parent
    for base in (here.parent, here.parent.parent):
        for folder in folders:
            if (base / folder / exe).is_file():
                return base / folder / exe
    return None


def launch(path):
    env = dict(os.environ)
    env['PYINSTALLER_RESET_ENVIRONMENT'] = '1'  # app con không dùng lại thư mục tạm của app này
    subprocess.Popen([str(path)], cwd=str(path.parent), env=env)


def show(parent, english, current):
    T = lambda vi, en: en if english else vi
    font = lambda size=14, weight='normal': ctk.CTkFont('Segoe UI', size, weight)
    d = ctk.CTkToplevel(parent, fg_color=CARD)
    d.title('VotriValley Apps')
    d.geometry('680x500')
    d.transient(parent)
    d.after(150, d.grab_set)
    ctk.CTkLabel(d, text='VotriValley Apps', font=font(22, 'bold'), text_color=INK).pack(anchor='w', padx=22, pady=(16, 6))
    body = ctk.CTkFrame(d, fg_color='transparent')
    body.pack(fill='both', expand=True, padx=14)

    def action(master, text, command, primary=False):
        return ctk.CTkButton(master, text=text, command=command, width=92, height=34, font=font(), corner_radius=12,
                             fg_color=GREEN if primary else SOFT, hover_color=GREEN_HOVER if primary else FIELD,
                             text_color='white' if primary else INK, border_width=0 if primary else 1, border_color=LINE)

    def draw():
        for child in body.winfo_children():
            child.destroy()
        for app_id, name, vi, en, exe, folders, page, web in APPS:
            row = ctk.CTkFrame(body, fg_color=SOFT, corner_radius=14, border_width=1, border_color=LINE)
            row.pack(fill='x', pady=5)
            ctk.CTkLabel(row, text='', image=picture(f'hub_{app_id}', 56)).pack(side='left', padx=(12, 0), pady=8)
            text = ctk.CTkFrame(row, fg_color='transparent')
            text.pack(side='left', padx=12, pady=8)
            ctk.CTkLabel(text, text=name, font=font(16, 'bold'), text_color=INK).pack(anchor='w')
            ctk.CTkLabel(text, text=T(vi, en), font=font(12), text_color=INK).pack(anchor='w')
            path = find(app_id, exe, folders)
            if app_id == current:
                ctk.CTkLabel(row, text=T('Đang dùng', 'This app'), font=font(), text_color=GREEN, width=92).pack(side='right', padx=12)
                continue
            if path:
                action(row, T('Mở', 'Open'), lambda p=path: (d.destroy(), launch(p)), True).pack(side='right', padx=12)
            else:
                if page:
                    action(row, T('Tải về', 'Download'), lambda u=page: webbrowser.open(u), True).pack(side='right', padx=12)
                else:
                    ctk.CTkLabel(row, text=T('Sắp phát hành', 'Coming soon'), font=font(12), text_color=INK,
                                 width=92).pack(side='right', padx=12)
                action(row, T('Tìm file...', 'Locate...'), lambda i=app_id, e=exe: locate(i, e)).pack(side='right')
            if web:
                action(row, 'Web', lambda u=web: webbrowser.open(u)).pack(side='right', padx=4)

    def locate(app_id, exe):
        got = filedialog.askopenfilename(parent=d, title=exe, filetypes=[(exe, '*.exe')])
        if got:
            remember(app_id, Path(got))
            draw()

    draw()
