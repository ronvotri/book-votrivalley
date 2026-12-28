// Chữ cái đầu đoạn in to: thu nhỏ về cỡ chữ thường, đặt sát dòng đầu để OCR đọc liền từ (cùng cách với chudau.py)
function inkBoxes(mask, w, h) {
  const seen = new Uint8Array(w * h), out = [], stack = [];
  for (let start = 0; start < w * h; start++) {
    if (!mask[start] || seen[start]) continue;
    seen[start] = 1; stack.push(start);
    let x0 = w, y0 = h, x1 = 0, y1 = 0, n = 0;
    while (stack.length) {
      const p = stack.pop(), x = p % w, y = (p - x) / w;
      x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x + 1); y1 = Math.max(y1, y + 1); n++;
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
        const nx = x + dx, ny = y + dy;
        if (nx >= 0 && nx < w && ny >= 0 && ny < h && mask[ny * w + nx] && !seen[ny * w + nx]) { seen[ny * w + nx] = 1; stack.push(ny * w + nx); }
      }
    }
    out.push({ x0, y0, x1, y1, n });
  }
  return out;
}

function findCaps(boxes) {
  const letters = boxes.filter(b => b.y1 - b.y0 >= 5 && b.y1 - b.y0 <= 60 && b.n >= 8).map(b => b.y1 - b.y0).sort((a, b) => a - b);
  if (letters.length < 40) return [];
  const x = letters[letters.length >> 1];
  const big = boxes.filter(b => {
    const w = b.x1 - b.x0, h = b.y1 - b.y0;
    return h >= 2.2 * x && h <= 12 * x && w / h >= 0.25 && w / h <= 1.4 && b.n / (w * h) >= 0.08 && b.n / (w * h) <= 0.7;
  });
  const found = [];
  for (const b of big) {
    const height = b.y1 - b.y0;
    const beside = o => Math.min(o.y1, b.y1) - Math.max(o.y0, b.y0) > 0.5 * (o.y1 - o.y0);
    if (big.some(o => o !== b && beside(o) && o.x0 - b.x1 > -x && o.x0 - b.x1 < height && o.y1 - o.y0 > 0.6 * height)) continue;
    if (boxes.some(o => beside(o) && o.x1 <= b.x0 && o.x1 > b.x0 - 6 * x && o.y1 - o.y0 >= 0.7 * x)) continue;
    const right = boxes.filter(o => o.x0 >= b.x1 - 1 && o.x0 < b.x1 + 14 * x && beside(o) && o.y1 - o.y0 >= 0.7 * x && o.y1 - o.y0 <= 2.2 * x)
      .sort((p, q) => (p.y0 + p.y1) - (q.y0 + q.y1));
    if (!right.length) continue;
    const top = (right[0].y0 + right[0].y1) / 2;
    const line = right.filter(o => (o.y0 + o.y1) / 2 - top < x);
    const left = Math.min(...line.map(o => o.x0));
    if (line.length < 3 || left - b.x1 > 2.5 * x) continue;
    const bottoms = line.map(o => o.y1).sort((p, q) => p - q), heights = line.map(o => o.y1 - o.y0).sort((p, q) => p - q);
    found.push({ box: b, left, base: bottoms[bottoms.length >> 1], cap: heights[Math.floor(heights.length * 4 / 5)] });
  }
  return found.length <= 4 ? found : [];
}

// canvas: trang đã vẽ; sửa trực tiếp trên một bản sao và trả về
function fixDropCaps(canvas) {
  const w = 800, k = canvas.width / w, h = Math.max(1, Math.round(canvas.height / k));
  const small = Object.assign(document.createElement('canvas'), { width: w, height: h });
  const pen = small.getContext('2d', { willReadFrequently: true });
  pen.fillStyle = '#fff'; pen.fillRect(0, 0, w, h); pen.drawImage(canvas, 0, 0, w, h);
  const data = pen.getImageData(0, 0, w, h).data, mask = new Uint8Array(w * h);
  for (let i = 0; i < w * h; i++) mask[i] = 0.299 * data[4 * i] + 0.587 * data[4 * i + 1] + 0.114 * data[4 * i + 2] < 140 ? 1 : 0;
  const found = findCaps(inkBoxes(mask, w, h));
  if (!found.length) return canvas;
  const out = Object.assign(document.createElement('canvas'), { width: canvas.width, height: canvas.height }), draw = out.getContext('2d');
  draw.drawImage(canvas, 0, 0);
  draw.imageSmoothingQuality = 'high';
  for (const { box, left, base, cap } of found) {
    const x = Math.round(box.x0 * k) - 2, y = Math.round(box.y0 * k) - 2;
    const bw = Math.round(box.x1 * k) + 2 - x, bh = Math.round(box.y1 * k) + 2 - y;
    const height = Math.max(1, Math.round(cap * k)), width = Math.max(1, Math.round(bw * height / bh));
    draw.fillStyle = '#fff'; draw.fillRect(x, y, bw, bh);
    draw.drawImage(canvas, x, y, bw, bh, Math.max(0, Math.round(left * k) - width - Math.max(1, Math.round(k))), Math.round(base * k) - height, width, height);
  }
  return out;
}
