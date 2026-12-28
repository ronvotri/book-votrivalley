"""Tách nền đen của hình mèo (loang từ mép ảnh) → assets/cat.png và assets/icon.ico."""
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
cat = cat.crop(alpha.point(lambda v: 255 if v > 40 else 0).getbbox())
cat.thumbnail((420, 420), Image.LANCZOS)
cat.save('assets/cat.png')
side = max(cat.size)
icon = Image.new('RGBA', (side, side))
icon.paste(cat, ((side - cat.width) // 2, (side - cat.height) // 2))
icon.save('assets/icon.ico', sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
