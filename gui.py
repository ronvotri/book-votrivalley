"""Giao diện của OCR Sách (phong cách Votri Valley)."""
import json, os, queue, sys, threading, traceback, webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox
import tkinter as tk
import customtkinter as ctk
from PIL import Image, ImageDraw
import capnhat, ghep, hub, lienket, ngonngu, ocr_sach
from ngonngu import t

BG, CARD, FIELD, LINE = '#F5E8DA', '#FDF6EC', '#E9EBD5', '#EADCCB'
GREEN, GREEN_HOVER, INK, SOFT = '#2F7A45', '#256338', '#3B2A24', '#F9F0E3'
# tài nguyên nằm trong gói exe, hoặc cạnh mã nguồn
ASSETS = Path(getattr(sys, '_MEIPASS', ocr_sach.APP)) / 'assets'
DATA = Path(os.environ.get('APPDATA', Path.home())) / 'OCRSach' / 'data.json'


def load_data():
    try:
        return json.loads(DATA.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def save_data(data):
    try:
        DATA.parent.mkdir(parents=True, exist_ok=True)
        DATA.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    except OSError:
        traceback.print_exc()


def picture(name, height):
    im = Image.open(ASSETS / f'{name}.png')
    return ctk.CTkImage(im, size=(round(im.width * height / im.height), height))


def glyph(kind, size=26):
    """Vẽ biểu tượng lịch sử, cài đặt, nút phát."""
    s = 8 * size
    im = Image.new('RGBA', (s, s))
    d = ImageDraw.Draw(im)
    w = s // 12
    if kind == 'history':
        d.arc((w, w, s - w, s - w), 215, 525, fill=INK, width=w)
        d.line((s / 2, s * .27, s / 2, s / 2, s * .68, s * .62), fill=INK, width=w, joint='curve')
        d.polygon([(0, s * .25), (s * .28, s * .3), (s * .08, s * .48)], fill=INK)
    elif kind == 'gear':
        import math
        c = s / 2
        pts = []
        for i in range(8):
            for da, r in ((-14, .36), (-9, .48), (9, .48), (14, .36)):
                a = math.radians(i * 45 + da)
                pts.append((c + s * r * math.cos(a), c + s * r * math.sin(a)))
        d.line(pts + pts[:2], fill=INK, width=w, joint='curve')
        d.ellipse((c - s * .14, c - s * .14, c + s * .14, c + s * .14), outline=INK, width=w)
    else:
        d.polygon([(s * .2, s * .1), (s * .9, s / 2), (s * .2, s * .9)], fill='white')
    return ctk.CTkImage(im, size=(size, size))


def run():
    hub.register('books')
    while _window():
        pass


def _window():
    """Một cửa sổ; trả về True khi cần mở lại để đổi ngôn ngữ."""
    global ctk, messagebox, filedialog
    if not isinstance(messagebox, ngonngu.Boxes):
        ctk, messagebox, filedialog = ngonngu.widgets(ctk), ngonngu.Boxes(messagebox), ngonngu.Boxes(filedialog)
    ctk.set_appearance_mode('light')
    root = ctk.CTk(fg_color=BG)
    root.title('Votri Valley Books')
    root.geometry('940x800')
    root.minsize(880, 760)
    icon = ocr_sach.APP / 'icon.ico'
    if not icon.exists():
        icon = ASSETS / 'icon.ico'
    if icon.exists():
        root.iconbitmap(str(icon))

    data = load_data()
    ngonngu.LANG[0] = data.get('ui', 'vi')
    restart = []
    downloads = Path.home() / 'Downloads'
    src, files = [None], []
    out = ctk.StringVar(value=data.get('outdir') or str(downloads if downloads.exists() else Path.home()))
    txt = ctk.BooleanVar(value=data.get('txt', True))
    epub = ctk.BooleanVar(value=data.get('epub', True))
    extra = {k: ctk.BooleanVar(value=data.get(k, False)) for k in ('pdf', 'azw3')}
    font = lambda size=15, weight='normal': ctk.CTkFont('Segoe UI', size, weight)

    card = ctk.CTkFrame(root, fg_color=CARD, corner_radius=28)
    card.pack(fill='both', expand=True, padx=28, pady=24)
    card.grid_columnconfigure(0, weight=1)
    card.grid_rowconfigure(2, weight=1)

    def soft(master, text, command, image=None, width=0, height=44):
        return ctk.CTkButton(master, text=text, command=command, image=image, width=width, height=height,
                             font=font(), corner_radius=12, fg_color=SOFT, hover_color=FIELD,
                             border_width=1, border_color=LINE, text_color=INK)

    def link(master, text, command):
        return ctk.CTkButton(master, text=text, command=command, fg_color='transparent', hover_color=FIELD,
                             text_color=GREEN, font=ctk.CTkFont('Segoe UI', 15, 'bold', underline=True), width=10)

    def icon_button(master, kind, command):
        return ctk.CTkButton(master, text='', image=glyph(kind), command=command, width=44, height=44,
                             fg_color='transparent', hover_color=FIELD, corner_radius=22)

    def line(master, row, gap=18):
        ctk.CTkFrame(master, height=2, fg_color=LINE).grid(row=row, column=0, columnspan=2, sticky='ew', pady=gap)

    def open_dir(path):
        if Path(path).is_dir():
            os.startfile(path)

    def remember(results):
        data.update(outdir=out.get(), txt=txt.get(), epub=epub.get(), pdf=extra['pdf'].get(),
                    azw3=extra['azw3'].get())
        stamp = datetime.now().strftime('%d/%m/%Y %H:%M')
        data['history'] = ([dict(time=stamp, path=str(p)) for p in results] + data.get('history', []))[:40]
        save_data(data)

    def dialog(title, height):
        d = ctk.CTkToplevel(root, fg_color=CARD)
        d.title(t(title))
        d.geometry(f'600x{height}')
        d.transient(root)
        d.after(150, d.grab_set)
        ctk.CTkLabel(d, text=title, font=font(22, 'bold'), text_color=INK).pack(anchor='w', padx=24, pady=(18, 8))
        return d

    def show_news():
        # hiện một lần sau mỗi bản cập nhật
        if data.get('seen') == capnhat.VERSION:
            return
        d = dialog('🆕 Có gì mới', 280)
        ctk.CTkLabel(d, text='• Thêm giao diện Tiếng Việt / English\n• Ghép sách: chia phần theo tập hoặc đọc liền\n• Đổi tên tab: Chuyển sách, Ghép sách', font=font(15), text_color=INK,
                     justify='left').pack(anchor='w', padx=28)

        def close():
            data['seen'] = capnhat.VERSION
            save_data(data)
            d.destroy()

        d.protocol('WM_DELETE_WINDOW', close)
        soft(d, 'Đã hiểu', close, width=140).pack(pady=16)

    def show_history():
        d = dialog('Lịch sử', 440)
        box = ctk.CTkScrollableFrame(d, fg_color='transparent')
        box.pack(fill='both', expand=True, padx=16, pady=(0, 16))
        box.grid_columnconfigure(0, weight=1)
        items = data.get('history', [])
        if not items:
            ctk.CTkLabel(box, text='Chưa có file nào.', font=font(), text_color=INK).grid(pady=20)
        for i, h in enumerate(items):
            p = Path(h['path'])
            ctk.CTkLabel(box, text=f'{p.name}\n{h["time"]}', font=font(13), text_color=INK, justify='left',
                         anchor='w', wraplength=420).grid(row=i, column=0, sticky='w', pady=4)
            link(box, 'Mở thư mục', lambda f=p.parent: open_dir(f)).grid(row=i, column=1, sticky='e')

    def choose_out():
        p = filedialog.askdirectory(initialdir=out.get())
        if p:
            out.set(os.path.normpath(p))
            data['outdir'] = out.get()
            save_data(data)

    def show_settings():
        d = dialog('Cài đặt', 260)
        ctk.CTkLabel(d, text='Thư mục lưu mặc định', font=font(15, 'bold'), text_color=INK).pack(anchor='w', padx=24)
        ctk.CTkLabel(d, textvariable=out, font=font(13), text_color=INK, wraplength=540,
                     justify='left').pack(anchor='w', padx=24, pady=(0, 6))
        row = ctk.CTkFrame(d, fg_color='transparent')
        row.pack(anchor='w', padx=24)
        soft(row, 'Đổi thư mục', choose_out, width=140).pack(side='left', padx=(0, 10))

        def clear():
            if messagebox.askyesno('Votri Valley Books', 'Xóa danh sách lịch sử? (File đã tạo vẫn còn nguyên.)', parent=d):
                data['history'] = []
                save_data(data)

        soft(row, 'Xóa lịch sử', clear, width=140).pack(side='left')
        ctk.CTkLabel(d, text='Sách được xử lý ngay trên máy này, không gửi đi đâu.', font=font(13),
                     text_color=GREEN).pack(anchor='w', padx=24, pady=18)

    # ---------- Đầu trang ----------
    head = ctk.CTkFrame(card, fg_color='transparent')
    head.grid(row=0, column=0, sticky='ew', padx=36, pady=(14, 0))
    head.grid_columnconfigure(0, weight=1)
    ctk.CTkLabel(head, text='', image=picture('logo', 66)).grid(row=0, column=0, sticky='w')
    icons = ctk.CTkFrame(head, fg_color='transparent')
    icons.grid(row=0, column=1, sticky='ne')

    def show_discord():
        if lienket.DISCORD:
            return webbrowser.open(lienket.DISCORD)
        messagebox.showinfo('Votri Valley Books', 'Link Discord sẽ được cập nhật trong bản sau.')

    def show_donate():
        d = dialog('Ủng hộ dự án', 690)
        ctk.CTkLabel(d, text='💜 ỦNG HỘ CÁC DỰ ÁN CỦA MÌNH', font=font(18, 'bold'), text_color=INK).pack(pady=(16, 6))
        ctk.CTkLabel(d, text=lienket.DONATE_TEXT, font=font(13), text_color=INK, wraplength=540,
                     justify='center').pack(padx=24)
        qr = Image.open(ASSETS / 'donate_qr.png')
        height = 370
        image = ctk.CTkImage(qr, size=(round(qr.width * height / qr.height), height))
        ctk.CTkLabel(d, text='', image=image).pack(pady=10)
        ctk.CTkLabel(d, text=f'{lienket.BANK} · {lienket.OWNER}\n{lienket.ACCOUNT}', font=font(16, 'bold'),
                     text_color=INK).pack()

        def copy():
            root.clipboard_clear()
            root.clipboard_append(lienket.ACCOUNT)
            button.configure(text='Đã chép số tài khoản')

        button = soft(d, 'Chép số tài khoản', copy, width=220, height=36)
        button.pack(pady=8)

    soft(icons, '🧩 Apps', lambda: hub.show(root, ngonngu.LANG[0] == 'en', 'books'), width=80, height=34).pack(side='left', padx=4)
    soft(icons, 'Discord', show_discord, width=90, height=34).pack(side='left', padx=4)
    soft(icons, '💜 Donate', show_donate, width=100, height=34).pack(side='left', padx=4)
    icon_button(icons, 'history', show_history).pack(side='left', padx=4)
    icon_button(icons, 'gear', show_settings).pack(side='left', padx=4)
    def switch():
        if any(str(area[2].cget('state')) == 'disabled' for area in (scan_area, join_area)):
            return
        data['ui'] = 'vi' if ngonngu.LANG[0] == 'en' else 'en'
        save_data(data)
        restart.append(True)
        root.destroy()

    soft(icons, '🌐 VI' if ngonngu.LANG[0] == 'en' else '🌐 EN', switch, width=64, height=34).pack(side='left', padx=4)
    title = ctk.CTkFrame(card, fg_color='transparent')
    title.grid(row=1, column=0, sticky='ew', padx=36)
    ctk.CTkLabel(title, text='Votri Valley Books', font=font(32, 'bold'), text_color=INK).pack(side='left')
    ctk.CTkLabel(title, text='', image=picture('cat', 66)).pack(side='left', padx=10)

    pages = {}

    def show(name):
        for frame in pages.values():
            frame.grid_forget()
        pages[name].grid(row=2, column=0, sticky='nsew', padx=36, pady=(6, 14))

    tabs = ctk.CTkSegmentedButton(title, values=['Chuyển sách', 'Ghép sách'], command=show, font=font(14),
                                  height=34, corner_radius=12, fg_color=FIELD, unselected_color=FIELD,
                                  unselected_hover_color=LINE, selected_color=GREEN,
                                  selected_hover_color=GREEN_HOVER, text_color='#FFFFFF')
    tabs.configure(unselected_color='#8FA382', fg_color='#8FA382')
    tabs.pack(side='right')

    for name in ('Chuyển sách', 'Ghép sách'):
        frame = ctk.CTkFrame(card, fg_color='transparent')
        frame.grid(row=2, column=0, sticky='nsew', padx=36, pady=(6, 14))
        frame.grid_columnconfigure(1, weight=1)
        pages[name] = frame

    def row_label(master, row, text):
        ctk.CTkLabel(master, text=text, font=font(16, 'bold'), text_color=INK, width=170,
                     anchor='w').grid(row=row, column=0, sticky='w')

    def cell(master, row):
        f = ctk.CTkFrame(master, fg_color='transparent')
        f.grid(row=row, column=1, sticky='ew')
        return f

    ads_on = ctk.BooleanVar(value=data.get('ads', True))
    typos_on = ctk.BooleanVar(value=data.get('typos', True))

    def edit_rules():
        d = dialog('Từ cần xóa hoặc sửa', 420)
        ctk.CTkLabel(d, text='Mỗi dòng một mục. Gõ chữ cần xóa, hoặc viết  sai=đúng  để thay.\nVí dụ:\n'
                     'Sách được chia sẻ bởi nhóm ABC\nĐăm phần=Đàm phán', font=font(13), text_color=INK,
                     justify='left').pack(anchor='w', padx=24, pady=(14, 8))
        box = ctk.CTkTextbox(d, height=220, font=font(14), fg_color=FIELD, text_color=INK, corner_radius=12)
        box.pack(fill='x', padx=24)
        box.insert('1.0', data.get('rules', ''))

        def save():
            data['rules'] = box.get('1.0', 'end').strip()
            save_data(data)
            d.destroy()

        soft(d, 'Lưu', save, width=140).pack(pady=12)

    def clean_row(master, row):
        row_label(master, row, 'Làm sạch chữ')
        f = cell(master, row)
        check(f, 'Xóa watermark', ads_on).pack(side='left', padx=(0, 16))
        check(f, 'Sửa lỗi chính tả', typos_on).pack(side='left', padx=(0, 16))
        soft(f, 'Từ cần xóa / sửa', edit_rules, width=150, height=32).pack(side='left')

    language = ctk.StringVar(value=data.get('language', 'Tiếng Việt'))

    def language_row(master, row):
        row_label(master, row, 'Ngôn ngữ sách')
        ctk.CTkSegmentedButton(cell(master, row), values=['Tiếng Việt', 'Tiếng Anh'], variable=language, font=font(13),
                               fg_color='#8FA282', unselected_color='#8FA282', unselected_hover_color='#7C9170',
                               selected_color=GREEN, selected_hover_color=GREEN, text_color='#FFFFFF').pack(side='left')

    def clean_value():
        ads, typos = data['ads'], data['typos'] = ads_on.get(), typos_on.get()
        save_data(data)
        return (data.get('rules', ''), ads, typos) if ads or typos else None

    def check(master, text, var):
        return ctk.CTkCheckBox(master, text=text, variable=var, font=font(), text_color=INK, fg_color=GREEN,
                               hover_color=GREEN_HOVER, border_color=GREEN, checkmark_color='white',
                               corner_radius=6)

    def action_area(master, row, text, command):
        """Thanh trạng thái, nút chính và liên kết mở thư mục."""
        status, percent = ctk.StringVar(value=t('Sẵn sàng')), ctk.StringVar(value='0%')
        ctk.CTkLabel(master, textvariable=status, font=font(15, 'bold'), text_color=INK, width=170, anchor='w',
                     wraplength=165, justify='left').grid(row=row, column=0, sticky='w')
        prog = cell(master, row)
        prog.grid_columnconfigure(0, weight=1)
        bar = ctk.CTkProgressBar(prog, height=16, progress_color=GREEN, fg_color=BG, border_width=1,
                                 border_color=LINE)
        bar.set(0)
        bar.configure(progress_color=BG)
        bar.grid(row=0, column=0, sticky='ew')
        ctk.CTkLabel(prog, textvariable=percent, font=font(), text_color=INK, width=52,
                     anchor='e').grid(row=0, column=1)
        buttons = ctk.CTkFrame(master, fg_color='transparent')
        buttons.grid(row=row + 1, column=0, columnspan=2, pady=(16, 0))
        go = ctk.CTkButton(buttons, text=text, command=command, image=glyph('play', 16), width=300, height=54,
                           corner_radius=27, fg_color=GREEN, hover_color=GREEN_HOVER, text_color='white',
                           text_color_disabled='#D9E6DC', font=font(19, 'bold'))
        go.pack(side='left', padx=(0, 24))
        link(buttons, 'Mở thư mục kết quả', lambda: open_dir(out.get())).pack(side='left')

        def value(v):
            bar.configure(progress_color=GREEN if v else BG)
            bar.set(v)
            percent.set(f'{round(v * 100)}%')

        return status, value, go

    def start_job(area, job, outputs_done):
        """Chạy job ở luồng nền và cập nhật giao diện."""
        status, value, go = area
        q = queue.Queue()

        def work():
            try:
                q.put(('done', job(lambda m, p: q.put(('progress', (m, p))))))
            except Exception as ex:
                traceback.print_exc()
                q.put(('error', str(ex)))

        def poll():
            while not q.empty():
                kind, got = q.get()
                if kind == 'progress':
                    status.set(t(got[0]))
                    if got[1] is not None:
                        value(got[1] / 100)
                    continue
                go.configure(state='normal')
                if kind == 'error':
                    status.set(t('Có lỗi'))
                    return messagebox.showerror('Votri Valley Books', got)
                results, notes = got
                status.set(t('Xong rồi!'))
                value(1)
                outputs_done(results)
                return messagebox.showinfo('Votri Valley Books', 'Đã lưu:\n' + '\n'.join(p.name for p in results)
                                           + ('\n\nLưu ý:\n' + '\n'.join(notes[:15]) if notes else ''))
            root.after(150, poll)

        go.configure(state='disabled')
        value(0)
        status.set(t('Đang chuẩn bị...'))
        threading.Thread(target=work, daemon=True).start()
        poll()

    # ---------- Chuyển sách ----------
    scan = pages['Chuyển sách']
    row_label(scan, 0, 'Sách scan')
    pick = cell(scan, 0)
    pick.grid_columnconfigure(0, weight=1)
    chosen = ctk.CTkLabel(pick, text='  Chưa chọn sách', image=picture('file', 26), compound='left', anchor='w',
                          font=font(), text_color=INK, fg_color=FIELD, corner_radius=12, height=46)
    chosen.grid(row=0, column=0, sticky='ew')

    def set_src(p):
        if p:
            src[0] = os.path.normpath(p)
            name = Path(p).name
            chosen.configure(text='  ' + (name if len(name) <= 38 else name[:24] + '…' + name[-12:]))

    soft(pick, ' Chọn file', lambda: set_src(filedialog.askopenfilename(
        filetypes=[('EPUB hoặc PDF', '*.epub *.pdf')])), picture('folder', 22), 118, 46).grid(row=0, column=1,
                                                                                            padx=(10, 0))
    soft(pick, ' Thư mục ảnh', lambda: set_src(filedialog.askdirectory()), picture('image', 22), 140,
         46).grid(row=0, column=2, padx=(10, 0))
    line(scan, 1)
    row_label(scan, 2, 'Nơi lưu kết quả')
    where = cell(scan, 2)
    where.grid_columnconfigure(0, weight=1)
    place = ctk.CTkLabel(where, image=picture('folder', 24), compound='left', anchor='w', font=font(),
                         text_color=INK, fg_color=FIELD, corner_radius=12, height=44)
    place.grid(row=0, column=0, sticky='ew')

    def show_out(*_):
        p = out.get()
        place.configure(text='  ' + (Path(p).name or p))

    out.trace_add('write', show_out)
    show_out()
    link(where, 'Đổi thư mục', choose_out).grid(row=0, column=1, padx=(16, 0))
    line(scan, 3)
    row_label(scan, 4, 'Định dạng đầu ra')
    boxes = cell(scan, 4)
    for text, var in (('Văn bản (.txt)', txt), ('EPUB', epub), ('PDF', extra['pdf']), ('AZW3 (Kindle)', extra['azw3'])):
        check(boxes, text, var).pack(side='left', padx=(0, 28))
    line(scan, 5, 8)
    row_label(scan, 6, 'Bìa sách')
    art = cell(scan, 6)
    new_art = ctk.StringVar(value='')

    def show_art():
        art_label.configure(text=Path(new_art.get()).name[:36] if new_art.get() else 'Giữ bìa gốc')

    def pick_art():
        got = filedialog.askopenfilename(filetypes=[('Ảnh bìa', '*.jpg *.jpeg *.png')])
        if got:
            new_art.set(got)
            show_art()

    soft(art, 'Thay bìa', pick_art, width=100, height=32).pack(side='left')
    soft(art, 'Bỏ chọn', lambda: (new_art.set(''), show_art()), width=90, height=32).pack(side='left', padx=8)
    art_label = ctk.CTkLabel(art, text='Giữ bìa gốc', font=font(13), text_color=INK)
    art_label.pack(side='left', padx=6)
    line(scan, 7, 8)
    clean_row(scan, 8)
    line(scan, 9, 8)
    language_row(scan, 10)
    line(scan, 11, 8)

    def start():
        more = [k for k, v in extra.items() if v.get()]
        if not src[0] or not (txt.get() or epub.get() or more):
            return messagebox.showwarning('Votri Valley Books', 'Hãy chọn sách và ít nhất một định dạng.')
        args = (src[0], out.get(), txt.get(), epub.get())
        cover = new_art.get() or None
        tidy = clean_value()
        code = 'eng' if language.get() == 'Tiếng Anh' else 'vie'
        data['language'] = language.get()
        save_data(data)
        if code == 'eng' and tidy:  # sửa lỗi chính tả chỉ dành cho tiếng Việt
            tidy = (tidy[0], tidy[1], False)
        start_job(scan_area, lambda progress: ocr_sach.convert(*args, progress=progress, extra=more,
                                                             new_cover=cover, clean=tidy, lang=code), remember)

    scan_area = action_area(scan, 12, ' Bắt đầu OCR', start)

    # ---------- Ghép file ----------
    join = pages['Ghép sách']
    join.grid_rowconfigure(0, weight=1)
    row_label(join, 0, 'File cần ghép')
    holder = cell(join, 0)
    holder.grid(sticky='nsew')
    holder.grid_columnconfigure(0, weight=1)
    holder.grid_rowconfigure(0, weight=1)
    lb = tk.Listbox(holder, height=4, font=('Segoe UI', 11), activestyle='none', selectmode='extended', bg=SOFT,
                    fg=INK, borderwidth=8, relief='flat', highlightthickness=1, highlightbackground=LINE,
                    selectbackground=GREEN, selectforeground='white')
    lb.grid(row=0, column=0, sticky='nsew')

    name = ctk.StringVar(value='')
    suggested = ['']

    def refresh(sel=()):
        # gợi ý tên theo quyển đầu, không đè tên người dùng tự đặt
        if name.get() in ('', suggested[0]):
            suggested[0] = t(f'{Path(files[0]).stem} (ghép)') if files else ''
            name.set(suggested[0])
        numbers = [str(i) for i in range(1, len(files) + 1)] or ['1']
        book_box.configure(values=numbers)
        if cbook.get() not in numbers:
            cbook.set('1')
        lb.delete(0, 'end')
        for i, p in enumerate(files, 1):
            lb.insert('end', f'{i}. {p.name}')
        for i in sel:
            lb.selection_set(i)

    def add():
        got = filedialog.askopenfilenames(filetypes=[('Sách', '*.epub *.txt *.pdf')])
        files.extend(Path(p) for p in got)
        refresh()

    def remove():
        for i in reversed(lb.curselection()):
            del files[i]
        refresh()

    def move(step):
        sel = list(lb.curselection())
        if not sel or not 0 <= sel[0] + step or not sel[-1] + step < len(files):
            return
        for i in (sel if step < 0 else reversed(sel)):
            files[i], files[i + step] = files[i + step], files[i]
        refresh([i + step for i in sel])

    side = ctk.CTkFrame(holder, fg_color='transparent')
    side.grid(row=0, column=1, sticky='n', padx=(10, 0))
    for text, cmd in (('Thêm file', add), ('Lên', lambda: move(-1)), ('Xuống', lambda: move(1)), ('Bỏ', remove)):
        soft(side, text, cmd, width=100, height=32).pack(pady=(0, 4))
    line(join, 1, 10)
    row_label(join, 2, 'Tên file ghép')
    JOINED, TOC = 'Đọc liền từ đầu đến cuối', 'Chia phần theo tập (mục lục)'
    parts_var = ctk.StringVar(value=data['join_parts'] if data.get('join_parts') in (JOINED, TOC) else TOC)
    join_name = cell(join, 2)
    ctk.CTkEntry(join_name, textvariable=name, height=40, width=240, font=font(), fg_color=FIELD,
                 border_width=0, corner_radius=12, text_color=INK).pack(side='left', fill='x', expand=True)
    ctk.CTkOptionMenu(join_name, values=[JOINED, TOC], variable=parts_var, width=250, height=40, font=font(13),
                      fg_color=FIELD, button_color=GREEN, text_color=INK, corner_radius=12).pack(side='left', padx=(10, 0))
    line(join, 3, 10)
    row_label(join, 4, 'Định dạng đầu ra')
    jfmt = {k: ctk.BooleanVar(value=k == 'epub') for k in ('epub', 'txt', 'pdf', 'azw3')}
    jbox = cell(join, 4)
    for k, label in (('epub', 'EPUB'), ('txt', 'TXT'), ('pdf', 'PDF'), ('azw3', 'AZW3 (Kindle)')):
        check(jbox, label, jfmt[k]).pack(side='left', padx=(0, 30))
    line(join, 5, 10)

    row_label(join, 6, 'Bìa sách')
    covers = cell(join, 6)
    modes = {'Bìa của quyển': 'book', 'Chèn bìa mới': 'new', 'Bỏ bìa cũ, dùng bìa mới': 'replace'}
    cmode = ctk.StringVar(value='Bìa của quyển')
    cbook, cimage = ctk.StringVar(value='1'), ctk.StringVar(value='')

    def cover_changed(*_):
        book_box.pack_forget()
        pick_box.pack_forget()
        (book_box if cmode.get() == 'Bìa của quyển' else pick_box).pack(side='left')

    ctk.CTkOptionMenu(covers, variable=cmode, values=list(modes), command=cover_changed, width=230, height=36,
                      font=font(13), fg_color=FIELD, button_color=GREEN, text_color=INK,
                      corner_radius=12).pack(side='left', padx=(0, 10))
    book_box = ctk.CTkOptionMenu(covers, variable=cbook, values=['1'], width=90, height=36, font=font(13),
                                 fg_color=FIELD, button_color=GREEN, text_color=INK, corner_radius=12)
    pick_box = ctk.CTkFrame(covers, fg_color='transparent')

    def pick_image():
        got = filedialog.askopenfilename(filetypes=[('Ảnh bìa', '*.jpg *.jpeg *.png')])
        if got:
            cimage.set(got)
            picked.configure(text=Path(got).name[:30])

    soft(pick_box, 'Chọn ảnh', pick_image, width=100, height=32).pack(side='left')
    picked = ctk.CTkLabel(pick_box, text='JPG hoặc PNG', font=font(13), text_color=INK)
    picked.pack(side='left', padx=10)
    cover_changed()
    def jstart():
        formats = [k for k, v in jfmt.items() if v.get()]
        mode = modes[cmode.get()]
        if not files or not formats or (mode == 'book' and len(files) < 2):
            return messagebox.showwarning('Votri Valley Books',
                                          'Cần ít nhất 2 file (1 file nếu chỉ thay bìa) và một định dạng.')
        cover = (mode, min(int(cbook.get()), len(files)) - 1 if mode == 'book' else cimage.get())
        args = (list(files), out.get(), name.get(), formats)
        parts = parts_var.get() == TOC
        data['join_parts'] = parts_var.get()
        save_data(data)
        start_job(join_area, lambda progress: ghep.merge(*args, progress=progress, cover=cover, parts=parts), remember)

    join_area = action_area(join, 7, ' Ghép sách', jstart)

    tabs.set('Chuyển sách')
    show('Chuyển sách')

    # tự kiểm tra bản mới ở luồng nền
    found = queue.Queue()
    threading.Thread(target=lambda: found.put(capnhat.newer()), daemon=True).start()

    def offer_update():
        if found.empty():
            return root.after(500, offer_update)
        new = found.get()
        if not new:
            return
        if not capnhat.can_self_update(ocr_sach.APP, new):
            if messagebox.askyesno('Votri Valley Books', f'Đã có bản mới {new["tag"]}. Mở trang tải về?'):
                webbrowser.open(new['page'])
            return
        if messagebox.askyesno('Votri Valley Books',
                               f'Đã có bản mới {new["tag"]}. Cập nhật ngay? App sẽ tự khởi động lại.'):
            install(new)

    def install(new):
        d = dialog('Đang cập nhật', 170)
        d.protocol('WM_DELETE_WINDOW', lambda: None)
        bar = ctk.CTkProgressBar(d, height=16, progress_color=GREEN, fg_color=BG)
        bar.set(0)
        bar.pack(fill='x', padx=24, pady=20)
        q = queue.Queue()

        def work():
            try:
                q.put(('done', capnhat.download(new, lambda v: q.put(('progress', v)))))
            except Exception as ex:
                traceback.print_exc()
                q.put(('error', str(ex)))

        def poll():
            while not q.empty():
                kind, got = q.get()
                if kind == 'progress':
                    bar.set(got)
                    continue
                if kind == 'error':
                    d.destroy()
                    return messagebox.showerror('Votri Valley Books', f'Không cập nhật được: {got}')
                if str(scan_area[2].cget('state')) == 'disabled' or str(join_area[2].cget('state')) == 'disabled':
                    d.destroy()
                    return messagebox.showinfo('Votri Valley Books',
                                               'Đang xử lý sách. Hãy mở lại app sau để cập nhật.')
                capnhat.apply(got, ocr_sach.APP, os.getpid())
                return root.destroy()
            root.after(200, poll)

        threading.Thread(target=work, daemon=True).start()
        poll()

    offer_update()
    root.after(600, show_news)
    root.mainloop()
    return bool(restart)
