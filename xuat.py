"""Xuất PDF và AZW3 từ EPUB bằng ebook-convert của Calibre."""
import os, shutil, subprocess
from pathlib import Path


def find_calibre():
    for p in (shutil.which('ebook-convert'),
              os.path.expandvars(r'%ProgramFiles%\Calibre2\ebook-convert.exe'),
              os.path.expandvars(r'%LOCALAPPDATA%\Programs\Calibre2\ebook-convert.exe')):
        if p and os.path.isfile(p):
            return p
    raise RuntimeError('Xuất PDF / AZW3 / MOBI cần cài Calibre (miễn phí, tại calibre-ebook.com).')


def as_epub(path, folder):
    """MOBI → EPUB tạm cùng tên, để đọc như sách EPUB."""
    path = Path(path)
    target = Path(folder) / f'{path.stem}.epub'
    calibre(path, target)
    return target


def calibre(epub, out):
    args = [find_calibre(), str(epub), str(out)]
    if Path(out).suffix == '.mobi':
        args += ['--mobi-file-type', 'both']  # máy Kindle cũ lẫn mới đều đọc được
    if Path(out).suffix == '.pdf':
        args += ['--paper-size', 'a5', '--pdf-default-font-size', '18', '--pdf-page-margin-left', '36',
                 '--pdf-page-margin-right', '36', '--pdf-page-margin-top', '36', '--pdf-page-margin-bottom', '36',
                 '--preserve-cover-aspect-ratio']
    r = subprocess.run(args, capture_output=True, stdin=subprocess.DEVNULL,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if r.returncode or not Path(out).exists():
        raise RuntimeError(f'Calibre không xuất được {Path(out).suffix[1:].upper()}: '
                           + r.stderr.decode('utf-8', 'replace')[-400:])
