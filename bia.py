"""Xử lý ảnh bìa: đưa ảnh mới về đúng khổ sách, không cắt mất nội dung."""
import io
from PIL import Image, ImageOps, ImageStat


def page_size(data):
    """Kích thước (rộng, cao) của một ảnh dạng bytes, hoặc None."""
    try:
        return Image.open(io.BytesIO(data)).size
    except (OSError, ValueError):
        return None


def prepare(path, size=None):
    """JPEG cho bìa. Ảnh lệch tỉ lệ được thêm viền cùng tông thay vì cắt."""
    try:
        im = ImageOps.exif_transpose(Image.open(path))
    except (OSError, ValueError):
        raise RuntimeError('Không đọc được ảnh bìa. Hãy chọn file JPG hoặc PNG.')
    if im.mode in ('RGBA', 'LA', 'P'):
        im = im.convert('RGBA')
        flat = Image.new('RGB', im.size, 'white')
        flat.paste(im, mask=im.getchannel('A'))
        im = flat
    im = im.convert('RGB')
    w, h = size if size and size[1] > size[0] else (1200, 1800)
    k = 1600 / h if h < 1600 else min(1.0, 2400 / h)  # đủ nét cho máy đọc sách
    w, h = round(w * k), round(h * k)
    edge = Image.new('RGB', (im.width, 2))
    edge.paste(im.crop((0, 0, im.width, 1)), (0, 0))
    edge.paste(im.crop((0, im.height - 1, im.width, im.height)), (0, 1))
    color = tuple(int(v) for v in ImageStat.Stat(edge).median)
    out = io.BytesIO()
    ImageOps.pad(im, (w, h), Image.LANCZOS, color=color).save(out, 'JPEG', quality=90)
    return out.getvalue()
