"""Giao diện VotriValley Comics (cùng phong cách VotriValley Books)."""
import json, os, queue, sys, threading, traceback, webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox
import tkinter as tk
import customtkinter as ctk
from PIL import Image
import capnhat, hub, lienket, ngonngu, truyen
from ngonngu import t

BG, CARD, FIELD, LINE = '#F5E8DA', '#FDF6EC', '#E9EBD5', '#EADCCB'
GREEN, GREEN_HOVER, INK, SOFT = '#2F7A45', '#256338', '#3B2A24', '#F9F0E3'
NAME = 'VotriValley Comics'
ASSETS = Path(getattr(sys, '_MEIPASS', Path(__file__).parent)) / 'assets'
DATA = Path(os.environ.get('APPDATA', Path.home())) / 'VotriComics' / 'data.json'


def picture(name, height):
    im = Image.open(ASSETS / f'{name}.png')
    return ctk.CTkImage(im, size=(round(im.width * height / im.height), height))


def run():
    hub.register('comics')
    while _window():
        pass


def _window():
    """Một cửa sổ; trả về True khi cần mở lại để đổi ngôn ngữ."""
    global ctk, messagebox, filedialog
    if not isinstance(messagebox, ngonngu.Boxes):
        ctk, messagebox, filedialog = ngonngu.widgets(ctk), ngonngu.Boxes(messagebox), ngonngu.Boxes(filedialog)
    ctk.set_appearance_mode('light')
    root = ctk.CTk(fg_color=BG)
    root.title(NAME)
    height = min(860, root.winfo_screenheight() - 90)
    root.geometry(f'940x{round(height / ctk.ScalingTracker.get_window_scaling(root)) if height < 860 else 860}')
    root.minsize(880, 620)
    if (ASSETS / 'icon.ico').exists():
        root.iconbitmap(str(ASSETS / 'icon.ico'))
    try:
        data = json.loads(DATA.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        data = {}

    def save():
        try:
            DATA.parent.mkdir(parents=True, exist_ok=True)
            DATA.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
        except OSError:
            traceback.print_exc()

    ngonngu.LANG[0] = data.get('ui', 'vi')
    restart = []
    font = lambda size=15, weight='normal': ctk.CTkFont('Segoe UI', size, weight)
    items, cover, auto = [], [None], ['']
    downloads = Path.home() / 'Downloads'
    out = ctk.StringVar(value=data.get('outdir') or str(downloads if downloads.exists() else Path.home()))
    title_var = ctk.StringVar()
    preset = ctk.StringVar(value=data.get('preset') if data.get('preset') in truyen.PRESETS else truyen.SHARP)
    formats = {k: ctk.BooleanVar(value=k in data.get('formats', ['cbz'])) for k in ('cbz', 'epub', 'pdf', 'azw3', 'mobi')}
    if data.get('v') != 2:  # bản cũ tự bật trắng đen: tắt lại một lần
        data.update(v=2, gray=False)
    opts = {k: ctk.BooleanVar(value=data.get(k, v)) for k, v in
            (('gray', False), ('crop', False), ('split', False), ('rtl', False), ('webtoon', False))}

    card = ctk.CTkScrollableFrame(root, fg_color=CARD, corner_radius=28)
    card.pack(fill='both', expand=True, padx=24, pady=18)
    card.grid_columnconfigure(0, weight=1)

    def soft(master, text, command, image=None, width=0, height=34):
        return ctk.CTkButton(master, text=text, command=command, image=image, width=width, height=height,
                             font=font(14), corner_radius=12, fg_color=SOFT, hover_color=FIELD,
                             border_width=1, border_color=LINE, text_color=INK)

    def check(master, text, var):
        return ctk.CTkCheckBox(master, text=text, variable=var, font=font(14), text_color=INK, fg_color=GREEN,
                               hover_color=GREEN_HOVER, border_color=GREEN, checkmark_color='white', corner_radius=6)

    def dropdown(master, values, variable=None, command=None, width=360):
        return ctk.CTkOptionMenu(master, values=values, variable=variable, command=command, width=width, height=36,
                                 font=font(14), dropdown_font=font(14), corner_radius=12, fg_color=FIELD,
                                 button_color='#8FA282', button_hover_color='#7C9170', text_color=INK,
                                 dropdown_fg_color=CARD, dropdown_text_color=INK, dropdown_hover_color=FIELD)

    def form(master):
        f = ctk.CTkFrame(master, fg_color='transparent')
        f.grid_columnconfigure(1, weight=1)
        return f

    def label(master, row, text, sticky='w'):
        ctk.CTkLabel(master, text=text, font=font(16, 'bold'), text_color=INK, width=160,
                     anchor='w').grid(row=row, column=0, sticky=sticky, pady=5)

    def cell(master, row):
        f = ctk.CTkFrame(master, fg_color='transparent')
        f.grid(row=row, column=1, sticky='ew', pady=5)
        return f

    def line(master, row):
        ctk.CTkFrame(master, height=2, fg_color=LINE).grid(row=row, column=0, columnspan=2, sticky='ew', pady=8)

    def dialog(text, size):
        d = ctk.CTkToplevel(root, fg_color=CARD)
        d.title(t(text))
        d.geometry(size)
        d.transient(root)
        d.after(150, d.grab_set)
        ctk.CTkLabel(d, text=text, font=font(20, 'bold'), text_color=INK).pack(anchor='w', padx=24, pady=(16, 8))
        return d

    def show_donate():
        d = dialog('💜 Ủng hộ dự án', '600x690')
        ctk.CTkLabel(d, text=lienket.DONATE_TEXT, font=font(13), text_color=INK, wraplength=540).pack(padx=24)
        ctk.CTkLabel(d, text='', image=picture('donate_qr', 370)).pack(pady=10)
        ctk.CTkLabel(d, text=f'{lienket.BANK} · {lienket.OWNER}\n{lienket.ACCOUNT}', font=font(16, 'bold'),
                     text_color=INK).pack()

        def copy():
            root.clipboard_clear()
            root.clipboard_append(lienket.ACCOUNT)
            button.configure(text='Đã chép số tài khoản')

        button = soft(d, 'Chép số tài khoản', copy, width=220)
        button.pack(pady=8)

    NEWS = '• RemoveAD và DownPic đã có app Android'
    NEWS_ID = capnhat.VERSION  # đổi mỗi lần có tin mới

    def show_news():
        # hiện một lần sau mỗi bản cập nhật
        if data.get('seen') == NEWS_ID:
            return
        d = dialog('🆕 Có gì mới', '560x260')
        ctk.CTkLabel(d, text=NEWS, font=font(15), text_color=INK, justify='left').pack(anchor='w', padx=28)

        def close():
            data['seen'] = NEWS_ID
            save()
            d.destroy()

        d.protocol('WM_DELETE_WINDOW', close)
        soft(d, 'Đã hiểu', close, width=140).pack(pady=16)

    def install(new):
        d = dialog('Đang cập nhật', '480x150')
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
                elif kind == 'error':
                    d.destroy()
                    return messagebox.showerror(NAME, f'Không cập nhật được: {got}')
                else:
                    capnhat.apply(got, Path(sys.executable).parent, os.getpid())
                    return root.destroy()
            root.after(150, poll)

        threading.Thread(target=work, daemon=True).start()
        poll()

    # tự kiểm tra bản mới ở luồng nền
    found = queue.Queue()

    def offer_update():
        if found.empty():
            return root.after(500, offer_update)
        new = found.get()
        if not new or go.cget('state') == 'disabled':
            return
        if not capnhat.can_self_update(Path(sys.executable).parent, new):
            if messagebox.askyesno(NAME, f'Đã có bản mới {new["tag"]}. Mở trang tải về?'):
                webbrowser.open(new['page'])
        elif messagebox.askyesno(NAME, f'Đã có bản mới {new["tag"]}. Cập nhật ngay? App sẽ tự khởi động lại.'):
            install(new)

    # ---------- Đầu trang: mèo, tên app, hai tab ----------
    head = ctk.CTkFrame(card, fg_color='transparent')
    head.grid(row=0, column=0, sticky='ew', padx=24, pady=(4, 0))
    ctk.CTkLabel(head, text='', image=picture('logo', 50)).pack(side='left')
    hub.button(head, lambda: hub.show(root, ngonngu.LANG[0] == 'en', 'comics'), 36).pack(side='right', padx=(8, 0), anchor='n')
    soft(head, '💜 Donate', show_donate, width=100).pack(side='right', padx=4, anchor='n')
    soft(head, 'Discord', lambda: webbrowser.open(lienket.DISCORD), width=90).pack(side='right', padx=4, anchor='n')
    def switch():
        if go.cget('state') == 'disabled':  # đang xử lý thì không mở lại
            return
        data['ui'] = 'vi' if ngonngu.LANG[0] == 'en' else 'en'
        save()
        restart.append(True)
        root.destroy()

    soft(head, '🌐 VI' if ngonngu.LANG[0] == 'en' else '🌐 EN', switch, width=70).pack(side='right', padx=4, anchor='n')
    title = ctk.CTkFrame(card, fg_color='transparent')
    title.grid(row=1, column=0, sticky='ew', padx=24)
    ctk.CTkLabel(title, text=NAME, font=font(30, 'bold'), text_color=INK).pack(side='left')
    ctk.CTkLabel(title, text='', image=picture('cat', 84)).pack(side='left', padx=12)
    tabs = ctk.CTkSegmentedButton(title, values=['Chuyển truyện', 'Ghép truyện'], font=font(15), height=36,
                                  corner_radius=12, fg_color='#8FA282', unselected_color='#8FA282',
                                  unselected_hover_color='#7C9170', selected_color=GREEN,
                                  selected_hover_color=GREEN_HOVER, text_color='#FFFFFF')
    tabs.pack(side='right')

    def file_list(master, row, text, types, folder, on_add):
        """Danh sách file có nút thêm, sắp thứ tự, bỏ."""
        label(master, row, text, 'nw')
        pick = cell(master, row)
        pick.grid_columnconfigure(0, weight=1)
        rows, names = [], []
        box = tk.Listbox(pick, height=6, selectmode='extended', activestyle='none', font=('Segoe UI', 10),
                         bg=FIELD, fg=INK, selectbackground=GREEN, selectforeground='white', relief='flat',
                         highlightthickness=0)
        box.grid(row=0, column=0, sticky='nsew')
        scroll = ctk.CTkScrollbar(pick, command=box.yview, height=110)
        scroll.grid(row=0, column=1, sticky='ns')
        box.configure(yscrollcommand=scroll.set)
        # lăn chuột trong danh sách thì không cuộn cả trang
        box.bind('<MouseWheel>', lambda e: (box.yview_scroll(-e.delta // 120 * 2, 'units'), 'break')[1])
        bar = ctk.CTkFrame(pick, fg_color='transparent')
        bar.grid(row=1, column=0, columnspan=2, sticky='w', pady=(8, 0))

        def refresh(selected=()):
            box.delete(0, 'end')
            for name in names:
                box.insert('end', '  ' + name)
            for i in selected:
                box.selection_set(i)
            on_add(rows, None)

        def add(paths):
            if not paths:
                return
            try:
                got = folder[1](paths)
            except Exception as ex:
                return messagebox.showerror(NAME, f'Không đọc được: {ex}')
            if not got:
                return messagebox.showinfo(NAME, 'Không tìm thấy trang truyện nào.')
            rows.extend(r for r, _ in got)
            names.extend(n for _, n in got)
            refresh()
            on_add(rows, paths)

        def move(step):
            chosen = list(box.curselection())
            order = chosen if step < 0 else chosen[::-1]
            if not chosen or order[0] + step < 0 or order[0] + step >= len(rows):
                return
            for i in order:
                for seq in (rows, names):
                    seq[i], seq[i + step] = seq[i + step], seq[i]
            refresh([i + step for i in chosen])

        def remove():
            for i in reversed(box.curselection()):
                del rows[i], names[i]
            refresh()

        def clear():
            rows.clear(), names.clear()
            refresh()

        soft(bar, ' Thêm file', lambda: add(filedialog.askopenfilenames(filetypes=types)),
             picture('file', 18), 105).pack(side='left')
        if folder[0]:
            soft(bar, ' Thêm thư mục', lambda: add([p] if (p := filedialog.askdirectory()) else []),
                 picture('folder', 18), 130).pack(side='left', padx=6)
        soft(bar, 'Lên', lambda: move(-1), width=55).pack(side='left', padx=(10, 3))
        soft(bar, 'Xuống', lambda: move(1), width=65).pack(side='left', padx=3)
        soft(bar, 'Bỏ', remove, width=50).pack(side='left', padx=3)
        soft(bar, 'Xóa hết', clear, width=70).pack(side='left', padx=3)
        return rows

    def name_row(master, row, var):
        label(master, row, 'Tên truyện')
        named = cell(master, row)
        ctk.CTkEntry(named, textvariable=var, height=36, font=font(14), fg_color=FIELD, border_width=0,
                     corner_radius=12, text_color=INK).pack(fill='x')

    def art_picker(master, state, empty):
        text = ctk.CTkLabel(master, text=empty, font=font(13), text_color=INK)

        def choose():
            got = filedialog.askopenfilename(filetypes=[('Ảnh bìa', '*.jpg *.jpeg *.png *.webp')])
            if got:
                state[0] = got
                text.configure(text=Path(got).name[:28])

        def drop():
            state[0] = None
            text.configure(text=empty)

        soft(master, 'Chọn ảnh bìa', choose, width=120).pack(side='left')
        soft(master, 'Bỏ chọn', drop, width=80).pack(side='left', padx=8)
        text.pack(side='left')

    # ---------- Chuyển truyện ----------
    single = form(card)
    cover, auto, roots = [None], [''], []
    JOINED, TOC, SPLIT = 'Đọc liền từ đầu đến cuối', 'Chia phần theo tập (mục lục)', 'Mỗi tập một file riêng'
    SMART = 'Chia tập thông minh'
    saved = lambda key, choices: data[key] if data.get(key) in choices else TOC
    parts_var = ctk.StringVar(value=saved('parts', (JOINED, TOC, SPLIT, SMART)))
    join_parts = ctk.StringVar(value=saved('join_parts', (JOINED, TOC)))
    title_var = ctk.StringVar()

    def list_pages(paths):
        out, bad = [], []
        roots.extend(p for p in paths if Path(p).is_dir())
        for path, member in truyen.collect(paths, bad):
            p = Path(path)
            inner = f'trang {member + 1}' if isinstance(member, int) else member
            inner = t(inner) if isinstance(member, int) else inner
            out.append(((path, member), f'{p.name} › {inner}' if inner else f'{p.parent.name} / {p.name}'))
        if bad:
            messagebox.showwarning(NAME, 'Không mở được, đã bỏ qua:\n' + '\n'.join(bad[:10]))
        return out

    def pages_changed(rows, added):
        total = len({truyen.volume_of(r, roots) for r in rows})
        count.configure(text=(f'{len(rows)} trang' + (f' · {total} tập' if total > 1 else '')) if rows else 'Chưa có trang nào')
        plan_soon()
        # tên tự điền theo nguồn thêm đầu tiên, trừ khi người dùng đã sửa
        if added and title_var.get() == auto[0]:
            first = Path(rows[0][0])
            if Path(added[0]).is_dir():
                auto[0] = Path(added[0]).name
            else:
                auto[0] = first.stem if rows[0][1] is not None else first.parent.name or first.stem
            title_var.set(auto[0])

    count = ctk.CTkLabel(single, text='Chưa có trang nào', font=font(13), text_color=GREEN, anchor='w')
    items = file_list(single, 0, 'Trang truyện', [('Ảnh, PDF, CBZ, EPUB, MOBI', '*.jpg *.jpeg *.png *.webp *.bmp *.gif '
                      '*.tif *.tiff *.pdf *.cbz *.zip *.epub *.mobi')], (True, list_pages), pages_changed)
    count.grid(row=1, column=1, sticky='w')
    dropdown(single, [JOINED, TOC, SPLIT, SMART], parts_var, width=270).grid(row=1, column=1, sticky='e', pady=(4, 0))
    name_row(single, 3, title_var)

    def options():
        return dict(preset=preset.get(), **{k: v.get() for k, v in opts.items()})

    # ---------- Chia tập thông minh: gợi ý số tập mỗi file ----------
    smart = ctk.CTkFrame(single, fg_color=SOFT, corner_radius=12)
    each = ctk.StringVar()
    estimate = dict(books=[], sizes=[], best=1)

    def per_file():
        got = each.get().strip()
        return max(1, min(int(got), max(1, len(estimate['books'])))) if got.isdigit() and int(got) else estimate['best']

    span = lambda a, b: f'{a}-{b}' if b > a else str(a)

    def show_plan(*_):
        books, sizes = estimate['books'], estimate['sizes']
        plan.configure(state='normal')
        plan.delete('1.0', 'end')
        risky = False
        if len(books) > 1:
            for k, (a, b, _) in enumerate(truyen.bundle(books, per_file()), 1):
                size = sum(sizes[a - 1:b])
                risky = risky or size > truyen.RISKY
                plan.insert('end', t(f'Phần {k}: tập {span(a, b)}  ·  khoảng {truyen.human(size)}') + '\n')
        plan.configure(state='disabled')
        warn.configure(text='Phần quá lớn, máy đọc có thể không mở được. Hãy giảm số tập.' if risky else '')

    waiting = [None]

    def plan_soon(*_):
        if waiting[0]:
            root.after_cancel(waiting[0])
        waiting[0] = root.after(150, recount)

    def recount():
        waiting[0] = None
        if parts_var.get() != SMART:
            return smart.grid_forget()
        smart.grid(row=2, column=0, columnspan=2, sticky='ew', pady=6)
        books = truyen.volumes(list(items), roots)
        estimate.update(books=books, sizes=[], best=1)
        if len(books) < 2:
            tip.configure(text='Thêm thư mục có nhiều tập để xem gợi ý chia.')
            return show_plan()
        try:
            root.configure(cursor='watch')
            tip.configure(text='Đang ước dung lượng...')
            root.update_idletasks()
            estimate['sizes'] = truyen.volume_sizes(books, options())
        except Exception as ex:
            traceback.print_exc()
            estimate['books'] = []
            tip.configure(text=str(ex))
            return show_plan()
        finally:
            root.configure(cursor='')
        estimate['best'] = best = truyen.suggest(estimate['sizes'])
        total = truyen.human(sum(estimate['sizes']))
        tip.configure(text=f'{len(books)} tập, khoảng {total}. Gợi ý: {best} tập mỗi file.' if best < len(books)
                      else f'{len(books)} tập, khoảng {total}. Đủ nhỏ để gộp một file.')
        each.set(str(min(best, len(books))))
        show_plan()

    tip = ctk.CTkLabel(smart, text='', font=font(14, 'bold'), text_color=GREEN, anchor='w')
    tip.pack(fill='x', padx=16, pady=(10, 0))
    ctk.CTkLabel(smart, text='Chia nhỏ giúp máy đọc sách mở và lật trang nhanh hơn.', font=font(12),
                 text_color=INK, anchor='w').pack(fill='x', padx=16)
    pick = ctk.CTkFrame(smart, fg_color='transparent')
    pick.pack(fill='x', padx=16, pady=6)
    ctk.CTkLabel(pick, text='Số tập mỗi file', font=font(14), text_color=INK).pack(side='left')
    soft(pick, '−', lambda: each.set(str(max(1, per_file() - 1))), width=36).pack(side='left', padx=(10, 3))
    ctk.CTkEntry(pick, textvariable=each, width=60, height=32, justify='center', font=font(14), fg_color=FIELD,
                 border_width=0, corner_radius=10, text_color=INK).pack(side='left')
    soft(pick, '+', lambda: each.set(str(per_file() + 1)), width=36).pack(side='left', padx=3)
    soft(pick, 'Dùng gợi ý', lambda: each.set(str(estimate['best'])), width=110).pack(side='left', padx=10)
    plan = ctk.CTkTextbox(smart, height=110, font=font(13), fg_color=FIELD, text_color=INK, corner_radius=10)
    plan.pack(fill='x', padx=16)
    warn = ctk.CTkLabel(smart, text='', font=font(12), text_color='#B03A2E', anchor='w')
    warn.pack(fill='x', padx=16, pady=(0, 6))
    each.trace_add('write', show_plan)
    parts_var.trace_add('write', plan_soon)

    def preview():
        if not items:
            return messagebox.showinfo(NAME, 'Thêm ảnh trước đã.')
        try:
            root.configure(cursor='watch')
            root.update()
            old, new, before, after = truyen.estimate(items, options())
        except Exception as ex:
            traceback.print_exc()
            return messagebox.showerror(NAME, str(ex))
        finally:
            root.configure(cursor='')
        d = dialog('Xem thử', f'760x{min(820, root.winfo_screenheight() - 100)}')
        ctk.CTkLabel(d, text=f'Ảnh gốc {truyen.human(before)} → sau khi nén khoảng {truyen.human(after)} (ước tính)',
                     font=font(14), text_color=GREEN).pack()
        if after > before * .85:
            ctk.CTkLabel(d, text='Ảnh gốc đã được nén sẵn nên khó nhẹ thêm mà vẫn giữ chữ rõ.',
                         font=font(13), text_color=INK).pack()
        row = ctk.CTkScrollableFrame(d, fg_color='transparent')
        row.pack(fill='both', expand=True, padx=12, pady=8)
        row.grid_columnconfigure((0, 1), weight=1)
        for i, (text, im) in enumerate((('Trước', old), ('Sau', new))):
            shown = im.copy()
            shown.thumbnail((320, 440), Image.LANCZOS)
            ctk.CTkLabel(row, text=text, font=font(14, 'bold'), text_color=INK).grid(row=0, column=i)
            ctk.CTkLabel(row, text='', image=ctk.CTkImage(shown, size=shown.size)).grid(row=1, column=i, padx=8)
            # cùng một đoạn giữa trang, phóng to để so độ rõ của chữ
            big = max(old.width, new.width) * 2
            zoom = im.resize((big, round(im.height * big / im.width)), Image.BICUBIC)
            x, y = zoom.width // 4, zoom.height // 5
            part = zoom.crop((x, y, x + 640, y + 440))
            ctk.CTkLabel(row, text='', image=ctk.CTkImage(part, size=(320, 220))).grid(row=2, column=i, padx=8, pady=8)

    hints = {truyen.SHARP: 'Giữ nguyên ảnh gốc, chỉ thu lại ảnh quá lớn.',
             truyen.SMALL: 'Thu ảnh cho vừa màn 7 inch. Chỉ nhẹ đi khi ảnh gốc lớn.'}
    label(single, 4, 'Chất lượng', 'nw')
    device = cell(single, 4)
    def picked(value):
        hint.configure(text=hints[value])
        plan_soon()

    dropdown(device, list(truyen.PRESETS), preset, picked).grid(row=0, column=0, sticky='w')
    soft(device, 'Xem thử', preview, width=90).grid(row=0, column=1, padx=12)
    hint = ctk.CTkLabel(device, text='', font=font(12), text_color=GREEN)
    hint.grid(row=1, column=0, columnspan=2, sticky='w')

    more = ctk.CTkFrame(single, fg_color=SOFT, corner_radius=12)
    shown = [False]

    def toggle():
        shown[0] = not shown[0]
        if shown[0]:
            more.grid(row=6, column=0, columnspan=2, sticky='ew', pady=(6, 0))
        else:
            more.grid_forget()
        expand.configure(text=('▾' if shown[0] else '▸') + '  Tùy chỉnh thêm')

    expand = ctk.CTkButton(single, text='▸  Tùy chỉnh thêm', command=toggle, width=10, fg_color='transparent',
                           hover_color=FIELD, text_color=GREEN, font=font(15, 'bold'))
    expand.grid(row=5, column=0, sticky='w')
    for i, (key, text) in enumerate((('gray', 'Chuyển trắng đen'), ('crop', 'Cắt viền trắng'),
                                     ('split', 'Tách trang đôi'), ('rtl', 'Đọc phải → trái (manga)'),
                                     ('webtoon', 'Cắt trang dài (webtoon)'))):
        check(more, text, opts[key]).grid(row=i // 3, column=i % 3, sticky='w', padx=16, pady=8)
    art = ctk.CTkFrame(more, fg_color='transparent')
    art.grid(row=3, column=0, columnspan=3, sticky='w', padx=16, pady=(4, 10))
    art_picker(art, cover, 'Bìa: trang đầu')
    picked(preset.get())

    # ---------- Ghép truyện ----------
    join = form(card)
    new_art, join_auto = [None], ['']
    join_title = ctk.StringVar()
    join_rtl = ctk.BooleanVar(value=data.get('rtl', False))
    cover_mode = ctk.StringVar(value=truyen.KEEP_VOLUME)
    volume = ctk.StringVar(value='Tập 1')

    def list_books(paths):
        out = []
        for p in map(Path, paths):
            if p.suffix.lower() not in truyen.ARCHIVES + ('.pdf', '.epub', '.mobi'):
                raise ValueError(f'{p.name}: chỉ ghép được CBZ, ZIP, PDF, EPUB, MOBI.')
            out.append((str(p), p.name))
        return out

    which_box = []

    def books_changed(rows, added):
        choices = [f'Tập {i + 1}' for i in range(max(1, len(rows)))]
        if which_box:
            which_box[0].configure(values=choices)
        if volume.get() not in choices:
            volume.set(choices[0])
        if join_title.get() == join_auto[0]:
            join_auto[0] = t(f'{Path(rows[0]).stem} (ghép)') if rows else ''
            join_title.set(join_auto[0])

    books = file_list(join, 0, 'Các tập cần ghép', [('CBZ, ZIP, PDF, EPUB, MOBI', '*.cbz *.zip *.pdf *.epub *.mobi')],
                      (False, list_books), books_changed)
    name_row(join, 1, join_title)
    label(join, 2, 'Bìa', 'nw')
    covers = cell(join, 2)
    top = ctk.CTkFrame(covers, fg_color='transparent')
    top.pack(anchor='w')
    art_line = ctk.CTkFrame(covers, fg_color='transparent')
    art_picker(art_line, new_art, 'Chưa chọn ảnh')

    def cover_changed(value):
        which.pack_forget()
        art_line.pack_forget()
        if value == truyen.KEEP_VOLUME:
            which.pack(side='left', padx=8)
        else:
            art_line.pack(anchor='w', pady=(8, 0))

    dropdown(top, [truyen.KEEP_VOLUME, truyen.NEW_COVER, truyen.REPLACE], cover_mode, cover_changed,
             280).pack(side='left')
    which = dropdown(top, ['Tập 1'], volume, width=110)
    which_box.append(which)
    cover_changed(truyen.KEEP_VOLUME)
    order = cell(join, 3)
    dropdown(order, [JOINED, TOC], join_parts, width=280).pack(side='left')
    check(order, 'Đọc phải → trái (manga)', join_rtl).pack(side='left', padx=16)
    ctk.CTkLabel(join, text='Ghép giữ nguyên ảnh trang. Muốn nén thêm, đưa file đã ghép qua tab Chuyển truyện.',
                 font=font(12), text_color=GREEN).grid(row=4, column=1, sticky='w')

    pages = {'Chuyển truyện': single, 'Ghép truyện': join}

    def show(name):
        for f in pages.values():
            f.grid_forget()
        pages[name].grid(row=2, column=0, sticky='ew', padx=24, pady=(8, 0))
        go.configure(text='▶  Tạo truyện' if name == 'Chuyển truyện' else '▶  Ghép truyện')

    # ---------- Phần chung ----------
    bottom = form(card)
    bottom.grid(row=3, column=0, sticky='ew', padx=24)
    line(bottom, 0)
    label(bottom, 1, 'Định dạng đầu ra')
    kinds = cell(bottom, 1)
    for key, text in (('cbz', 'CBZ'), ('epub', 'EPUB'), ('pdf', 'PDF'), ('azw3', 'AZW3 (Kindle)'), ('mobi', 'MOBI')):
        check(kinds, text, formats[key]).pack(side='left', padx=(0, 16))
    label(bottom, 2, 'Nơi lưu kết quả')
    where = cell(bottom, 2)
    where.grid_columnconfigure(0, weight=1)
    ctk.CTkLabel(where, textvariable=out, anchor='w', font=font(13), text_color=INK, fg_color=FIELD,
                 corner_radius=12, height=36, wraplength=420).grid(row=0, column=0, sticky='ew')

    def choose_out():
        p = filedialog.askdirectory(initialdir=out.get())
        if p:
            out.set(os.path.normpath(p))

    soft(where, 'Đổi thư mục', choose_out, width=110).grid(row=0, column=1, padx=(10, 0))
    line(bottom, 3)
    status = ctk.CTkLabel(bottom, text='Sẵn sàng', font=font(14, 'bold'), text_color=INK, width=160, anchor='w',
                          wraplength=155, justify='left')
    status.grid(row=4, column=0, sticky='w')
    bar = ctk.CTkProgressBar(bottom, height=14, progress_color=BG, fg_color=BG, border_width=1, border_color=LINE)
    bar.set(0)
    bar.grid(row=4, column=1, sticky='ew')
    foot = ctk.CTkFrame(bottom, fg_color='transparent')
    foot.grid(row=5, column=0, columnspan=2, pady=(14, 10))

    def progress(value):
        bar.configure(progress_color=GREEN if value else BG)
        bar.set(value)

    def get_calibre():
        """Máy chưa có Calibre: hỏi, cài, rồi tự chạy tiếp."""
        if not messagebox.askyesno(NAME, 'AZW3 / MOBI cần Calibre (phần mềm miễn phí).\n'
                                   'Cài ngay bây giờ? Mất vài phút, cần có mạng, Windows có thể hỏi xác nhận.'):
            return
        d = dialog('Đang cài Calibre', '480x170')
        d.protocol('WM_DELETE_WINDOW', lambda: None)
        ctk.CTkLabel(d, text='Đang tải và cài Calibre, đừng đóng app...', font=font(14)).pack(pady=(24, 10))
        bar = ctk.CTkProgressBar(d, height=16, mode='indeterminate', progress_color=GREEN, fg_color=BG)
        bar.pack(fill='x', padx=24)
        bar.start()
        go.configure(state='disabled')
        done = queue.Queue()

        def poll():
            if done.empty():
                return root.after(300, poll)
            d.destroy()
            go.configure(state='normal')
            if done.get():
                return start()
            if messagebox.askyesno(NAME, 'Chưa cài được Calibre. Mở trang tải về để tự cài?'):
                webbrowser.open(truyen.CALIBRE_PAGE)

        threading.Thread(target=lambda: done.put(truyen.install_calibre()), daemon=True).start()
        poll()

    def start():
        kinds = [k for k, v in formats.items() if v.get()]
        if ('azw3' in kinds or 'mobi' in kinds) and not truyen.calibre_path():
            return get_calibre()
        data.update(parts=parts_var.get(), join_parts=join_parts.get())
        data.update(outdir=out.get(), preset=preset.get(), formats=kinds, **{k: v.get() for k, v in opts.items()})
        save()
        q = queue.Queue()
        report = lambda m, p: q.put(('progress', (m, p)))
        folder = out.get()
        # lấy hết giá trị trên giao diện trước khi sang luồng nền
        if tabs.get() == 'Chuyển truyện':
            pages_now, name, o, art_now = list(items), title_var.get(), options(), cover[0]
            mode = parts_var.get()
            books_now = truyen.volumes(pages_now, roots) if mode == SPLIT else [('', pages_now)]
            if mode == SMART:
                found_books = truyen.volumes(pages_now, roots)
                bundles = truyen.bundle(found_books, per_file() if len(estimate['books']) > 1 else max(1, len(found_books)))
                if len(bundles) > 1:
                    books_now = [(t(f'Phần {k} (tập {span(a, b)})'), part) for k, (a, b, part) in enumerate(bundles, 1)]

            def job():
                results, before, total, bad = [], 0, 0, []
                for n, (volume_name, part) in enumerate(books_now):
                    step = lambda m, p, n=n: report(f'{volume_name} {m}'.strip(), (n * 100 + p) / len(books_now))
                    made, size, count_pages = truyen.convert(
                        part, folder, f'{name} - {volume_name}' if volume_name else name, kinds, o, art_now, step, bad,
                        [truyen.volume_of(p, roots) for p in part] if mode in (TOC, SMART) else None)
                    results += made
                    before += size
                    total += count_pages
                books_text = f'{len(books_now)} {"phần" if mode == SMART else "tập"}, ' if len(books_now) > 1 else ''
                return results, f'{books_text}{total} trang. Ảnh gốc: {truyen.human(before)}', bad
        else:
            index = int(volume.get().split()[-1]) - 1
            args = (list(books), folder, join_title.get(), kinds, cover_mode.get(), index, new_art[0],
                    join_rtl.get(), report)
            toc = join_parts.get() == TOC

            def job():
                bad = []
                results, total = truyen.merge(*args, bad, toc)
                return results, f'Đã ghép {len(args[0])} tập, {total} trang.', bad

        def work():
            try:
                q.put(('done', job()))
            except Exception as ex:
                traceback.print_exc()
                q.put(('error', str(ex)))

        def poll():
            while not q.empty():
                kind, got = q.get()
                if kind == 'progress':
                    status.configure(text=got[0])
                    progress(got[1] / 100)
                    continue
                go.configure(state='normal')
                if kind == 'error':
                    status.configure(text='Có lỗi')
                    return messagebox.showerror(NAME, got)
                results, summary, bad = got
                status.configure(text='Xong rồi!')
                progress(1)
                sizes = '\n'.join(f'{p.name}  ({truyen.human(p.stat().st_size)})' for p in results)
                if len(results) > 12:
                    sizes = '\n'.join(sizes.split('\n')[:12]) + f'\n... và {len(results) - 12} file nữa'
                if bad:
                    summary += f'\n\nBỏ qua {len(bad)} ảnh hỏng:\n' + '\n'.join(bad[:8])
                return messagebox.showinfo(NAME, f'{summary}\n\nĐã lưu:\n{sizes}')
            root.after(150, poll)

        go.configure(state='disabled')
        progress(0)
        threading.Thread(target=work, daemon=True).start()
        poll()

    go = ctk.CTkButton(foot, text='▶  Tạo truyện', command=start, width=300, height=50, corner_radius=25,
                       fg_color=GREEN, hover_color=GREEN_HOVER, text_color='white', font=font(18, 'bold'))
    go.pack(side='left', padx=(0, 20))
    soft(foot, 'Mở thư mục kết quả', lambda: Path(out.get()).is_dir() and os.startfile(out.get()),
         width=170).pack(side='left')
    tabs.configure(command=show)
    tabs.set('Chuyển truyện')
    show('Chuyển truyện')
    root.after(600, show_news)
    threading.Thread(target=lambda: found.put(capnhat.newer()), daemon=True).start()
    root.after(1500, offer_update)
    root.mainloop()
    return bool(restart)
