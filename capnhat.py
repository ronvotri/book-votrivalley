"""Kiểm tra bản mới trên GitHub Releases. Chỉ hỏi số phiên bản, không gửi dữ liệu nào về sách."""
import json, re, urllib.request

VERSION = '1.0'
REPO = 'ronvotri/book-votrivalley'


def number(tag):
    return tuple(int(x) for x in re.findall(r'\d+', tag))


def newer():
    """(phiên bản, trang tải) nếu có bản mới hơn, ngược lại None. Lỗi mạng thì im lặng."""
    try:
        req = urllib.request.Request(f'https://api.github.com/repos/{REPO}/releases/latest',
                                     headers={'User-Agent': 'VotriValleyBooks'})
        with urllib.request.urlopen(req, timeout=6) as r:
            data = json.load(r)
        if number(data['tag_name']) > number(VERSION):
            return data['tag_name'], f'https://github.com/{REPO}/releases/latest'
    except (OSError, ValueError, KeyError):
        pass
    return None
