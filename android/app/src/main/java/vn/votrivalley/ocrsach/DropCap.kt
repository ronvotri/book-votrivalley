package vn.votrivalley.ocrsach

/** Tìm chữ cái đầu đoạn in to (cùng cách với chudau.py). Kotlin thuần để thử được trên máy. */
object DropCap {
    class Box(val x0: Int, val y0: Int, val x1: Int, val y1: Int, val n: Int) {
        val w get() = x1 - x0
        val h get() = y1 - y0
    }

    /** box: chữ to; left, base: mép trái và chân dòng đầu; cap: chiều cao chữ hoa thường. */
    class Found(val box: Box, val left: Int, val base: Int, val cap: Int)

    fun boxes(mask: BooleanArray, w: Int, h: Int): List<Box> {
        val seen = BooleanArray(w * h)
        val stack = IntArray(w * h)
        val out = mutableListOf<Box>()
        for (start in 0 until w * h) {
            if (!mask[start] || seen[start]) continue
            seen[start] = true
            stack[0] = start
            var top = 1
            var x0 = w
            var y0 = h
            var x1 = 0
            var y1 = 0
            var n = 0
            while (top > 0) {
                val p = stack[--top]
                val x = p % w
                val y = p / w
                x0 = minOf(x0, x); y0 = minOf(y0, y); x1 = maxOf(x1, x + 1); y1 = maxOf(y1, y + 1); n++
                for (ny in maxOf(0, y - 1)..minOf(h - 1, y + 1)) for (nx in maxOf(0, x - 1)..minOf(w - 1, x + 1)) {
                    val q = ny * w + nx
                    if (mask[q] && !seen[q]) {
                        seen[q] = true
                        stack[top++] = q
                    }
                }
            }
            out.add(Box(x0, y0, x1, y1, n))
        }
        return out
    }

    fun find(boxes: List<Box>): List<Found> {
        val letters = boxes.filter { it.h in 5..60 && it.n >= 8 }.map { it.h }.sorted()
        if (letters.size < 40) return emptyList()
        val x = letters[letters.size / 2].toDouble()
        val big = boxes.filter {
            it.h >= 2.2 * x && it.h <= 12 * x && it.w.toDouble() / it.h in 0.25..1.4 &&
                it.n.toDouble() / (it.w * it.h) in 0.08..0.7
        }
        val found = mutableListOf<Found>()
        for (b in big) {
            fun beside(o: Box) = minOf(o.y1, b.y1) - maxOf(o.y0, b.y0) > 0.5 * o.h
            if (big.any { it !== b && beside(it) && it.x0 - b.x1 > -x && it.x0 - b.x1 < b.h && it.h > 0.6 * b.h }) continue
            if (boxes.any { beside(it) && it.x1 <= b.x0 && it.x1 > b.x0 - 6 * x && it.h >= 0.7 * x }) continue
            val right = boxes.filter { it.x0 >= b.x1 - 1 && it.x0 < b.x1 + 14 * x && beside(it) && it.h >= 0.7 * x && it.h <= 2.2 * x }
                .sortedBy { it.y0 + it.y1 }
            if (right.isEmpty()) continue
            val top = (right[0].y0 + right[0].y1) / 2.0
            val line = right.filter { (it.y0 + it.y1) / 2.0 - top < x }
            val left = line.minOf { it.x0 }
            if (line.size < 3 || left - b.x1 > 2.5 * x) continue
            val bottoms = line.map { it.y1 }.sorted()
            val heights = line.map { it.h }.sorted()
            found.add(Found(b, left, bottoms[bottoms.size / 2], heights[heights.size * 4 / 5]))
        }
        return if (found.size <= 4) found else emptyList()
    }
}
