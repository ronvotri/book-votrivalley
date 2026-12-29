#!/usr/bin/env python3
"""
Comic Ad Cleaner - Tự động phát hiện và lọc hình quảng cáo / cover truyện khác
Zero external dependencies (Python 3 stdlib only).
"""

import hashlib
import json
import mimetypes
import os
import shutil
import socket
import struct
import subprocess
import sys
import threading
import urllib.parse
import webbrowser
from collections import Counter, defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

IMAGE_EXTS = {".webp", ".jpg", ".jpeg", ".png", ".gif", ".bmp"}
BASE_DIR = Path(__file__).resolve().parent
INDEX_HTML = BASE_DIR / "index.html"

# In-memory state (single local user app)
STATE = {
    "root": None,
    "allowed_roots": set(),
    "last_move": [],  # list of (src_original, dst_backup)
    "last_backup_dir": None,
    "scan_cache": {},  # id -> list of file paths
}
STATE_LOCK = threading.Lock()


def get_image_size(path: str):
    """Read (width, height) from WebP, JPEG, PNG, or GIF header without Pillow."""
    try:
        with open(path, "rb") as f:
            data = f.read(64)
            if len(data) < 16:
                return None, None
            # WebP
            if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
                chunk = data[12:16]
                if chunk == b"VP8X" and len(data) >= 30:
                    w = 1 + int.from_bytes(data[24:27], "little")
                    h = 1 + int.from_bytes(data[27:30], "little")
                    return w, h
                elif chunk == b"VP8 " and len(data) >= 30:
                    w, h = struct.unpack("<HH", data[26:30])
                    return w & 0x3FFF, h & 0x3FFF
                elif chunk == b"VP8L" and len(data) >= 25:
                    b = struct.unpack("<I", data[21:25])[0]
                    return (b & 0x3FFF) + 1, ((b >> 14) & 0x3FFF) + 1
            # PNG
            if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) >= 24:
                w, h = struct.unpack(">II", data[16:24])
                return w, h
            # GIF
            if data[:6] in (b"GIF87a", b"GIF89a"):
                w, h = struct.unpack("<HH", data[6:10])
                return w, h
            # JPEG
            if data[:2] == b"\xff\xd8":
                f.seek(2)
                while True:
                    b = f.read(1)
                    if not b:
                        break
                    if b != b"\xff":
                        continue
                    marker = f.read(1)
                    while marker == b"\xff":
                        marker = f.read(1)
                    if not marker:
                        break
                    m = marker[0]
                    if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB):
                        f.read(3)
                        dims = f.read(4)
                        if len(dims) == 4:
                            h, w = struct.unpack(">HH", dims)
                            return w, h
                        break
                    elif m in (0xD8, 0xD9, 0x01) or (0xD0 <= m <= 0xD7):
                        continue
                    else:
                        ln = f.read(2)
                        if len(ln) < 2:
                            break
                        length = struct.unpack(">H", ln)[0]
                        f.seek(length - 2, 1)
    except OSError:
        return None, None
    return None, None


def md5_file(path: str) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def is_within_root(target: str, root: str) -> bool:
    try:
        t = Path(target).resolve()
        r = Path(root).resolve()
        return t == r or r in t.parents
    except Exception:
        return False


def scan_folder(root_path: str, ref_vols: list[str], min_dup_vols: int, include_outliers: bool):
    root = Path(root_path).resolve()
    if not root.exists() or not root.is_dir():
        raise ValueError(f"Thư mục không tồn tại: {root_path}")

    # Collect volume subdirectories (skip internal _removed_ads* folders)
    vol_dirs = sorted(
        [
            d
            for d in root.iterdir()
            if d.is_dir() and not d.name.startswith("_removed_ads")
        ],
        key=lambda p: p.name.lower(),
    )

    if not vol_dirs:
        raise ValueError("Không tìm thấy thư mục tập con nào bên trong thư mục này.")

    # Normalize reference volumes filter
    ref_set = {v.strip().lower() for v in ref_vols if v.strip()}
    # Filter only existing ref dirs
    matched_refs = [d.name for d in vol_dirs if d.name.lower() in ref_set]
    use_refs = bool(matched_refs)

    hash_groups = defaultdict(list)
    all_files = []
    ref_sizes = Counter()
    ref_exts = Counter()
    all_sizes = Counter()
    all_exts = Counter()

    for d in vol_dirs:
        is_ref = d.name.lower() in ref_set if use_refs else False
        for fn in sorted(os.listdir(d)):
            p = d / fn
            if not p.is_file():
                continue
            ext = p.suffix.lower()
            if ext not in IMAGE_EXTS:
                continue
            w, hgt = get_image_size(str(p))
            sz = p.stat().st_size
            digest = md5_file(str(p))
            item = {
                "vol": d.name,
                "name": fn,
                "path": str(p),
                "ext": ext,
                "w": w,
                "h": hgt,
                "size": sz,
                "md5": digest,
                "is_ref": is_ref,
            }
            all_files.append(item)
            hash_groups[digest].append(item)
            all_sizes[(w, hgt)] += 1
            all_exts[ext] += 1
            if is_ref:
                ref_sizes[(w, hgt)] += 1
                ref_exts[ext] += 1

    if not all_files:
        raise ValueError("Không tìm thấy file ảnh nào trong các thư mục tập con.")

    # Determine standard dimensions & extension
    if use_refs and ref_sizes:
        # Allowed standard sizes: any size present in >= 5% of ref pages (or top 1)
        ref_total = sum(ref_sizes.values())
        std_sizes = {sz for sz, cnt in ref_sizes.items() if sz[0] and sz[1] and cnt >= max(1, ref_total * 0.05)}
        if not std_sizes:
            std_sizes = {ref_sizes.most_common(1)[0][0]}
        std_exts = {ext for ext, cnt in ref_exts.items() if cnt >= max(1, ref_total * 0.05)}
        std_source = f"Tập mẫu ({', '.join(matched_refs)})"
    else:
        total = sum(all_sizes.values())
        std_sizes = {all_sizes.most_common(1)[0][0]}
        # If there are two common comic sizes (e.g. single page & double page), keep standard as top
        std_exts = {all_exts.most_common(1)[0][0]}
        std_source = "Tự động (phổ biến nhất)"

    # Build aspect ratio range from standard sizes
    std_ratios = [w / h for w, h in std_sizes if w and h]
    min_ratio = min(std_ratios) * 0.85 if std_ratios else 0.5
    max_ratio = max(std_ratios) * 1.15 if std_ratios else 0.9

    def is_dim_mismatch(w, h):
        if not w or not h:
            return False
        if (w, h) in std_sizes:
            return False
        return True

    def is_ratio_outlier(w, h):
        if not w or not h:
            return False
        r = w / h
        return r < min_ratio or r > max_ratio

    groups_out = []
    scan_cache = {}
    grouped_paths = set()

    # 1. Duplicate MD5 groups across >= min_dup_vols volumes
    for digest, items in hash_groups.items():
        vols = sorted({it["vol"] for it in items})
        if len(vols) < min_dup_vols:
            continue
        # Skip items that are strictly in reference volumes
        sample = items[0]
        # Only target files NOT in reference volumes if use_refs is active
        target_items = [it for it in items if not (use_refs and it["is_ref"])]
        if not target_items:
            continue
        for it in items:
            grouped_paths.add(it["path"])

        dim_diff = is_dim_mismatch(sample["w"], sample["h"])
        ratio_diff = is_ratio_outlier(sample["w"], sample["h"])
        ext_diff = sample["ext"] not in std_exts
        appears_in_ref = any(it["is_ref"] for it in items)

        # Auto-select confidence logic
        auto_select = (not appears_in_ref) and (dim_diff or ext_diff or ratio_diff)
        reasons = []
        if dim_diff:
            reasons.append("Khác kích thước")
        if ratio_diff:
            reasons.append("Lệch tỉ lệ")
        if ext_diff:
            reasons.append("Khác định dạng")
        if appears_in_ref:
            reasons.append("Có trong tập mẫu")
        if not reasons:
            reasons.append("Trùng lặp nhưng đúng chuẩn")

        gid = f"dup_{digest[:12]}"
        scan_cache[gid] = [it["path"] for it in target_items]
        groups_out.append(
            {
                "id": gid,
                "kind": "duplicate",
                "md5": digest[:10],
                "sample_path": sample["path"],
                "sample_label": f"{sample['vol']}/{sample['name']}",
                "width": sample["w"],
                "height": sample["h"],
                "ext": sample["ext"],
                "avg_size_kb": round(sum(it["size"] for it in target_items) / len(target_items) / 1024, 1),
                "vol_count": len(vols),
                "file_count": len(target_items),
                "total_bytes": sum(it["size"] for it in target_items),
                "dim_mismatch": dim_diff,
                "ratio_outlier": ratio_diff,
                "ext_mismatch": ext_diff,
                "appears_in_ref": appears_in_ref,
                "auto_select": auto_select,
                "reasons": reasons,
            }
        )

    # Sort duplicate groups: auto-selected first, then by file_count desc
    groups_out.sort(key=lambda g: (not g["auto_select"], -g["file_count"], -g["vol_count"]))

    # 2. Optional single-file outliers (not already in duplicate groups)
    if include_outliers:
        for it in all_files:
            if it["path"] in grouped_paths:
                continue
            if use_refs and it["is_ref"]:
                continue
            dim_diff = is_dim_mismatch(it["w"], it["h"])
            ratio_diff = is_ratio_outlier(it["w"], it["h"])
            ext_diff = it["ext"] not in std_exts
            if not (ratio_diff or ext_diff):
                continue
            reasons = []
            if dim_diff:
                reasons.append("Khác kích thước")
            if ratio_diff:
                reasons.append("Lệch tỉ lệ")
            if ext_diff:
                reasons.append("Khác định dạng")
            gid = f"out_{it['md5'][:12]}_{hash(it['path']) & 0xFFFF:04x}"
            scan_cache[gid] = [it["path"]]
            groups_out.append(
                {
                    "id": gid,
                    "kind": "outlier",
                    "md5": it["md5"][:10],
                    "sample_path": it["path"],
                    "sample_label": f"{it['vol']}/{it['name']}",
                    "width": it["w"],
                    "height": it["h"],
                    "ext": it["ext"],
                    "avg_size_kb": round(it["size"] / 1024, 1),
                    "vol_count": 1,
                    "file_count": 1,
                    "total_bytes": it["size"],
                    "dim_mismatch": dim_diff,
                    "ratio_outlier": ratio_diff,
                    "ext_mismatch": ext_diff,
                    "appears_in_ref": False,
                    "auto_select": False,
                    "reasons": reasons,
                }
            )

    with STATE_LOCK:
        STATE["root"] = str(root)
        STATE["allowed_roots"].add(str(root))
        STATE["scan_cache"] = scan_cache

    std_size_labels = [f"{w}x{h}" for w, h in sorted(std_sizes) if w and h]
    return {
        "root": str(root),
        "total_volumes": len(vol_dirs),
        "volume_names": [d.name for d in vol_dirs[:500]],
        "total_files": len(all_files),
        "std_sizes": std_size_labels,
        "std_exts": sorted(std_exts),
        "std_source": std_source,
        "groups": groups_out,
        "backup_dir_suggestion": str(root.parent / f"_removed_ads_{root.name}"),
        "can_undo": bool(STATE["last_move"]),
    }


def open_windows_folder_dialog() -> str:
    """Open native Windows FolderBrowserDialog via PowerShell."""
    ps_script = (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$f = New-Object System.Windows.Forms.FolderBrowserDialog; "
        "$f.Description = 'Chon thu muc bo truyen (chua cac thu muc tap-1, tap-2...)'; "
        "$f.ShowNewFolderButton = $false; "
        "if ($f.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { "
        "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
        "Write-Output $f.SelectedPath }"
    )
    res = subprocess.run(
        ["powershell", "-NoProfile", "-STA", "-Command", ps_script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    return (res.stdout or "").strip()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Keep console output clean
        pass

    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            body = INDEX_HTML.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/api/image":
            qs = urllib.parse.parse_qs(parsed.query)
            img_path = qs.get("path", [""])[0]
            with STATE_LOCK:
                allowed = any(is_within_root(img_path, r) for r in STATE["allowed_roots"])
            if not img_path or not allowed or not os.path.isfile(img_path):
                self.send_error(404, "Image not found")
                return
            mime, _ = mimetypes.guess_type(img_path)
            if not mime:
                mime = "application/octet-stream"
            data = Path(img_path).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "max-age=300")
            self.end_headers()
            self.wfile.write(data)
            return

        if parsed.path == "/api/status":
            with STATE_LOCK:
                self._send_json(
                    200,
                    {
                        "root": STATE["root"],
                        "can_undo": bool(STATE["last_move"]),
                        "undo_count": len(STATE["last_move"]),
                    },
                )
            return

        self.send_error(404, "Not found")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        try:
            if parsed.path == "/api/browse":
                if os.name != "nt":
                    self._send_json(400, {"error": "Hộp thoại chọn thư mục chỉ hỗ trợ Windows."})
                    return
                selected = open_windows_folder_dialog()
                self._send_json(200, {"path": selected})
                return

            if parsed.path == "/api/scan":
                data = self._read_json()
                root_path = (data.get("root") or "").strip().strip('"')
                if not root_path:
                    self._send_json(400, {"error": "Vui lòng nhập hoặc chọn đường dẫn thư mục."})
                    return
                ref_raw = data.get("ref_vols") or ""
                ref_vols = [x.strip() for x in ref_raw.replace(";", ",").split(",") if x.strip()]
                min_dup_vols = max(2, int(data.get("min_dup_vols", 3)))
                include_outliers = bool(data.get("include_outliers", False))
                result = scan_folder(root_path, ref_vols, min_dup_vols, include_outliers)
                self._send_json(200, result)
                return

            if parsed.path == "/api/clean":
                data = self._read_json()
                group_ids = data.get("group_ids") or []
                mode = data.get("mode", "backup")  # "backup" or "delete"
                if not group_ids:
                    self._send_json(400, {"error": "Chưa chọn nhóm ảnh nào để lọc."})
                    return

                with STATE_LOCK:
                    root = STATE["root"]
                    cache = dict(STATE["scan_cache"])

                if not root:
                    self._send_json(400, {"error": "Vui lòng quét thư mục trước."})
                    return

                root_p = Path(root).resolve()
                backup_dir = root_p.parent / f"_removed_ads_{root_p.name}"

                files_to_process = []
                seen = set()
                for gid in group_ids:
                    for fp in cache.get(gid, []):
                        if fp not in seen and os.path.isfile(fp) and is_within_root(fp, str(root_p)):
                            seen.add(fp)
                            files_to_process.append(fp)

                if not files_to_process:
                    self._send_json(400, {"error": "Không có file hợp lệ nào để xử lý."})
                    return

                moved_pairs = []
                processed = 0
                freed_bytes = 0
                errors = []

                for src in files_to_process:
                    try:
                        freed_bytes += os.path.getsize(src)
                        if mode == "delete":
                            os.remove(src)
                        else:
                            rel = Path(src).resolve().relative_to(root_p)
                            dst = backup_dir / rel
                            dst.parent.mkdir(parents=True, exist_ok=True)
                            shutil.move(src, str(dst))
                            moved_pairs.append((src, str(dst)))
                        processed += 1
                    except Exception as ex:
                        errors.append(f"{src}: {ex}")

                if mode != "delete" and moved_pairs:
                    with STATE_LOCK:
                        STATE["last_move"] = moved_pairs
                        STATE["last_backup_dir"] = str(backup_dir)

                self._send_json(
                    200,
                    {
                        "processed": processed,
                        "freed_mb": round(freed_bytes / (1024 * 1024), 2),
                        "mode": mode,
                        "backup_dir": str(backup_dir) if mode != "delete" else None,
                        "errors": errors[:10],
                        "can_undo": mode != "delete" and bool(moved_pairs),
                    },
                )
                return

            if parsed.path == "/api/undo":
                with STATE_LOCK:
                    pairs = list(STATE["last_move"])
                    backup_dir = STATE["last_backup_dir"]
                    STATE["last_move"] = []
                    STATE["last_backup_dir"] = None

                if not pairs:
                    self._send_json(400, {"error": "Không có thao tác nào để hoàn tác."})
                    return

                restored = 0
                errors = []
                for src, dst in reversed(pairs):
                    try:
                        if os.path.isfile(dst):
                            Path(src).parent.mkdir(parents=True, exist_ok=True)
                            shutil.move(dst, src)
                            restored += 1
                    except Exception as ex:
                        errors.append(f"{dst}: {ex}")

                # Remove empty backup subdirectories if empty
                if backup_dir and os.path.isdir(backup_dir):
                    for cur, dirs, files in os.walk(backup_dir, topdown=False):
                        if not dirs and not files:
                            try:
                                os.rmdir(cur)
                            except OSError:
                                pass

                self._send_json(200, {"restored": restored, "errors": errors[:10]})
                return

            self.send_error(404, "Not found")
        except ValueError as ve:
            self._send_json(400, {"error": str(ve)})
        except Exception as ex:
            self._send_json(500, {"error": str(ex)})


def find_free_port(preferred: int = 8765) -> int:
    for port in range(preferred, preferred + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def main():
    port = find_free_port(8765)
    url = f"http://127.0.0.1:{port}"
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print("=" * 56)
    print("  Comic Ad Cleaner - Loc quang cao truyen tranh tu dong")
    print(f"  Dang chay tai: {url}")
    print("  (Nhan Ctrl+C hoac dong cua so nay de tat app)")
    print("=" * 56)
    if "--no-browser" not in sys.argv:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDa tat server.")
        server.server_close()


if __name__ == "__main__":
    main()
