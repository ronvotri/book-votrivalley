package vn.votrivalley.ocrsach

/** Dọn chữ OCR: bỏ tiêu đề đầu trang, nối đoạn, tìm trang trùng và chia chương. */
object Cleaner {
    private val end = Regex("[.!?:”\"…]\\W{0,3}$")
    private val bullet = Regex("^([+•*❖-]\\s|\\d{1,2}[.)]\\s|—).*")
    private val numbered = Regex("^\\W*\\d{1,4}\\b.*|.*\\b\\d{1,4}\\W*$")

    fun stripHeader(text: String): String {
        val lines = text.trim().lines().map { it.trim() }.toMutableList()
        if (lines.size > 1 && lines[0].length < 70 && numbered.matches(lines[0])) lines.removeAt(0)
        while (lines.isNotEmpty() && lines.last().matches(Regex("\\W*\\d{0,4}\\W*"))) lines.removeAt(lines.lastIndex)
        return lines.joinToString("\n")
    }

    private fun shingles(text: String): Set<String> =
        Regex("[\\p{L}\\p{N}]+").findAll(text.lowercase()).map { it.value }.toList()
            .windowed(4).map { it.joinToString(" ") }.toSet()

    /** Chỉ số các trang chụp trùng với một trang cách nó không quá 4 trang. */
    fun duplicates(texts: List<String>): Set<Int> {
        val sets = texts.map { shingles(it) }
        val drop = mutableSetOf<Int>()
        for (b in texts.indices) for (a in maxOf(0, b - 4) until b) {
            val x = sets[a]
            val y = sets[b]
            if (a in drop || minOf(x.size, y.size) < 30) continue
            if (x.count { it in y } > 0.55 * minOf(x.size, y.size)) {
                drop.add(b)
                break
            }
        }
        return drop
    }

    private fun isCaps(s: String): Boolean {
        val letters = s.filter { it.isLetter() }
        return letters.length > 3 && letters.count { it.isUpperCase() } > 0.85 * letters.length
    }

    /** Trang mở chương: rất ít chữ và có dòng viết hoa ở đầu. Trả về (tên chương, phần còn lại). */
    fun divider(text: String): Pair<String, String>? {
        // bỏ số chương La Mã đứng một mình ở đầu trang
        val lines = text.lines().map { it.trim() }.filter { l -> l.count { it.isLetter() } > 1 }
            .dropWhile { it.matches(Regex("[IVXL|!. ]{1,6}")) }
        if (lines.isEmpty() || lines.size > 12 || text.length > 500) return null
        val title = lines.takeWhile { isCaps(it) }
        val name = title.joinToString(" ").trim(' ', '"', '“', '|', '.', '-')
        if (name.length !in 5..90) return null
        return name to lines.drop(title.size).joinToString("\n")
    }

    fun paragraphs(text: String): List<String> {
        val out = mutableListOf<String>()
        for (block in text.split(Regex("\n\\s*\n"))) {
            val cur = StringBuilder()
            var caps = false
            for (line in block.lines().map { it.trim() }) {
                if (line.none { it.isLetterOrDigit() }) continue
                if (cur.isNotEmpty() && (bullet.matches(line) || (isCaps(line) != caps && line.length > 8))) {
                    out.add(cur.toString())
                    cur.clear()
                }
                if (cur.isNotEmpty()) cur.append(' ')
                cur.append(line)
                caps = isCaps(line)
            }
            if (cur.isNotEmpty()) out.add(cur.toString())
        }
        return out
    }

    /** texts: chữ từng trang; pictures: trang nào phải giữ nguyên ảnh. */
    fun chapters(texts: List<String>, pictures: Set<Int>): List<Chapter> {
        val cleaned = texts.map { stripHeader(it) }
        val drop = duplicates(cleaned)
        val out = mutableListOf(Chapter("Đầu sách", mutableListOf()))
        for ((i, text) in cleaned.withIndex()) {
            if (i in drop) continue
            val head = if (i > 4) divider(text) else null
            if (head != null) {
                out.add(Chapter(head.first, paragraphs(head.second).map { Block("p", it) }.toMutableList()))
                continue
            }
            val blocks = out.last().blocks
            if (i in pictures) {
                blocks.add(Block("img", i.toString()))
                continue
            }
            for ((j, p) in paragraphs(text).withIndex()) {
                val last = blocks.lastOrNull()
                if (j == 0 && last?.kind == "p" && !end.containsMatchIn(last.text) && p.first().isLowerCase()) {
                    blocks[blocks.lastIndex] = Block("p", last.text + " " + p)
                } else {
                    blocks.add(Block(if (isCaps(p) && p.length < 120) "h" else "p", p))
                }
            }
        }
        return out.filter { it.blocks.isNotEmpty() || it.title != "Đầu sách" }
    }

    fun toText(title: String, chapters: List<Chapter>): String = buildString {
        append('\uFEFF').append(title).append("\n")
        for (c in chapters) {
            append("\n\n").append(c.title).append("\n")
            for (b in c.blocks) if (b.kind != "img") append("\n").append(b.text).append("\n")
        }
    }
}
