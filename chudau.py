"""Chữ cái đầu đoạn in to (drop cap): thu nhỏ về cỡ chữ thường, đặt sát dòng đầu để OCR đọc liền từ."""
from statistics import median

from PIL import Image

WIDTH = 800  # tìm trên ảnh thu nhỏ cho nhanh


def components(mask, w, h):
    """Các khối mực liền nhau: [x0, y0, x1, y1, số điểm] (x1, y1 không tính)."""
    seen, out = bytearray(w * h), []
    for start in range(w * h):
        if not mask[start] or seen[start]:
            continue
        seen[start] = 1
        stack, x0, y0, x1, y1, n = [start], w, h, 0, 0, 0
        while stack:
            p = stack.pop()
            y, x = divmod(p, w)
            x0, y0, x1, y1, n = min(x0, x), min(y0, y), max(x1, x + 1), max(y1, y + 1), n + 1
            for dy in (-w, 0, w):
                if 0 <= p + dy < w * h:
                    for dx in (-1, 0, 1):
                        q = p + dy + dx
                        if 0 <= x + dx < w and mask[q] and not seen[q]:
                            seen[q] = 1
                            stack.append(q)
        out.append((x0, y0, x1, y1, n))
    return out


def find(boxes):
    """[(khối chữ to, mép trái dòng đầu, chân dòng đầu, chiều cao chữ hoa thường)]."""
    letters = [b[3] - b[1] for b in boxes if 5 <= b[3] - b[1] <= 60 and b[4] >= 8]
    if len(letters) < 40:
        return []
    x = median(letters)  # xấp xỉ chiều cao chữ thường
    big = [b for b in boxes if 2.2 * x <= b[3] - b[1] <= 12 * x
           and 0.25 <= (b[2] - b[0]) / (b[3] - b[1]) <= 1.4 and 0.08 <= b[4] / ((b[2] - b[0]) * (b[3] - b[1])) <= 0.7]
    found = []
    for b in big:
        x0, y0, x1, y1 = b[:4]
        height = y1 - y0
        beside = lambda o: min(o[3], y1) - max(o[1], y0) > 0.5 * (o[3] - o[1])
        # tiêu đề cỡ lớn có nhiều chữ to cạnh nhau; chữ đầu đoạn đứng một mình ở đầu dòng
        if any(o is not b and beside(o) and -x < o[0] - x1 < height and o[3] - o[1] > 0.6 * height for o in big):
            continue
        if any(beside(o) and x0 - 6 * x < o[2] <= x0 and o[3] - o[1] >= 0.7 * x for o in boxes):
            continue
        right = sorted((o for o in boxes if o[0] >= x1 - 1 and o[0] < x1 + 14 * x and beside(o)
                        and 0.7 * x <= o[3] - o[1] <= 2.2 * x), key=lambda o: o[1] + o[3])
        if not right:
            continue
        top = (right[0][1] + right[0][3]) / 2
        line = [o for o in right if (o[1] + o[3]) / 2 - top < x]
        left = min(o[0] for o in line)
        if len(line) < 3 or left - x1 > 2.5 * x:
            continue
        heights = sorted(o[3] - o[1] for o in line)
        found.append((b, left, median(o[3] for o in line), heights[len(heights) * 4 // 5]))
    return found if len(found) <= 4 else []


def fix(image):
    """Trả về ảnh đã hạ chữ đầu đoạn; ảnh không có kiểu này thì giữ nguyên."""
    gray = image.convert('L')
    k = gray.width / WIDTH
    small = gray.resize((WIDTH, max(1, round(gray.height / k))))
    mask = bytes(1 if v < 140 else 0 for v in small.tobytes())
    found = find(components(mask, *small.size))
    if not found:
        return image
    out = gray.copy()
    for (x0, y0, x1, y1, _), left, base, cap in found:
        box = (round(x0 * k) - 2, round(y0 * k) - 2, round(x1 * k) + 2, round(y1 * k) + 2)
        letter = gray.crop(box)
        height = max(1, round(cap * k))
        width = max(1, round(letter.width * height / letter.height))
        out.paste(255, box)
        out.paste(letter.resize((width, height), Image.LANCZOS),
                  (max(0, round(left * k) - width - max(1, round(k))), round(base * k) - height))
    return out
