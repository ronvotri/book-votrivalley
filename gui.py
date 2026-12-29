"""Comic Ad Cleaner: giao diện cửa sổ cùng phong cách các app VotriValley. Phần quét dùng lại app.py."""
import json
import os
import queue
import shutil
import sys
import threading
import traceback
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image, ImageOps

import app as core
import hub
import lienket
import update

BG, CARD, FIELD, LINE = '#F5E8DA', '#FDF6EC', '#E9EBD5', '#EADCCB'
GREEN, GREEN_HOVER, INK, SOFT = '#2F7A45', '#256338', '#3B2A24', '#F9F0E3'
RED, RED_HOVER = '#B4533C', '#94412E'
NAME = 'VotriValley RemoveAD'
VERSION = '1.1'
ASSETS = Path(getattr(sys, '_MEIPASS', Path(__file__).parent)) / 'assets'
DATA = Path(os.environ.get('APPDATA', Path.home())) / 'VotriAdCleaner' / 'data.json'
PAGE, COLUMNS = 40, 5

LANG = ['vi']
REASONS = {'Khác kích thước': 'Different size', 'Lệch tỉ lệ': 'Different shape', 'Khác định dạng': 'Different format',
           'Có trong tập mẫu': 'In reference volume', 'Trùng lặp nhưng đúng chuẩn': 'Repeated but normal size'}


# lỗi quét của app.py viết bằng tiếng Việt
ERRORS = {'Thư mục không tồn tại': 'Folder not found',
          'Không tìm thấy thư mục tập con nào bên trong thư mục này.': 'There are no volume folders inside this folder.',
          'Không tìm thấy file ảnh nào trong các thư mục tập con.': 'There are no images in the volume folders.'}


def english(text):
    for vi, en in ERRORS.items():
        text = text.replace(vi, en)
    return text


def T(vi, en):
    return en if LANG[0] == 'en' else vi


def backup_of(root):
    root = Path(root).resolve()
    return root.parent / f'_removed_ads_{root.name}'


def clean(root, files, delete=False):
    """Chuyển (hoặc xóa) các ảnh đã chọn. Trả về (số file xong, danh sách lỗi)."""
    root, done, errors = Path(root).resolve(), 0, []
    for name in dict.fromkeys(files):
        src = Path(name)
        try:
            if not src.is_file() or not core.is_within_root(name, str(root)):
                continue
            if delete:
                src.unlink()
            else:
                dst = backup_of(root) / src.resolve().relative_to(root)
                dst.parent.mkdir(parents=True, exist_ok=True)
                at = 2
                while dst.exists():  # không ghi đè ảnh đã lọc lần trước
                    dst = dst.with_name(f'{src.stem} ({at}){src.suffix}')
                    at += 1
                shutil.move(str(src), str(dst))
            done += 1
        except OSError as ex:
            errors.append(f'{src.name}: {ex}')
    return done, errors


def restore(root):
    """Đưa mọi ảnh trong thư mục backup về chỗ cũ; chỗ nào đã có file thì để nguyên trong backup."""
    root, back = Path(root).resolve(), backup_of(root)
    done, kept = 0, 0
    for src in [p for p in back.rglob('*') if p.is_file()]:
        dst = root / src.relative_to(back)
        if dst.exists():
            kept += 1
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        done += 1
    for folder, _, _ in sorted(os.walk(back), reverse=True):
        try:
            os.rmdir(folder)  # chỉ xóa được thư mục rỗng
        except OSError:
            pass
    return done, kept


def thumbnail(path):
    try:
        with Image.open(path) as im:
            return ImageOps.contain(im.convert('RGB'), (150, 170))
    except OSError:
        return Image.new('RGB', (150, 170), '#cccccc')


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
        self.again = self.busy = False
        self.groups, self.selected, self.thumbs, self.shown, self.root_scanned = [], set(), {}, 0, None
        self.jobs, self.boxes = queue.Queue(), {}
        self.title(NAME)
        scale = ctk.ScalingTracker.get_window_scaling(self)
        self.geometry(f'940x{min(860, round((self.winfo_screenheight() - 90) / scale))}')
        self.minsize(880, 600)
        self.iconbitmap(str(ASSETS / 'icon.ico'))
        self.build()
        self.after(100, self.poll)
        update.watch(self, NAME, 'removead-v', 'VotriValley-RemoveAD.exe', VERSION, LANG[0] == 'en', lambda: self.busy)
        self.after(600, lambda: update.news(self, 'removead', VERSION, T('• Nút VotriValley Apps ở góc phải trên\n• Mèo mới cho DownPic và RemoveAD\n• Thêm tiếng Anh cho nhật ký và thông báo lỗi', '• VotriValley Apps button in the top right corner\n• New cats for DownPic and RemoveAD\n• English log and error messages'), LANG[0] == 'en'))

    def font(self, size=14, weight='normal'):
        return ctk.CTkFont('Segoe UI', size, weight)

    def soft(self, master, text, command, width=0, image=None):
        return ctk.CTkButton(master, text=text, command=command, image=image, width=width, height=34,
                             font=self.font(), corner_radius=12, fg_color=SOFT, hover_color=FIELD,
                             border_width=1, border_color=LINE, text_color=INK)

    def label(self, master, text, size=14, weight='normal', color=INK, **kw):
        return ctk.CTkLabel(master, text=text, font=self.font(size, weight), text_color=color, **kw)

    def check(self, master, text, variable=None, command=None):
        return ctk.CTkCheckBox(master, text=text, variable=variable, command=command, font=self.font(),
                               text_color=INK, fg_color=GREEN, hover_color=GREEN_HOVER, border_color=GREEN,
                               checkmark_color='white', corner_radius=6)

    def entry(self, master, variable, width=200, hint=''):
        return ctk.CTkEntry(master, textvariable=variable, width=width, height=36, font=self.font(),
                            placeholder_text=hint, fg_color=FIELD, border_width=0, corner_radius=12, text_color=INK)

    def big(self, master, text, command, color=GREEN, hover=GREEN_HOVER, width=200):
        return ctk.CTkButton(master, text=text, command=command, width=width, height=44, font=self.font(16, 'bold'),
                             corner_radius=14, fg_color=color, hover_color=hover, text_color='white')

    def build(self):
        bottom = ctk.CTkFrame(self, fg_color=CARD, corner_radius=20)
        bottom.pack(side='bottom', fill='x', padx=24, pady=(0, 14))
        card = self.card = ctk.CTkScrollableFrame(self, fg_color=CARD, corner_radius=28)
        card.pack(fill='both', expand=True, padx=24, pady=(14, 10))

        head = ctk.CTkFrame(card, fg_color='transparent')
        head.pack(fill='x', padx=20)
        self.label(head, '', image=picture('logo', 50)).pack(side='left')
        hub.button(head, lambda: hub.show(self, LANG[0] == 'en', 'cleaner'), 36).pack(side='right', padx=(8, 0), anchor='n')
        self.soft(head, '💜 Donate', self.donate, 100).pack(side='right', padx=4, anchor='n')
        self.soft(head, 'Discord', lambda: webbrowser.open(lienket.DISCORD), 90).pack(side='right', padx=4, anchor='n')
        self.soft(head, '🌐 VI' if LANG[0] == 'en' else '🌐 EN', self.switch, 70).pack(side='right', padx=4, anchor='n')
        title = ctk.CTkFrame(card, fg_color='transparent')
        title.pack(fill='x', padx=20)
        self.label(title, NAME, 30, 'bold').pack(side='left')
        self.label(title, '', image=picture('cat', 84)).pack(side='left', padx=12)

        row = ctk.CTkFrame(card, fg_color='transparent')
        row.pack(fill='x', padx=20, pady=(8, 0))
        self.label(row, T('Thư mục bộ truyện', 'Series folder'), 16, 'bold', width=160, anchor='w').pack(side='left')
        self.folder = ctk.StringVar(value=self.data.get('folder', ''))
        self.entry(row, self.folder).pack(side='left', fill='x', expand=True)
        self.soft(row, T(' Chọn thư mục', ' Choose folder'), self.browse, 140, picture('folder', 18)).pack(side='left', padx=(8, 0))
        self.label(card, T('Chọn thư mục gốc chứa các tập (tap-1, tap-2...), không chọn từng tập.',
                           'Pick the series folder that holds the volumes, not a single volume.'), 12).pack(anchor='w', padx=180)

        row = ctk.CTkFrame(card, fg_color='transparent')
        row.pack(fill='x', padx=180, pady=4)
        self.min_dup = ctk.StringVar(value=str(self.data.get('min_dup', 3)))
        self.refs = ctk.StringVar(value=self.data.get('refs', ''))
        self.outliers = ctk.BooleanVar(value=self.data.get('outliers', False))
        self.label(row, T('Lặp ở ít nhất', 'Repeated in at least')).pack(side='left')
        self.entry(row, self.min_dup, 52).pack(side='left', padx=6)
        self.label(row, T('tập', 'volumes')).pack(side='left')
        self.check(row, T('Hiện cả ảnh lẻ khác cỡ', 'Also show odd single images'), self.outliers).pack(side='left', padx=18)
        row = ctk.CTkFrame(card, fg_color='transparent')
        row.pack(fill='x', padx=180)
        self.label(row, T('Tập mẫu (tùy chọn)', 'Clean volumes (optional)')).pack(side='left')
        self.entry(row, self.refs, 240).pack(side='left', padx=8)
        self.label(row, T('ví dụ: tap-1, tap-2', 'e.g. tap-1, tap-2'), 12).pack(side='left')

        self.scan_button = self.big(card, T('🔍 Quét ngay', '🔍 Scan'), self.scan)
        self.scan_button.pack(pady=10)
        self.status = self.label(card, T('Sẵn sàng', 'Ready'), 15, 'bold', GREEN, wraplength=800)
        self.status.pack()

        self.tools = ctk.CTkFrame(card, fg_color='transparent')
        for text, pick in ((T('Chọn mục nghi ngờ', 'Select suspects'), lambda g: g['auto_select']),
                           (T('Chọn tất cả', 'Select all'), lambda g: True),
                           (T('Bỏ chọn hết', 'Select none'), lambda g: False)):
            self.soft(self.tools, text, lambda pick=pick: self.select(pick), 130).pack(side='left', padx=4)
        self.grid_box = ctk.CTkFrame(card, fg_color='transparent')
        self.grid_box.pack(fill='x', padx=8, pady=6)
        for i in range(COLUMNS):
            self.grid_box.grid_columnconfigure(i, weight=1, uniform='g')
        self.more = self.soft(card, '', self.show_more, 200)

        self.summary = self.label(bottom, '', 14, 'bold')
        self.summary.grid(row=0, column=0, sticky='w', padx=18, pady=(10, 0))
        bottom.grid_columnconfigure(0, weight=1)
        self.modes = [T('Chuyển vào thư mục backup (an toàn)', 'Move to a backup folder (safe)'),
                      T('Xóa vĩnh viễn (không lấy lại được)', 'Delete permanently (no undo)')]
        self.mode = ctk.StringVar(value=self.modes[0])
        ctk.CTkOptionMenu(bottom, values=self.modes, variable=self.mode, width=340, height=36, font=self.font(),
                          dropdown_font=self.font(), corner_radius=12, fg_color=FIELD, button_color='#8FA282',
                          button_hover_color='#7C9170', text_color=INK, dropdown_fg_color=CARD,
                          dropdown_text_color=INK, dropdown_hover_color=FIELD).grid(row=1, column=0, sticky='w', padx=18, pady=(4, 10))
        self.clean_button = self.big(bottom, T('🧹 Lọc ảnh đã chọn', '🧹 Remove selected'), self.remove, RED, RED_HOVER)
        self.clean_button.grid(row=0, column=1, rowspan=2, padx=8)
        side = ctk.CTkFrame(bottom, fg_color='transparent')
        side.grid(row=0, column=2, rowspan=2, padx=(0, 12), pady=6)
        self.soft(side, T('↩ Khôi phục ảnh đã lọc', '↩ Restore removed'), self.undo, 190).pack(pady=2)
        self.soft(side, T('Mở thư mục backup', 'Open backup folder'), self.open_backup, 190).pack(pady=2)
        self.update_summary()

    def save(self):
        try:
            DATA.parent.mkdir(parents=True, exist_ok=True)
            DATA.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding='utf-8')
        except OSError:
            traceback.print_exc()

    def switch(self):
        if not self.busy:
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

    def browse(self):
        got = filedialog.askdirectory(title=T('Chọn thư mục bộ truyện', 'Choose the series folder'))
        if got:
            self.folder.set(str(Path(got)))

    def run_job(self, text, job, done):
        self.busy = True
        self.status.configure(text=text)
        for button in (self.scan_button, self.clean_button):
            button.configure(state='disabled')

        def work():
            try:
                self.jobs.put((done, job(), None))
            except Exception as ex:
                traceback.print_exc()
                self.jobs.put((done, None, ex))

        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        while not self.jobs.empty():
            done, result, error = self.jobs.get()
            self.busy = False
            self.scan_button.configure(state='normal')
            if error:
                self.status.configure(text=f'{T("Lỗi", "Error")}: {english(str(error)) if LANG[0] == "en" else error}')
            else:
                done(result)
            self.update_summary()
        self.after(100, self.poll)

    def scan(self, note=''):
        if self.busy:
            return
        root = self.folder.get().strip().strip('"')
        if not root:
            return self.status.configure(text=T('Chọn thư mục bộ truyện trước đã.', 'Choose the series folder first.'))
        try:
            minimum = max(2, int(self.min_dup.get()))
        except ValueError:
            minimum = 3
        refs = [x.strip() for x in self.refs.get().replace(';', ',').split(',') if x.strip()]
        outliers = self.outliers.get()
        self.data.update(folder=root, min_dup=minimum, refs=self.refs.get(), outliers=outliers)
        self.save()
        self.clear_results()

        def job():
            found = core.scan_folder(root, refs, minimum, outliers)
            return found, {g['id']: thumbnail(g['sample_path']) for g in found['groups']}

        def done(result):
            found, images = result
            self.root_scanned, self.groups = found['root'], found['groups']
            self.thumbs = {k: ctk.CTkImage(v, size=v.size) for k, v in images.items()}
            self.selected = {g['id'] for g in self.groups if g['auto_select']}
            files = sum(g['file_count'] for g in self.groups)
            text = T(f'{found["total_volumes"]} tập, {found["total_files"]} ảnh. Nghi ngờ {len(self.groups)} nhóm ({files} ảnh).',
                     f'{found["total_volumes"]} volumes, {found["total_files"]} images. {len(self.groups)} suspect groups ({files} images).')
            if not self.groups:
                text += T(' Không thấy quảng cáo nào.', ' No ads found.')
            self.status.configure(text=f'{note}\n{text}' if note else text)
            if self.groups:
                self.tools.pack(before=self.grid_box, pady=(6, 0))
                self.show_more()

        self.run_job(T('Đang quét, truyện dài có thể mất một lúc...', 'Scanning, long series can take a while...'), job, done)

    def clear_results(self):
        for child in self.grid_box.winfo_children():
            child.destroy()
        self.tools.pack_forget()
        self.more.pack_forget()
        self.groups, self.selected, self.thumbs, self.shown, self.boxes = [], set(), {}, 0, {}
        self.root_scanned = None
        self.update_summary()

    def show_more(self):
        for i in range(self.shown, min(self.shown + PAGE, len(self.groups))):
            g = self.groups[i]
            cell = ctk.CTkFrame(self.grid_box, fg_color=SOFT, corner_radius=14, border_width=1, border_color=LINE)
            cell.grid(row=i // COLUMNS, column=i % COLUMNS, sticky='nsew', padx=4, pady=4)
            image = self.label(cell, '', image=self.thumbs[g['id']], cursor='hand2')
            image.pack(pady=(8, 2))
            image.bind('<Button-1>', lambda e, g=g: self.zoom(g))
            box = self.check(cell, T(f'Lọc {g["file_count"]} ảnh', f'Remove {g["file_count"]}'),
                             command=lambda key=g['id']: self.toggle(key))
            if g['id'] in self.selected:
                box.select()
            box.pack()
            self.boxes[g['id']] = box
            reasons = ', '.join(T(r, REASONS.get(r, r)) for r in g['reasons'])
            self.label(cell, f'{g["sample_label"]}\n{reasons}', 11, wraplength=140).pack(pady=(0, 6))
        self.shown = min(self.shown + PAGE, len(self.groups))
        self.more.pack_forget()
        if self.shown < len(self.groups):
            self.more.configure(text=T(f'Xem thêm ({len(self.groups) - self.shown} nhóm)',
                                       f'Show more ({len(self.groups) - self.shown} groups)'))
            self.more.pack(pady=8)

    def zoom(self, g):
        with Image.open(g['sample_path']) as im:
            view = ImageOps.contain(im.convert('RGB'), (620, 700))
        d = ctk.CTkToplevel(self, fg_color=CARD)
        d.title(g['sample_label'])
        d.transient(self)
        picture_ = ctk.CTkImage(view, size=view.size)
        label = self.label(d, '', image=picture_)
        label.pack(padx=12, pady=12)
        label.bind('<Button-1>', lambda e: d.destroy())
        d.after(150, d.grab_set)

    def toggle(self, key):
        self.selected ^= {key}
        self.update_summary()

    def select(self, pick):
        self.selected = {g['id'] for g in self.groups if pick(g)}
        for key, box in self.boxes.items():
            box.select() if key in self.selected else box.deselect()
        self.update_summary()

    def chosen_files(self):
        cache = core.STATE['scan_cache']
        return list(dict.fromkeys(f for key in self.selected for f in cache.get(key, [])))

    def update_summary(self):
        files = len(self.chosen_files()) if self.selected else 0
        self.summary.configure(text=T(f'Đang chọn {len(self.selected)} nhóm ({files} ảnh)',
                                      f'{len(self.selected)} groups selected ({files} images)'))
        self.clean_button.configure(state='normal' if files and not self.busy else 'disabled')

    def remove(self):
        files, root = self.chosen_files(), self.root_scanned
        if self.busy or not files or not root:
            return
        delete = self.mode.get() == self.modes[1]
        ask = T(f'XÓA VĨNH VIỄN {len(files)} ảnh? Không lấy lại được.', f'PERMANENTLY DELETE {len(files)} images? There is no undo.') if delete \
            else T(f'Chuyển {len(files)} ảnh sang thư mục backup?\n\n{backup_of(root)}', f'Move {len(files)} images to the backup folder?\n\n{backup_of(root)}')
        if not messagebox.askyesno(NAME, ask, icon='warning' if delete else 'question', default='no' if delete else 'yes'):
            return

        def done(result):
            count, errors = result
            note = T(f'Đã xóa {count} ảnh.', f'Deleted {count} images.') if delete else T(f'Đã lọc {count} ảnh.', f'Removed {count} images.')
            if errors:
                messagebox.showwarning(NAME, '\n'.join(errors[:10]))
            self.mode.set(self.modes[0])
            self.scan(note)

        self.run_job(T('Đang lọc...', 'Removing...'), lambda: clean(root, files, delete), done)

    def undo(self):
        root = self.folder.get().strip().strip('"')
        if self.busy:
            return
        if not root or not backup_of(root).is_dir():
            return self.status.configure(text=T('Chưa có ảnh nào được lọc ở bộ này.', 'Nothing has been removed from this series.'))
        if not messagebox.askyesno(NAME, T('Đưa mọi ảnh trong thư mục backup về chỗ cũ?', 'Move every backed-up image back?')):
            return

        def done(result):
            count, kept = result
            note = T(f'Đã khôi phục {count} ảnh.', f'Restored {count} images.')
            if kept:
                note += T(f' {kept} ảnh trùng tên nên vẫn nằm trong backup.', f' {kept} stayed in the backup (name already exists).')
            self.scan(note)

        self.run_job(T('Đang khôi phục...', 'Restoring...'), lambda: restore(root), done)

    def open_backup(self):
        root = self.folder.get().strip().strip('"')
        if root and backup_of(root).is_dir():
            os.startfile(backup_of(root))
        else:
            self.status.configure(text=T('Chưa có thư mục backup.', 'There is no backup folder yet.'))


def run():
    hub.register('cleaner')
    ctk.set_appearance_mode('light')
    while True:
        window = App()
        window.mainloop()
        if not window.again:
            break


if __name__ == '__main__':
    run()
