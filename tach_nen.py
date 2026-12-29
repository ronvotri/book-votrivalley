"""Tách nền đen của hình mèo (loang từ mép ảnh) → mèo cạnh tên app và icon của cả 3 bản."""
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter

im = Image.open('nguon/meo-goc.webp').convert('RGB')
r, g, b = im.split()
bright = ImageChops.lighter(ImageChops.lighter(r, g), b)
mask = bright.point(lambda v: 255 if v > 26 else 0)
pad = Image.new('L', (im.width + 2, im.height + 2), 0)
pad.paste(mask, (1, 1))
ImageDraw.floodfill(pad, (0, 0), 128)  # chỉ nền đen nối với mép mới thành trong suốt
alpha = pad.crop((1, 1, im.width + 1, im.height + 1)).point(lambda v: 0 if v == 128 else 255)
alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(.6))  # bỏ viền đen lem
cat = im.convert('RGBA')
cat.putalpha(alpha)
full = cat.copy()
cat = cat.crop(alpha.point(lambda v: 255 if v > 40 else 0).getbbox())
cat.thumbnail((420, 420), Image.LANCZOS)
cat.save('assets/cat.png')

# icon: mặt mèo trên nền vàng kem
CREAM = '#F5D9A8'


def place(size, box, width, top):
    """Vùng `box` của ảnh gốc, rộng `width`, mép trên ở `top` (tỉ lệ theo cạnh ô)."""
    part = full.crop(box)
    k = size * width / part.width
    part = part.resize((round(part.width * k), round(part.height * k)), Image.LANCZOS)
    layer = Image.new('RGBA', (size, size))
    layer.paste(part, ((size - part.width) // 2, round(size * top)))
    return layer


icon = Image.new('RGBA', (1024, 1024), CREAM)
icon.alpha_composite(place(1024, (130, 80, 670, 620), 1.0, .03))
corner = Image.new('L', icon.size, 0)
ImageDraw.Draw(corner).rounded_rectangle((0, 0, 1023, 1023), 225, fill=255)
icon.putalpha(corner)
icon.save('assets/icon.ico', sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
icon.resize((192, 192), Image.LANCZOS).save('web/icon.png')

# Android: icon thích ứng, máy tự cắt tròn hoặc bo góc nên mèo nằm gọn ở giữa
res = Path('android/app/src/main/res')
place(432, (130, 80, 670, 640), .55, .27).save(res / 'drawable/icon_cat.png')
(res / 'drawable/icon.png').unlink(missing_ok=True)
(res / 'drawable/icon_back.xml').write_text(
    '<?xml version="1.0" encoding="utf-8"?>\n<shape xmlns:android="http://schemas.android.com/apk/res/android">'
    f'<solid android:color="{CREAM}" /></shape>\n', encoding='utf-8')
(res / 'mipmap-anydpi-v26').mkdir(exist_ok=True)
(res / 'mipmap-anydpi-v26/icon.xml').write_text(
    '<?xml version="1.0" encoding="utf-8"?>\n<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
    '    <background android:drawable="@drawable/icon_back" />\n    <foreground android:drawable="@drawable/icon_cat" />\n'
    '</adaptive-icon>\n', encoding='utf-8')


# Icon chính: cả con mèo đọc truyện trên nền kem (thay cho icon chỉ có mặt ở trên)
def full_icon(size, fill, back=True):
    cat = Image.open('assets/cat.png').convert('RGBA')
    cat = cat.crop(cat.getchannel('A').getbbox())
    tile = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    if back:
        ImageDraw.Draw(tile).rounded_rectangle((0, 0, size - 1, size - 1), size * 108 // 512, fill='#F5D9A8')
    k = size * fill / max(cat.size)
    cat = cat.resize((round(cat.width * k), round(cat.height * k)), Image.LANCZOS)
    tile.alpha_composite(cat, ((size - cat.width) // 2, (size - cat.height) // 2))
    return tile


full_icon(512, .89).save('assets/icon.ico', sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
full_icon(192, .89).save('web/icon.png')
full_icon(432, .60, back=False).save('android/app/src/main/res/drawable/icon_cat.png')
