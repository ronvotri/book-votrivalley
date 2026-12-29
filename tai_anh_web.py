"""Tải tất cả ảnh trong một (hoặc nhiều) trang web.

- Mở trang bằng Chrome/Edge có sẵn (chạy ngầm) nên lấy được cả ảnh nạp bằng JavaScript.
- PDF nhúng trong trang (Google Drive hoặc link .pdf) được tách thành từng trang ảnh.

Giao diện:   python tai_anh_web.py
Dòng lệnh:   python tai_anh_web.py --cli URL [URL...] [--out THƯ_MỤC] [--min 200] [--scan] [--keep-pdf]
"""
import base64
import ctypes
import html
import io
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
import websocket
from PIL import Image

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) TaiAnhWeb/1.0"
IMAGE_EXT = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp", "GIF": ".gif",
             "BMP": ".bmp", "AVIF": ".avif", "TIFF": ".tif", "ICO": ".ico"}

COLLECT_JS = r"""
(() => {
  const images = [], pdfs = [];
  const abs = (u, base) => { try { return new URL(u.trim(), base).href } catch { return null } };
  const add = (list, u, base) => {
    if (!u) return;
    const full = abs(u, base);
    if (full && /^(https?|data|blob):/.test(full) && !list.includes(full)) list.push(full);
  };
  const biggest = set => {
    let best = null, size = -1;
    for (const m of (set || '').matchAll(/(\S+?)(?:\s+([\d.]+)[wx])?\s*(?:,\s+|,?$)/g)) {
      const s = parseFloat(m[2] || '1');
      if (s > size) { size = s; best = m[1]; }
    }
    return best;
  };
  const isImage = u => /\.(jpe?g|png|webp|gif|avif|bmp)$/i.test(u.split(/[?#]/)[0]);
  const LAZY = ['data-src', 'data-lazy-src', 'data-original', 'data-url', 'data-full-url'];
  const addPdf = (u, base) => {
    if (!u) return;
    const full = abs(u, base);
    if (!full) return;
    if (/^https:\/\/(drive|docs)\.google\.com\/(file\/d\/|open\?|uc\?)/.test(full) ||
        /\.pdf$/i.test(full.split(/[?#]/)[0])) add(pdfs, full);
  };
  const walk = doc => {
    const base = doc.baseURI;
    for (const el of doc.querySelectorAll('*')) {
      const tag = el.tagName;
      if (tag === 'IMG') {
        const lazy = LAZY.map(a => el.getAttribute(a)).find(Boolean);
        add(images, biggest(el.getAttribute('data-srcset') || el.getAttribute('srcset'))
                    || lazy || el.currentSrc || el.getAttribute('src'), base);
      } else if (tag === 'A') {
        const h = el.getAttribute('href') || '';
        if (isImage(h)) add(images, h, base);
        addPdf(h, base);
      } else if (tag === 'IFRAME' || tag === 'EMBED' || tag === 'OBJECT') {
        addPdf(el.getAttribute('src') || el.getAttribute('data-src') || el.getAttribute('data'), base);
        try { if (el.contentDocument) walk(el.contentDocument); } catch {}
      }
      const bg = doc.defaultView ? doc.defaultView.getComputedStyle(el).backgroundImage : '';
      if (bg && bg !== 'none')
        for (const m of bg.matchAll(/url\("?(.*?)"?\)/g)) add(images, m[1], base);
    }
  };
  walk(document);
  return { title: document.title, images, pdfs };
})()
"""


class Cancelled(Exception):
    pass


# ---------------------------------------------------------------- trình duyệt

def find_browser():
    roots = [os.environ.get(k) for k in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
    for rel in (r"Google\Chrome\Application\chrome.exe",
                r"Microsoft\Edge\Application\msedge.exe",
                r"BraveSoftware\Brave-Browser\Application\brave.exe"):
        for root in filter(None, roots):
            if (path := Path(root, rel)).exists():
                return str(path)
    raise RuntimeError("Không tìm thấy Chrome, Edge hoặc Brave trên máy.")


class Browser:
    """Điều khiển Chrome/Edge chạy ngầm qua DevTools, với hồ sơ tạm riêng."""

    def __init__(self, check=lambda: None):
        self.check = check
        self.profile = tempfile.mkdtemp(prefix="taianhweb_")
        self.ws = None
        self.msg_id = 0
        self.events = []
        self.proc = subprocess.Popen(
            [find_browser(), "--headless=new", "--remote-debugging-port=0",
             f"--user-data-dir={self.profile}", "--no-first-run", "--mute-audio",
             "--no-default-browser-check", "--window-size=1280,1600", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            self._connect()
        except BaseException:
            self.close()
            raise

    def _connect(self):
        port_file = Path(self.profile, "DevToolsActivePort")
        deadline = time.time() + 20
        while time.time() < deadline:
            self.check()
            try:
                port = port_file.read_text().split()[0]
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                with opener.open(f"http://127.0.0.1:{port}/json", timeout=5) as r:
                    pages = [t for t in json.load(r) if t["type"] == "page"]
                if pages:
                    self.ws = websocket.create_connection(
                        pages[0]["webSocketDebuggerUrl"], suppress_origin=True, timeout=1)
                    self.call("Page.enable")
                    return
            except (OSError, IndexError, ValueError):
                pass
            time.sleep(0.2)
        raise RuntimeError("Không khởi động được trình duyệt chạy ngầm.")

    def _recv(self):
        try:
            return json.loads(self.ws.recv())
        except websocket.WebSocketTimeoutException:
            return None

    def call(self, method, timeout=60, **params):
        self.msg_id += 1
        my_id = self.msg_id
        self.ws.send(json.dumps({"id": my_id, "method": method, "params": params}))
        deadline = time.time() + timeout
        while time.time() < deadline:
            self.check()
            msg = self._recv()
            if msg is None:
                continue
            if msg.get("id") == my_id:
                if "error" in msg:
                    raise RuntimeError(msg["error"].get("message", method))
                return msg["result"]
            if "method" in msg:
                self.events.append(msg["method"])
        raise TimeoutError(f"Trình duyệt không phản hồi ({method}).")

    def js(self, code, timeout=60):
        res = self.call("Runtime.evaluate", timeout, expression=code,
                        returnByValue=True, awaitPromise=True)
        if "exceptionDetails" in res:
            raise RuntimeError("Lỗi JavaScript khi đọc trang.")
        return res["result"].get("value")

    def open(self, url):
        self.events.clear()
        res = self.call("Page.navigate", url=url)
        if res.get("errorText"):
            raise RuntimeError(f"Không mở được trang: {res['errorText']}")
        self.frame = res["frameId"]
        deadline = time.time() + 30
        while "Page.loadEventFired" not in self.events and time.time() < deadline:
            self.check()
            msg = self._recv()
            if msg and "method" in msg:
                self.events.append(msg["method"])
        # Cuộn hết trang để kích hoạt ảnh tải chậm; dừng sau 45 giây với trang cuộn vô tận.
        deadline, still, last = time.time() + 45, 0, None
        while still < 3 and time.time() < deadline:
            state = self.js("(()=>{window.scrollBy(0, innerHeight*0.9);"
                            "return [Math.round(scrollY), document.documentElement.scrollHeight]})()")
            still = still + 1 if state == last else 0
            last = state
            time.sleep(0.35)

    def collect(self):
        return self.js(COLLECT_JS)

    def fetch(self, url):
        """Tải một địa chỉ bằng chính phiên trình duyệt (có cookie của trang)."""
        res = self.call("Network.loadNetworkResource", frameId=self.frame, url=url,
                        options={"disableCache": False, "includeCredentials": True})["resource"]
        if not res.get("success"):
            raise RuntimeError(f"HTTP {res.get('httpStatusCode') or res.get('netErrorName')}")
        handle, data = res["stream"], bytearray()
        try:
            while True:
                part = self.call("IO.read", handle=handle, size=1 << 20)
                data += (base64.b64decode(part["data"]) if part.get("base64Encoded")
                         else part["data"].encode())
                if part["eof"]:
                    return bytes(data)
        finally:
            self.call("IO.close", handle=handle)

    def fetch_blob(self, url):
        data = self.js("fetch(%s).then(r=>r.blob()).then(b=>new Promise(ok=>{"
                       "const f=new FileReader();f.onload=()=>ok(f.result);f.readAsDataURL(b)}))"
                       % json.dumps(url))
        return read_data_url(data)

    def close(self):
        try:
            if self.ws:
                self.ws.send(json.dumps({"id": 0, "method": "Browser.close"}))
                self.proc.wait(5)
        except Exception:
            pass
        if self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait()
        for _ in range(10):
            shutil.rmtree(self.profile, ignore_errors=True)
            if not os.path.exists(self.profile):
                break
            time.sleep(0.3)


# ---------------------------------------------------------------- tải file

def read_data_url(url):
    head, _, body = url.partition(",")
    raw = urllib.parse.unquote_to_bytes(body)
    return base64.b64decode(raw) if ";base64" in head else raw


def http_open(url, referer=None):
    headers = {"User-Agent": USER_AGENT}
    if referer:
        headers["Referer"] = referer
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30)


def fetch_image(browser, url, page_url):
    if url.startswith("data:"):
        return read_data_url(url)
    if url.startswith("blob:"):
        return browser.fetch_blob(url)
    try:
        return browser.fetch(url)
    except (RuntimeError, TimeoutError):
        with http_open(url, page_url) as r:  # một số máy chủ ảnh đòi Referer
            return r.read()


def drive_id(url):
    if not re.match(r"https://(drive|docs)\.google\.com/", url):
        return None
    m = re.search(r"/file/d/([\w-]+)", url) or re.search(r"[?&]id=([\w-]+)", url)
    return m and m.group(1)


def pdf_key(url):
    return drive_id(url) or url


def open_pdf(url, page_url):
    """Trả về (phản hồi HTTP, tên file)."""
    fid = drive_id(url)
    if not fid:
        return http_open(url, page_url), urllib.parse.unquote(url.split("?")[0].rsplit("/", 1)[-1])
    r = http_open(f"https://drive.google.com/uc?export=download&id={fid}")
    if "text/html" in r.headers.get("Content-Type", ""):
        # File lớn: Google hiện trang xác nhận kèm một form tải xuống.
        page = r.read().decode("utf-8", "replace")
        r.close()
        action = re.search(r'<form[^>]+action="(https://drive\.usercontent\.google\.com/[^"]+)"', page)
        if not action:
            raise RuntimeError("Google Drive không cho tải file này "
                               "(chủ file chặn tải, hoặc đã quá lượt tải trong ngày).")
        fields = dict(re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)"', page))
        r = http_open(html.unescape(action.group(1)) + "?" + urllib.parse.urlencode(fields))
    name = r.headers.get_filename() or f"{fid}.pdf"
    try:
        name = name.encode("latin-1").decode("utf-8")
    except UnicodeError:
        pass
    return r, name


def safe_name(name, fallback="trang-web"):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", name).strip(" ._")[:90].strip(" .")
    if re.fullmatch(r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?", name):
        name = "_" + name
    return name or fallback


def folder_for(out, url):
    parts = urllib.parse.urlsplit(url)
    segs = [urllib.parse.unquote(s) for s in parts.path.split("/") if s][-2:]
    folder = Path(out, *(safe_name(s) for s in segs or [parts.hostname]))
    if parts.query:
        folder = folder.with_name(safe_name(folder.name + "_" + parts.query))
    return folder


# ---------------------------------------------------------------- tách PDF

def embedded_jpeg(page):
    """Trang chỉ gồm đúng một ảnh JPEG đặt thẳng thì lấy nguyên bản, không nén lại."""
    objs = list(page.get_objects(max_depth=1))
    if len(objs) != 1 or objs[0].type != pdfium_c.FPDF_PAGEOBJ_IMAGE or page.get_rotation():
        return None
    img = objs[0]
    m = img.get_matrix()
    if m.b or m.c or m.a <= 0 or m.d <= 0 or img.get_filters() != ["DCTDecode"]:
        return None
    if m.a < page.get_width() * 0.98 or m.d < page.get_height() * 0.98:
        return None
    data = bytes(img.get_data(decode_simple=False))
    with Image.open(io.BytesIO(data)) as im:
        return data if im.format == "JPEG" and im.mode in ("RGB", "L") else None


def render_scale(page):
    """Tỉ lệ dựng trang bằng đúng độ phân giải ảnh gốc bên trong."""
    best = 2.0
    for obj in page.get_objects(filter=[pdfium_c.FPDF_PAGEOBJ_IMAGE], max_depth=3):
        m = obj.get_matrix()
        shown = max((m.a ** 2 + m.b ** 2) ** 0.5, 1)
        if shown > page.get_width() * 0.4:
            best = max(best, obj.get_px_size()[0] / shown)
    return min(best, 6000 / max(page.get_size()))


def pdf_to_images(pdf_path, folder, check, progress):
    folder.mkdir(parents=True, exist_ok=True)
    pdf = pdfium.PdfDocument(pdf_path)
    try:
        total = len(pdf)
        width = max(3, len(str(total)))
        for i in range(total):
            check()
            page = pdf[i]
            target = folder / f"{i + 1:0{width}d}.jpg"
            data = None
            try:
                data = embedded_jpeg(page)
            except Exception:
                pass  # ảnh lạ: dựng cả trang
            if data:
                target.write_bytes(data)
            else:
                bitmap = page.render(scale=render_scale(page))
                bitmap.to_pil().convert("RGB").save(target, quality=93)
                bitmap.close()
            page.close()
            progress(i + 1, total)
        return total
    finally:
        pdf.close()


# ---------------------------------------------------------------- công việc

class Job:
    def __init__(self, log=print, progress=lambda done, total: None):
        self.log, self.progress = log, progress
        self.stop = threading.Event()

    def check(self):
        if self.stop.is_set():
            raise Cancelled

    def run(self, urls, out, min_px=200, keep_pdf=False, scan_only=False):
        """Trả về (số ảnh đã lưu, số lỗi)."""
        saved = errors = 0
        self.log("Đang mở trình duyệt chạy ngầm…")
        browser = Browser(self.check)
        try:
            for n, url in enumerate(urls, 1):
                self.check()
                self.log(f"\n[{n}/{len(urls)}] {url}")
                try:
                    s, e = self._page(browser, url, out, min_px, keep_pdf, scan_only)
                    saved, errors = saved + s, errors + e
                except Cancelled:
                    raise
                except Exception as ex:
                    errors += 1
                    self.log(f"  LỖI: {ex}")
        finally:
            browser.close()
        return saved, errors

    def _page(self, browser, url, out, min_px, keep_pdf, scan_only):
        browser.open(url)
        found = browser.collect()
        pdfs = list({pdf_key(u): u for u in found["pdfs"]}.values())
        images = found["images"]
        self.log(f"  Tìm thấy {len(images)} ảnh, {len(pdfs)} file PDF nhúng.")
        if scan_only:
            for u in images + pdfs:
                self.log("   " + u[:160])
            return 0, 0
        folder = folder_for(out, url)
        saved, errors = self._images(browser, images, url, folder, min_px)
        for u in pdfs:
            try:
                saved += self._pdf(u, url, folder, keep_pdf)
            except Cancelled:
                raise
            except Exception as ex:
                errors += 1
                self.log(f"  LỖI PDF: {ex}")
        if saved:
            self.log(f"  Đã lưu vào {folder}")
        return saved, errors

    def _images(self, browser, images, page_url, folder, min_px):
        saved = small = errors = 0
        for i, u in enumerate(images, 1):
            self.check()
            self.progress(i, len(images))
            try:
                data = fetch_image(browser, u, page_url)
                if b"<svg" in data[:2000].lower():
                    ext, size = ".svg", 0
                else:
                    with Image.open(io.BytesIO(data)) as im:
                        ext, size = IMAGE_EXT.get(im.format, ".img"), min(im.size)
                if size < min_px:
                    small += 1
                    continue
                folder.mkdir(parents=True, exist_ok=True)
                saved += 1
                (folder / f"{saved:03d}{ext}").write_bytes(data)
            except Cancelled:
                raise
            except Exception as ex:
                errors += 1
                self.log(f"  Không tải được {u[:100]} ({ex})")
        self.log(f"  Ảnh: lưu {saved}, bỏ qua {small} ảnh nhỏ, lỗi {errors}.")
        return saved, errors

    def _pdf(self, url, page_url, folder, keep_pdf):
        self.check()
        response, name = open_pdf(url, page_url)
        folder.mkdir(parents=True, exist_ok=True)
        stem = safe_name(re.sub(r"(?i)\.pdf$", "", name), "pdf")
        part = folder / f"{stem}.pdf.part"
        try:
            with response as r, open(part, "wb") as f:
                total = int(r.headers.get("Content-Length") or 0)
                self.log(f"  Đang tải PDF “{name}” ({total / 1e6:.0f} MB)…")
                done = 0
                while chunk := r.read(1 << 18):
                    self.check()
                    f.write(chunk)
                    done += len(chunk)
                    self.progress(done, total)
            if total and done != total:
                raise RuntimeError("Kết nối đứt giữa chừng, file PDF chưa đủ.")
            with open(part, "rb") as f:
                if b"%PDF" not in f.read(1024):
                    raise RuntimeError("File nhúng không phải PDF.")
            self.log("  Đang tách PDF thành ảnh…")
            count = pdf_to_images(part, folder / stem, self.check, self.progress)
            if keep_pdf:
                os.replace(part, folder / f"{stem}.pdf")
            self.log(f"  PDF: lưu {count} trang ảnh.")
            return count
        finally:
            part.unlink(missing_ok=True)


def parse_urls(text):
    urls = []
    for line in text.split():
        if not re.match(r"(?i)https?://", line):
            line = "https://" + line
        if urllib.parse.urlsplit(line).hostname and line not in urls:
            urls.append(line)
    return urls


# ---------------------------------------------------------------- giao diện

def run_gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox
    import customtkinter as ctk

    ctk.set_appearance_mode("system")
    root = ctk.CTk()
    root.title("Tải ảnh từ trang web")
    root.geometry("760x620")
    root.minsize(600, 520)
    root.grid_columnconfigure(0, weight=1)
    root.grid_rowconfigure(5, weight=1)
    pad = {"padx": 16, "sticky": "ew"}
    events = queue.Queue()
    state = {"job": None, "closing": False}

    ctk.CTkLabel(root, text="Địa chỉ trang web (mỗi dòng một địa chỉ)", anchor="w").grid(
        row=0, column=0, pady=(14, 4), **pad)
    url_box = ctk.CTkTextbox(root, height=110, wrap="none", border_width=1)
    url_box.grid(row=1, column=0, **pad)

    row = ctk.CTkFrame(root, fg_color="transparent")
    row.grid(row=2, column=0, pady=10, **pad)
    row.grid_columnconfigure(1, weight=1)
    out_var = tk.StringVar(value=str(Path.home() / "Pictures" / "TaiAnhWeb"))
    ctk.CTkLabel(row, text="Lưu vào").grid(row=0, column=0, padx=(0, 8))
    ctk.CTkEntry(row, textvariable=out_var).grid(row=0, column=1, sticky="ew")

    def choose():
        if d := filedialog.askdirectory(initialdir=out_var.get()):
            out_var.set(os.path.normpath(d))

    def open_folder():
        try:
            Path(out_var.get()).mkdir(parents=True, exist_ok=True)
            os.startfile(out_var.get())
        except OSError as ex:
            messagebox.showerror("Không mở được thư mục", str(ex))

    ctk.CTkButton(row, text="Chọn…", width=70, command=choose).grid(row=0, column=2, padx=(8, 0))
    ctk.CTkButton(row, text="Mở thư mục", width=100, command=open_folder).grid(row=0, column=3, padx=(8, 0))

    opts = ctk.CTkFrame(root, fg_color="transparent")
    opts.grid(row=3, column=0, **pad)
    min_var, keep_var = tk.StringVar(value="200"), tk.BooleanVar(value=False)
    ctk.CTkLabel(opts, text="Bỏ qua ảnh nhỏ hơn").pack(side="left")
    ctk.CTkEntry(opts, textvariable=min_var, width=60).pack(side="left", padx=6)
    ctk.CTkLabel(opts, text="px").pack(side="left")
    ctk.CTkCheckBox(opts, text="Giữ lại file PDF gốc", variable=keep_var).pack(side="left", padx=24)

    bar_row = ctk.CTkFrame(root, fg_color="transparent")
    bar_row.grid(row=4, column=0, pady=12, **pad)
    bar_row.grid_columnconfigure(2, weight=1)
    start_btn = ctk.CTkButton(bar_row, text="Tải ảnh", width=110)
    stop_btn = ctk.CTkButton(bar_row, text="Dừng", width=80, state="disabled")
    start_btn.grid(row=0, column=0)
    stop_btn.grid(row=0, column=1, padx=8)
    bar = ctk.CTkProgressBar(bar_row)
    bar.set(0)
    bar.grid(row=0, column=2, sticky="ew")

    log_box = ctk.CTkTextbox(root, state="disabled", wrap="word", border_width=1)
    log_box.grid(row=5, column=0, padx=16, pady=(0, 16), sticky="nsew")

    def log(text):
        log_box.configure(state="normal")
        log_box.insert("end", text + "\n")
        log_box.see("end")
        log_box.configure(state="disabled")

    def start():
        urls = parse_urls(url_box.get("1.0", "end"))
        if not urls:
            messagebox.showwarning("Thiếu địa chỉ", "Hãy dán ít nhất một địa chỉ trang web.")
            return
        if not min_var.get().strip().isdigit():
            messagebox.showwarning("Sai kích thước", "Kích thước ảnh tối thiểu phải là một số.")
            return
        if not out_var.get().strip():
            messagebox.showwarning("Thiếu thư mục", "Hãy chọn thư mục lưu ảnh.")
            return
        job = Job(lambda t: events.put(("log", t)), lambda d, t: events.put(("bar", d / t if t else 0)))
        args = (urls, out_var.get().strip(), int(min_var.get()), keep_var.get())

        def work():
            try:
                saved, errors = job.run(*args)
                events.put(("log", f"\nXong: {saved} ảnh, {errors} lỗi."))
            except Cancelled:
                events.put(("log", "\nĐã dừng. Ảnh đã tải xong vẫn được giữ lại."))
            except Exception as ex:
                events.put(("log", f"\nLỖI: {ex}"))
            events.put(("end", None))

        state["job"] = job
        start_btn.configure(state="disabled")
        stop_btn.configure(state="normal")
        bar.set(0)
        threading.Thread(target=work, daemon=True).start()

    def stop():
        if state["job"]:
            state["job"].stop.set()
            stop_btn.configure(state="disabled")

    def pump():
        level = None
        try:
            while True:
                kind, value = events.get_nowait()
                if kind == "log":
                    log(value)
                elif kind == "bar":
                    level = value
                else:
                    state["job"] = None
                    start_btn.configure(state="normal")
                    stop_btn.configure(state="disabled")
        except queue.Empty:
            pass
        if level is not None:
            bar.set(level)
        if state["closing"] and not state["job"]:
            root.destroy()
        else:
            root.after(100, pump)

    def close():
        # Chờ công việc dừng hẳn để trình duyệt ngầm và file tạm được dọn sạch.
        state["closing"] = True
        stop()

    start_btn.configure(command=start)
    stop_btn.configure(command=stop)
    root.protocol("WM_DELETE_WINDOW", close)
    pump()
    root.mainloop()


def run_cli(argv):
    import argparse
    for s in filter(None, (sys.stdout, sys.stderr)):  # bản .exe không có console
        s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("urls", nargs="+")
    ap.add_argument("--out", default="anh")
    ap.add_argument("--min", type=int, default=200)
    ap.add_argument("--scan", action="store_true", help="chỉ liệt kê, không tải")
    ap.add_argument("--keep-pdf", action="store_true")
    a = ap.parse_args(argv)
    saved, errors = Job().run(parse_urls(" ".join(a.urls)), a.out, a.min, a.keep_pdf, a.scan)
    print(f"\nXong: {saved} ảnh, {errors} lỗi.")
    return 1 if errors else 0


if __name__ == "__main__":
    if "--cli" in sys.argv:
        sys.argv.remove("--cli")
        sys.exit(run_cli(sys.argv[1:]))
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    run_gui()
