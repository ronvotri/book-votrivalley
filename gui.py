"""Giao diện của OCR Sách (customtkinter)."""
import os, queue, threading, traceback
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
import customtkinter as ctk
import ghep, ocr_sach

ACCENT, ACCENT_HOVER = '#0f9d8a', '#0b7d6e'
CARD = ('#ffffff', '#242a30')
MUTED = ('#5f6b76', '#9aa6b2')


def run():
    ctk.set_appearance_mode('system')
    root = ctk.CTk(fg_color=('#eef1f4', '#171b1f'))
    root.title('OCR Sách')
    root.geometry('720x720')
    root.minsize(660, 700)
    icon = ocr_sach.APP / 'icon.ico'
    if icon.exists():
        root.iconbitmap(str(icon))

    src, out = ctk.StringVar(), ctk.StringVar()
    txt, epub = ctk.BooleanVar(value=True), ctk.BooleanVar(value=True)
    status = ctk.StringVar(value='Chọn sách rồi bấm Bắt đầu.')
    q = queue.Queue()
    font = lambda size=14, weight='normal': ctk.CTkFont('Segoe UI', size, weight)
    root.grid_columnconfigure(0, weight=1)
    root.grid_rowconfigure(1, weight=1)
    tabs = ctk.CTkTabview(root, fg_color='transparent', segmented_button_selected_color=ACCENT,
                          segmented_button_selected_hover_color=ACCENT_HOVER)
    tabs.grid(row=1, column=0, sticky='nsew', padx=8, pady=(0, 8))
    scan, join = tabs.add('Chuyển sách scan'), tabs.add('Ghép file')
    for t in (scan, join):
        t.grid_columnconfigure(0, weight=1)
    scan.grid_rowconfigure(4, weight=1)

    def button(master, text, command, main=False, **kw):
        style = dict(fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color='#ffffff') if main else dict(
            fg_color='transparent', hover_color=('#e3e8ec', '#323a42'), border_width=1,
            border_color=('#c5ced6', '#46515b'), text_color=('#1d2730', '#e6ebef'))
        return ctk.CTkButton(master, text=text, command=command, font=font(14, 'bold' if main else 'normal'),
                             corner_radius=8, **style, **kw)

    def card(row, title, parent=None):
        c = ctk.CTkFrame(parent or scan, fg_color=CARD, corner_radius=14)
        c.grid(row=row, column=0, sticky='ew', padx=24, pady=(0, 12))
        c.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(c, text=title, font=font(15, 'bold')).grid(row=0, column=0, columnspan=3, sticky='w',
                                                                padx=18, pady=(12, 6))
        return c

    head = ctk.CTkFrame(root, fg_color='transparent')
    head.grid(row=0, column=0, sticky='ew', padx=24, pady=(16, 4))
    ctk.CTkLabel(head, text='OCR Sách', font=font(28, 'bold')).pack(anchor='w')
    ctk.CTkLabel(head, text='Chuyển sách scan thành TXT và EPUB, chạy ngay trên máy bạn',
                 font=font(13), text_color=MUTED).pack(anchor='w')

    def set_src(p):
        if p:
            src.set(os.path.normpath(p))
            if not out.get():
                out.set(os.path.normpath(Path(p).parent))

    def path_row(c, row, var):
        ctk.CTkEntry(c, textvariable=var, height=36, font=font(13), state='readonly').grid(
            row=row, column=0, sticky='ew', padx=(18, 8), pady=(0, 14))

    c1 = card(1, '1. Sách scan (EPUB, PDF hoặc thư mục ảnh)')
    path_row(c1, 1, src)
    button(c1, 'Chọn file', lambda: set_src(filedialog.askopenfilename(
        filetypes=[('EPUB hoặc PDF', '*.epub *.pdf')])), width=100, height=36).grid(row=1, column=1, pady=(0, 14))
    button(c1, 'Thư mục ảnh', lambda: set_src(filedialog.askdirectory()), width=110, height=36).grid(
        row=1, column=2, padx=(8, 18), pady=(0, 14))

    def pick_out():
        p = filedialog.askdirectory()
        if p:
            out.set(os.path.normpath(p))

    c2 = card(2, '2. Nơi lưu kết quả')
    path_row(c2, 1, out)
    button(c2, 'Chọn thư mục', pick_out, width=218, height=36).grid(row=1, column=1, columnspan=2,
                                                                    padx=(0, 18), pady=(0, 14))

    c3 = card(3, '3. Định dạng')
    box = ctk.CTkFrame(c3, fg_color='transparent')
    box.grid(row=1, column=0, sticky='w', padx=18, pady=(0, 14))
    for text, var in (('Văn bản (.txt)', txt), ('Sách điện tử (.epub)', epub)):
        ctk.CTkSwitch(box, text=text, variable=var, font=font(), progress_color=ACCENT).pack(side='left', padx=(0, 32))

    foot = ctk.CTkFrame(scan, fg_color='transparent')
    foot.grid(row=4, column=0, sticky='nsew', padx=24, pady=(4, 18))
    foot.grid_columnconfigure(0, weight=1)
    bar = ctk.CTkProgressBar(foot, height=10, progress_color=ACCENT)
    bar.set(0)
    bar.grid(row=0, column=0, columnspan=2, sticky='ew')
    ctk.CTkLabel(foot, textvariable=status, font=font(13), text_color=MUTED).grid(
        row=1, column=0, columnspan=2, pady=(6, 10))

    def work(*args):
        try:
            q.put(('done', ocr_sach.convert(*args, progress=lambda m, p: q.put(('progress', (m, p))))))
        except Exception as ex:
            traceback.print_exc()
            q.put(('error', str(ex)))

    def start():
        if not src.get() or not out.get() or not (txt.get() or epub.get()):
            return messagebox.showwarning('OCR Sách', 'Hãy chọn sách, nơi lưu và ít nhất một định dạng.')
        go.configure(state='disabled', text='Đang xử lý...')
        folder.configure(state='disabled')
        bar.set(0)
        status.set('Đang chuẩn bị...')
        threading.Thread(target=work, args=(src.get(), out.get(), txt.get(), epub.get()), daemon=True).start()

    go = button(foot, 'Bắt đầu', start, main=True, height=46)
    go.grid(row=2, column=0, sticky='ew', padx=(0, 8))
    folder = button(foot, 'Mở thư mục kết quả', lambda: os.startfile(out.get()), height=46, width=180)
    folder.grid(row=2, column=1)
    folder.configure(state='disabled')

    def poll():
        while not q.empty():
            kind, data = q.get()
            if kind == 'progress':
                status.set(data[0])
                if data[1] is not None:
                    bar.set(data[1] / 100)
                continue
            go.configure(state='normal', text='Bắt đầu')
            if kind == 'error':
                status.set('Có lỗi.')
                messagebox.showerror('OCR Sách', data)
            else:
                files, notes = data
                status.set(f'Xong! Đã lưu {len(files)} file.')
                folder.configure(state='normal')
                messagebox.showinfo('OCR Sách', 'Đã lưu:\n' + '\n'.join(p.name for p in files)
                                    + ('\n\nLưu ý:\n' + '\n'.join(notes[:15]) if notes else ''))
        root.after(150, poll)

    # ---------- Thẻ Ghép file ----------
    files, name, jout = [], ctk.StringVar(value='Sách ghép'), ctk.StringVar()
    jfmt = {k: ctk.BooleanVar(value=k == 'epub') for k in ('epub', 'txt', 'pdf')}
    jstatus = ctk.StringVar(value='Thêm các file theo thứ tự muốn ghép.')
    jq = queue.Queue()

    j1 = card(0, 'File cần ghép (EPUB, TXT, PDF), theo thứ tự từ trên xuống', join)
    lb = tk.Listbox(j1, height=8, font=('Segoe UI', 11), activestyle='none', selectmode='extended',
                    borderwidth=0, highlightthickness=1, highlightbackground='#c5ced6', selectbackground=ACCENT)
    lb.grid(row=1, column=0, sticky='ew', padx=(18, 8), pady=(0, 14))

    def refresh(sel=()):
        lb.delete(0, 'end')
        for i, p in enumerate(files, 1):
            lb.insert('end', f'{i}. {p.name}')
        for i in sel:
            lb.selection_set(i)

    def add():
        got = filedialog.askopenfilenames(filetypes=[('Sách', '*.epub *.txt *.pdf')])
        files.extend(Path(p) for p in got)
        if got and not jout.get():
            jout.set(os.path.normpath(Path(got[0]).parent))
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

    side = ctk.CTkFrame(j1, fg_color='transparent')
    side.grid(row=1, column=1, sticky='n', padx=(0, 18))
    for text, cmd in (('Thêm file', add), ('Lên', lambda: move(-1)), ('Xuống', lambda: move(1)), ('Bỏ', remove)):
        button(side, text, cmd, width=100).pack(pady=(0, 6))

    j2 = card(1, 'Tên file ghép và nơi lưu', join)
    ctk.CTkEntry(j2, textvariable=name, height=36).grid(row=1, column=0, columnspan=2, sticky='ew', padx=18,
                                                        pady=(0, 8))
    path_row(j2, 2, jout)
    button(j2, 'Chọn thư mục', lambda: jout.set(os.path.normpath(filedialog.askdirectory() or jout.get() or '.')),
           width=140, height=36).grid(row=2, column=1, padx=(0, 18), pady=(0, 14))

    j3 = card(2, 'Xuất ra (PDF chỉ khi mọi file đều là PDF)', join)
    jbox = ctk.CTkFrame(j3, fg_color='transparent')
    jbox.grid(row=1, column=0, sticky='w', padx=18, pady=(0, 14))
    for k, v in jfmt.items():
        ctk.CTkSwitch(jbox, text=k.upper(), variable=v, progress_color=ACCENT).pack(side='left', padx=(0, 32))

    jbar = ctk.CTkProgressBar(join, height=10, progress_color=ACCENT)
    jbar.set(0)
    jbar.grid(row=3, column=0, sticky='ew', padx=24)
    ctk.CTkLabel(join, textvariable=jstatus, font=font(13), text_color=MUTED).grid(row=4, column=0, pady=4)

    def jwork(*args):
        try:
            jq.put(('done', ghep.merge(*args, progress=lambda m, p: jq.put(('progress', (m, p))))))
        except Exception as ex:
            traceback.print_exc()
            jq.put(('error', str(ex)))

    def jstart():
        formats = [k for k, v in jfmt.items() if v.get()]
        if len(files) < 2 or not jout.get() or not formats:
            return messagebox.showwarning('OCR Sách', 'Cần ít nhất 2 file, nơi lưu và một định dạng.')
        jgo.configure(state='disabled')
        threading.Thread(target=jwork, args=(list(files), jout.get(), name.get(), formats), daemon=True).start()

    jgo = button(join, 'Ghép file', jstart, main=True, height=46)
    jgo.grid(row=5, column=0, sticky='ew', padx=24)

    def jpoll():
        while not jq.empty():
            kind, data = jq.get()
            if kind == 'progress':
                jstatus.set(data[0])
                jbar.set(data[1] / 100)
                continue
            jgo.configure(state='normal')
            if kind == 'error':
                jstatus.set('Có lỗi.')
                messagebox.showerror('OCR Sách', data)
            else:
                messagebox.showinfo('OCR Sách', 'Đã lưu:\n' + '\n'.join(p.name for p in data[0])
                                    + ('\n\nLưu ý:\n' + '\n'.join(data[1]) if data[1] else ''))
        root.after(150, jpoll)

    poll()
    jpoll()
    root.mainloop()
