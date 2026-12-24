package vn.votrivalley.ocrsach

/** Làm sạch chữ: bỏ watermark và dòng lặp, sửa vài lỗi OCR chắc chắn, áp danh sách riêng (cùng quy tắc với loc.py). */
/** Lựa chọn của người dùng: danh sách riêng, có xóa watermark không, có sửa lỗi không. */
data class Rules(val text: String = "", val ads: Boolean = true, val typos: Boolean = true)

class Tidy(private val options: Rules = Rules(), pages: List<List<String>> = emptyList()) {
    constructor(text: String, pages: List<List<String>> = emptyList()) : this(Rules(text), pages)

    private val rules = options.text.lines().map { it.trim() }.mapNotNull { line ->
        val old = line.substringBefore('=').trim()
        // chữ cần xóa thuộc phần watermark, sai=đúng thuộc phần sửa lỗi
        if (old.length < 2 || !(if ('=' in line) options.typos else options.ads)) null else
            Regex("(?iu)" + old.split(Regex("\\s+")).joinToString("\\s+") { Regex.escape(it) }) to
                line.substringAfter('=', "").trim()
    }
    private val repeated: Set<String>
    private val marks: Set<String>

    init {
        val source = if (options.ads) pages else emptyList()
        val need = maxOf(5, source.size / 4)
        repeated = source.flatMap { p -> p.map(::key).filter { it.length >= 12 }.toSet() }
            .groupingBy { it }.eachCount().filterValues { it >= need }.keys
        // một địa chỉ lặp nhiều trang là watermark
        marks = source.flatMap { p -> p.flatMap { l -> url.findAll(l).map { domain(it.value) }.toList() }.toSet() }
            .groupingBy { it }.eachCount().filterValues { it >= 3 }.keys
    }

    fun text(value: String): String {
        if (key(value) in repeated) return ""
        var out = if (options.ads) ads.replace(value, "") else value
        if (marks.isNotEmpty()) out = numberedUrl.replace(out) { if (domain(it.groupValues[1]) in marks) "" else it.value }
        if (options.typos) out = ng.replace(out) { m ->
            val word = m.groupValues[1]
            word + if (word == word.uppercase()) "G" else "g"
        }
        for ((pattern, new) in rules) out = pattern.replace(out) { new }
        return if (out == value) value else out.replace(Regex("[ \t]{2,}"), " ").trim()
    }

    /** Làm sạch phần chữ của một trang XHTML, giữ nguyên thẻ. */
    fun xhtml(html: String): String {
        val at = maxOf(0, html.indexOf("<body"))
        val body = Regex(">([^<]+)<").replace(html.substring(at)) { m ->
            if (m.groupValues[1].isBlank()) m.value else ">${text(m.groupValues[1])}<"
        }.replace(Regex("<(p|a)\\b[^>]*>\\s*</\\1>"), "")
        return html.substring(0, at) + body
    }

    fun list(paragraphs: List<String>): List<String> = paragraphs.map(::text).filter { it.isNotBlank() }

    companion object {
        private const val URL = "(?:https?\\s*:\\s*/\\s*/\\s*(?:www\\s*\\.\\s*)?|www\\s*\\.\\s*)" +
            "[A-Za-z0-9_-]+(?:\\.[A-Za-z0-9_-]+)+(?:/[A-Za-z0-9_./?=&%#-]*[A-Za-z0-9_/])?"
        private const val PROMO = "(?:(?:xem|tải|đọc|download)(?:\\s+thêm)?(?:\\s+(?:nhiều\\s+)?(?:e-?book|sách|truyện))" +
            "(?:\\s+(?:miễn\\s+phí|hay))?(?:\\s+(?:tại|ở))?\\s*[:\\-]?\\s*)"
        private const val PAGE_NO = "(?:(?<![\\p{L}\\p{N}_/])\\d{1,4}\\s+)?"
        private const val VIET = "àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ"
        private val url = Regex("(?iu)$URL")
        private val ads = Regex("(?iu)$PAGE_NO$PROMO$URL")
        private val numberedUrl = Regex("(?iu)$PAGE_NO($URL)")
        private val ng = Regex("(?iu)(?<![\\p{L}\\p{N}_])([a-z$VIET]*[aeiouy$VIET]n)[69](?![\\p{L}\\p{N}_])")

        private fun domain(address: String) =
            address.lowercase().replace(Regex("\\s"), "").replace(Regex("^https?://|^www\\.|/.*$"), "")

        private fun key(line: String) = line.lowercase().replace(Regex("[^\\p{L}]+"), " ").trim()
    }
}
