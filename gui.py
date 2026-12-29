"""Tải Ảnh Web: giao diện cùng phong cách các app VotriValley. Phần tải dùng lại tai_anh_web.py."""
import ctypes
import json
import os
import queue
import re
import sys
import threading
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image

import hub
import lienket
import tai_anh_web as core
import update

BG, CARD, FIELD, LINE = '#F5E8DA', '#FDF6EC', '#E9EBD5', '#EADCCB'
GREEN, GREEN_HOVER, INK, SOFT = '#2F7A45', '#256338', '#3B2A24', '#F9F0E3'
NAME = 'VotriValley DownPic'
VERSION = '1.1'
ASSETS = Path(getattr(sys, '_MEIPASS', Path(__file__).parent)) / 'assets'
DATA = Path(os.environ.get('APPDATA', Path.home())) / 'VotriDownloader' / 'data.json'
LANG = ['vi']


# Nhật ký và lỗi của phần tải viết bằng tiếng Việt, đổi sang tiếng Anh khi giao diện là English
ENGLISH = [
    ('Đang mở trình duyệt chạy ngầm…', 'Starting a background browser…'),
    (r'Tìm thấy (\d+) ảnh, (\d+) file PDF nhúng\.', r'Found \1 images, \2 embedded PDFs.'),
    (r'Ảnh: lưu (\d+), bỏ qua (\d+) ảnh nhỏ, lỗi (\d+)\.', r'Images: saved \1, skipped \2 small ones, \3 errors.'),
    ('Đã lưu vào ', 'Saved to '),
    ('Không tải được ', 'Could not download '),
    (r'Đang tải PDF “(.*)” \((\d+) MB\)…', r'Downloading PDF “\1” (\2 MB)…'),
    ('Đang tách PDF thành ảnh…', 'Splitting the PDF into images…'),
    (r'PDF: lưu (\d+) trang ảnh\.', r'PDF: saved \1 pages.'),
    ('LỖI PDF:', 'PDF ERROR:'),
    ('LỖI:', 'ERROR:'),
    ('Không tìm thấy Chrome, Edge hoặc Brave trên máy.', 'Chrome, Edge or Brave was not found.'),
    ('Không khởi động được trình duyệt chạy ngầm.', 'The background browser did not start.'),
    (r'Trình duyệt không phản hồi \((.*)\)\.', r'The browser stopped responding (\1).'),
    ('Lỗi JavaScript khi đọc trang.', 'Script error while reading the page.'),
    ('Không mở được trang: ', 'Could not open the page: '),
    (r'Google Drive không cho tải file này \(chủ file chặn tải, hoặc đã quá lượt tải trong ngày\)\.',
     'Google Drive blocks this download (owner setting or daily limit).'),
    ('Kết nối đứt giữa chừng, file PDF chưa đủ.', 'Connection lost, the PDF is incomplete.'),
    ('File nhúng không phải PDF.', 'The embedded file is not a PDF.'),
]


def english(text):
    for vi, en in ENGLISH:
        text = re.sub(vi if '(\\' in vi or '\\.' in vi else re.escape(vi), en, text)
    return text


def T(vi, en):
    return en if LANG[0] == 'en' else vi


def picture(name, height):
    im = Image.open(ASSETS / f'{name}.png')
    return ctk.CTkImage(im, size=(round(im.width * height / im.height), height))


class App(ctk.CTk):
    def __init__(self):
        super().__init__(fg_color=BG)
        try:
            self.data = json.loads(DATA.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            self.data = {}
        LANG[0] = self.data.get('ui', 'vi')
        self.again = self.closing = False
        self.job, self.events = None, queue.Queue()
        self.title(NAME)
        scale = ctk.ScalingTracker.get_window_scaling(self)
        self.geometry(f'900x{min(840, round((self.winfo_screenheight() - 90) / scale))}')
        self.minsize(760, 600)
        self.iconbitmap(str(ASSETS / 'icon.ico'))
        self.protocol('WM_DELETE_WINDOW', self.close)
        self.build()
        self.after(100, self.pump)
        update.watch(self, NAME, 'downpic-v', 'VotriValley-DownPic.exe', VERSION, LANG[0] == 'en', lambda: bool(self.job))
        self.after(600, lambda: update.news(self, 'downpic', VERSION, T('• Nút VotriValley Apps ở góc phải trên\n• Mèo mới cho DownPic và RemoveAD\n• Thêm tiếng Anh cho nhật ký và thông báo lỗi', '• VotriValley Apps button in the top right corner\n• New cats for DownPic and RemoveAD\n• English log and error messages'), LANG[0] == 'en'))

    def font(self, size=14, weight='normal'):
        return ctk.CTkFont('Segoe UI', size, weight)

    def soft(self, master, text, command, width=0, image=None):
        return ctk.CTkButton(master, text=text, command=command, image=image, width=width, height=34,
                             font=self.font(), corner_radius=12, fg_color=SOFT, hover_color=FIELD,
                             border_width=1, border_color=LINE, text_color=INK)

    def label(self, master, text, size=14, weight='normal', color=INK, **kw):
        return ctk.CTkLabel(master, text=text, font=self.font(size, weight), text_color=color, **kw)

    def textbox(self, master, height):
        return ctk.CTkTextbox(master, height=height, font=self.font(13), fg_color=FIELD, text_color=INK,
                              corner_radius=12, border_width=0)

    def build(self):
        card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=28)
        card.pack(fill='both', expand=True, padx=24, pady=18)
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(8, weight=1)
        pad = dict(column=0, sticky='ew', padx=26)

        head = ctk.CTkFrame(card, fg_color='transparent')
        head.grid(row=0, pady=(12, 0), **pad)
        self.label(head, '', image=picture('logo', 50)).pack(side='left')
        hub.button(head, lambda: hub.show(self, LANG[0] == 'en', 'downloader'), 36).pack(side='right', padx=(8, 0), anchor='n')
        self.soft(head, '💜 Donate', self.donate, 100).pack(side='right', padx=4, anchor='n')
        self.soft(head, 'Discord', lambda: webbrowser.open(lienket.DISCORD), 90).pack(side='right', padx=4, anchor='n')
        self.soft(head, '🌐 VI' if LANG[0] == 'en' else '🌐 EN', self.switch, 70).pack(side='right', padx=4, anchor='n')
        title = ctk.CTkFrame(card, fg_color='transparent')
        title.grid(row=1, **pad)
        self.label(title, NAME, 30, 'bold').pack(side='left')
        self.label(title, '', image=picture('cat', 76)).pack(side='left', padx=12)

        self.label(card, T('Địa chỉ trang web (mỗi dòng một địa chỉ)', 'Web page addresses (one per line)'), 16,
                   'bold', anchor='w').grid(row=2, pady=(8, 4), **pad)
        self.urls = self.textbox(card, 96)
        self.urls.grid(row=3, **pad)

        row = ctk.CTkFrame(card, fg_color='transparent')
        row.grid(row=4, pady=10, **pad)
        self.label(row, T('Lưu vào', 'Save to'), 16, 'bold').pack(side='left', padx=(0, 12))
        self.out = ctk.StringVar(value=self.data.get('out') or str(Path.home() / 'Pictures' / 'TaiAnhWeb'))
        ctk.CTkEntry(row, textvariable=self.out, height=36, font=self.font(), fg_color=FIELD, border_width=0,
                     corner_radius=12, text_color=INK).pack(side='left', fill='x', expand=True)
        self.soft(row, T(' Chọn', ' Choose'), self.choose, 90, picture('folder', 18)).pack(side='left', padx=8)
        self.soft(row, T('Mở thư mục', 'Open folder'), self.open_folder, 110).pack(side='left')

        row = ctk.CTkFrame(card, fg_color='transparent')
        row.grid(row=5, **pad)
        self.minimum = ctk.StringVar(value=str(self.data.get('min', 200)))
        self.keep = ctk.BooleanVar(value=self.data.get('keep', False))
        self.label(row, T('Bỏ qua ảnh nhỏ hơn', 'Skip images smaller than')).pack(side='left')
        ctk.CTkEntry(row, textvariable=self.minimum, width=64, height=34, font=self.font(), fg_color=FIELD,
                     border_width=0, corner_radius=10, text_color=INK).pack(side='left', padx=6)
        self.label(row, 'px').pack(side='left')
        ctk.CTkCheckBox(row, text=T('Giữ lại file PDF gốc', 'Keep the original PDF'), variable=self.keep,
                        font=self.font(), text_color=INK, fg_color=GREEN, hover_color=GREEN_HOVER,
                        border_color=GREEN, checkmark_color='white', corner_radius=6).pack(side='left', padx=24)

        row = ctk.CTkFrame(card, fg_color='transparent')
        row.grid(row=6, pady=12, **pad)
        self.start_button = ctk.CTkButton(row, text=T('Tải ảnh', 'Download'), command=self.start, width=180,
                                          height=44, font=self.font(16, 'bold'), corner_radius=14, fg_color=GREEN,
                                          hover_color=GREEN_HOVER)
        self.start_button.pack(side='left')
        self.stop_button = self.soft(row, T('Dừng', 'Stop'), self.stop, 90)
        self.stop_button.configure(state='disabled', height=44)
        self.stop_button.pack(side='left', padx=10)
        self.bar = ctk.CTkProgressBar(row, height=16, progress_color=GREEN, fg_color=LINE)
        self.bar.set(0)
        self.bar.pack(side='left', fill='x', expand=True)

        self.label(card, T('Nhật ký', 'Log'), 14, 'bold', GREEN, anchor='w').grid(row=7, **pad)
        self.log_box = self.textbox(card, 120)
        self.log_box.configure(state='disabled')
        self.log_box.grid(row=8, column=0, sticky='nsew', padx=26, pady=(4, 20))

    def save(self):
        try:
            DATA.parent.mkdir(parents=True, exist_ok=True)
            DATA.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding='utf-8')
        except OSError:
            pass

    def switch(self):
        if not self.job:
            self.data['ui'] = 'vi' if LANG[0] == 'en' else 'en'
            self.save()
            self.again = True
            self.destroy()

    def donate(self):
        d = ctk.CTkToplevel(self, fg_color=CARD)
        d.title(T('Ủng hộ dự án', 'Support this project'))
        d.geometry('600x660')
        d.transient(self)
        d.after(150, d.grab_set)
        text = T(lienket.DONATE_TEXT, 'All my projects stay free.\n\nIf you like them and want to help me find more '
                                      'time to build and fix things, you can support me here:')
        self.label(d, text, 13, wraplength=540).pack(padx=24, pady=(14, 0))
        self.label(d, '', image=picture('donate_qr', 370)).pack(pady=10)
        self.label(d, f'{lienket.BANK} · {lienket.OWNER}\n{lienket.ACCOUNT}', 16, 'bold').pack()

        def copy():
            self.clipboard_clear()
            self.clipboard_append(lienket.ACCOUNT)
            button.configure(text=T('Đã chép số tài khoản', 'Account number copied'))

        button = self.soft(d, T('Chép số tài khoản', 'Copy account number'), copy, 220)
        button.pack(pady=8)

    def choose(self):
        if got := filedialog.askdirectory(initialdir=self.out.get()):
            self.out.set(os.path.normpath(got))

    def open_folder(self):
        try:
            Path(self.out.get()).mkdir(parents=True, exist_ok=True)
            os.startfile(self.out.get())
        except OSError as ex:
            messagebox.showerror(NAME, str(ex))

    def log(self, text):
        self.log_box.configure(state='normal')
        self.log_box.insert('end', text + '\n')
        self.log_box.see('end')
        self.log_box.configure(state='disabled')

    def start(self):
        if self.job:
            return
        urls = core.parse_urls(self.urls.get('1.0', 'end'))
        if not urls:
            return messagebox.showwarning(NAME, T('Dán ít nhất một địa chỉ trang web.', 'Paste at least one address.'))
        if not self.minimum.get().strip().isdigit():
            return messagebox.showwarning(NAME, T('Kích thước ảnh tối thiểu phải là số.', 'Minimum size must be a number.'))
        out = self.out.get().strip()
        if not out:
            return messagebox.showwarning(NAME, T('Chọn thư mục lưu ảnh.', 'Choose where to save.'))
        self.data.update(out=out, min=int(self.minimum.get()), keep=self.keep.get())
        self.save()
        events = self.events
        job = self.job = core.Job(lambda text: events.put(('log', text)),
                                  lambda done, total: events.put(('bar', done / total if total else 0)))
        args = (urls, out, int(self.minimum.get()), self.keep.get())

        def work():
            try:
                saved, errors = job.run(*args)
                events.put(('log', T(f'\nXong: {saved} ảnh, {errors} lỗi.', f'\nDone: {saved} images, {errors} errors.')))
            except core.Cancelled:
                events.put(('log', T('\nĐã dừng. Ảnh đã tải xong vẫn được giữ lại.', '\nStopped. Downloaded images are kept.')))
            except Exception as ex:
                events.put(('log', T(f'\nLỖI: {ex}', f'\nERROR: {ex}')))
            events.put(('end', None))

        self.start_button.configure(state='disabled')
        self.stop_button.configure(state='normal')
        self.bar.set(0)
        threading.Thread(target=work, daemon=True).start()

    def stop(self):
        if self.job:
            self.job.stop.set()
            self.stop_button.configure(state='disabled')

    def close(self):
        # chờ công việc dừng hẳn để trình duyệt ngầm và file tạm được dọn sạch
        self.closing = True
        if self.job:
            self.stop()
        else:
            self.destroy()

    def pump(self):
        level = None
        while not self.events.empty():
            kind, value = self.events.get()
            if kind == 'log':
                self.log(english(value) if LANG[0] == 'en' else value)
            elif kind == 'bar':
                level = value
            else:
                self.job = None
                self.start_button.configure(state='normal')
                self.stop_button.configure(state='disabled')
        if level is not None:
            self.bar.set(level)
        if self.closing and not self.job:
            return self.destroy()
        self.after(100, self.pump)


def run():
    hub.register('downloader')
    ctk.set_appearance_mode('light')
    while True:
        window = App()
        window.mainloop()
        if not window.again:
            break


if __name__ == '__main__':
    if '--cli' in sys.argv:
        sys.argv.remove('--cli')
        sys.exit(core.run_cli(sys.argv[1:]))
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    run()
