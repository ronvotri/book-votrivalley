package vn.votrivalley.comics

import java.io.File
import java.io.OutputStream
import java.util.UUID
import java.util.zip.CRC32
import java.util.zip.Deflater
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

/** Một trang đã xử lý, nằm trong bộ nhớ tạm. */
class Done(val file: File, val width: Int, val height: Int)

/** Mốc đầu mỗi tập: (vị trí trang, tên tập). */
typealias Marks = List<Pair<Int, String>>

/** Sắp 2 đứng trước 10. */
val natural = Comparator<String> { a, b ->
    val x = Regex("\\d+|\\D+").findAll(a.lowercase()).map { it.value }.toList()
    val y = Regex("\\d+|\\D+").findAll(b.lowercase()).map { it.value }.toList()
    var result = 0
    var i = 0
    while (result == 0 && i < minOf(x.size, y.size)) {
        result = if (x[i][0].isDigit() && y[i][0].isDigit()) x[i].toBigInteger().compareTo(y[i].toBigInteger())
        else x[i].compareTo(y[i])
        i++
    }
    if (result != 0) result else x.size - y.size
}

/** So đường dẫn theo từng cấp thư mục. */
val byPath = Comparator<String> { a, b ->
    val x = a.split('/')
    val y = b.split('/')
    var result = 0
    var i = 0
    while (result == 0 && i < minOf(x.size, y.size)) {
        result = natural.compare(x[i], y[i])
        i++
    }
    if (result != 0) result else x.size - y.size
}

fun safe(name: String) = name.replace(Regex("[\\\\/:*?\"<>|]+"), " ").trim(' ', '.').ifEmpty { "Truyện" }

private fun esc(s: String) = s.filter { it >= ' ' }.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    .replace("\"", "&quot;")

fun isPng(data: ByteArray) = data.size > 8 && data[0] == 0x89.toByte() && data[1] == 'P'.code.toByte()

class Jpeg(val width: Int, val height: Int, val channels: Int, val rotated: Boolean)

/** Kích thước, số kênh màu và hướng EXIF của một JPEG; null nếu không phải JPEG. */
fun jpegInfo(data: ByteArray): Jpeg? {
    fun at(i: Int) = data[i].toInt() and 0xff
    if (data.size < 4 || at(0) != 0xff || at(1) != 0xd8) return null
    var rotated = false
    var i = 2
    while (i + 9 < data.size) {
        if (at(i) != 0xff) {
            i++
            continue
        }
        val marker = at(i + 1)
        val size = at(i + 2) * 256 + at(i + 3)
        if (marker == 0xe1 && at(i + 4) == 'E'.code && at(i + 5) == 'x'.code) {
            val t = i + 10
            val little = at(t) == 'I'.code
            fun u16(p: Int) = if (p + 1 >= data.size) 0 else if (little) at(p) + at(p + 1) * 256 else at(p) * 256 + at(p + 1)
            val ifd = t + if (little) u16(t + 4) else u16(t + 6)
            for (k in 0 until u16(ifd)) if (u16(ifd + 2 + k * 12) == 0x112) rotated = u16(ifd + 10 + k * 12) > 1
        }
        if (marker in 0xc0..0xcf && marker != 0xc4 && marker != 0xc8 && marker != 0xcc) {
            return Jpeg(at(i + 7) * 256 + at(i + 8), at(i + 5) * 256 + at(i + 6), at(i + 9), rotated)
        }
        i += 2 + size
    }
    return null
}

private fun number(n: Int) = n.toString().padStart(4, '0')

private fun sections(total: Int, marks: Marks) = marks.mapIndexed { k, m ->
    Triple(m.second, m.first, if (k + 1 < marks.size) marks[k + 1].first else total)
}

private class Zip(out: OutputStream) : AutoCloseable {
    private val zip = ZipOutputStream(out.buffered()).apply { setLevel(Deflater.NO_COMPRESSION) }  // ảnh đã nén sẵn

    fun stored(name: String, data: ByteArray) {
        val entry = ZipEntry(name)
        entry.method = ZipEntry.STORED
        entry.size = data.size.toLong()
        entry.crc = CRC32().apply { update(data) }.value
        zip.putNextEntry(entry)
        zip.write(data)
        zip.closeEntry()
    }

    fun put(name: String, data: ByteArray) {
        zip.putNextEntry(ZipEntry(name))
        zip.write(data)
        zip.closeEntry()
    }

    fun text(name: String, value: String) = put(name, value.toByteArray())

    override fun close() = zip.close()
}

fun writeCbz(out: OutputStream, pages: List<Done>, title: String, rtl: Boolean, marks: Marks = emptyList()) {
    Zip(out).use { zip ->
        val folders = if (marks.size > 1) sections(pages.size, marks).mapIndexed { k, s ->
            Triple("${(k + 1).toString().padStart(2, '0')} ${safe(s.first)}/", s.second, s.third)
        } else listOf(Triple("", 0, pages.size))
        for ((folder, start, end) in folders) for (i in start until end) {
            zip.put("$folder${number(i + 1)}.${pages[i].file.extension}", pages[i].file.readBytes())
        }
        val manga = if (rtl) "<Manga>YesAndRightToLeft</Manga>" else ""
        zip.text("ComicInfo.xml", "<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<ComicInfo><Title>${esc(title)}</Title>" +
            "<PageCount>${pages.size}</PageCount>$manga</ComicInfo>")
    }
}

/** EPUB 3 dạng trang cố định. */
fun writeEpub(out: OutputStream, pages: List<Done>, title: String, rtl: Boolean, marks: Marks = emptyList()) {
    val t = esc(title)
    fun xhtml(head: String, body: String) = "<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<!DOCTYPE html>\n" +
        "<html xmlns=\"http://www.w3.org/1999/xhtml\" xmlns:epub=\"http://www.idpf.org/2007/ops\"><head><meta charset=\"utf-8\"/>" +
        "<title>$t</title>$head</head><body${if (head.isEmpty()) "" else " style=\"margin:0;padding:0\""}>$body</body></html>"
    Zip(out).use { zip ->
        zip.stored("mimetype", "application/epub+zip".toByteArray())
        zip.text("META-INF/container.xml", "<?xml version=\"1.0\"?><container version=\"1.0\" " +
            "xmlns=\"urn:oasis:names:tc:opendocument:xmlns:container\"><rootfiles><rootfile full-path=\"OEBPS/content.opf\" " +
            "media-type=\"application/oebps-package+xml\"/></rootfiles></container>")
        val manifest = StringBuilder()
        val spine = StringBuilder()
        pages.forEachIndexed { i, page ->
            val n = number(i + 1)
            val image = "$n.${page.file.extension}"
            val mime = if (page.file.extension == "png") "image/png" else "image/jpeg"
            zip.put("OEBPS/img/$image", page.file.readBytes())
            zip.text("OEBPS/p/$n.xhtml", xhtml("<meta name=\"viewport\" content=\"width=${page.width}, height=${page.height}\"/>",
                "<img src=\"../img/$image\" alt=\"${i + 1}\" style=\"width:${page.width}px;height:${page.height}px;display:block\"/>"))
            val cover = if (i == 0) " properties=\"cover-image\"" else ""
            manifest.append("<item id=\"i$n\" href=\"img/$image\" media-type=\"$mime\"$cover/>")
                .append("<item id=\"p$n\" href=\"p/$n.xhtml\" media-type=\"application/xhtml+xml\"/>")
            spine.append("<itemref idref=\"p$n\"/>")
        }
        val toc = if (marks.size > 1) marks else listOf(0 to title)
        zip.text("OEBPS/nav.xhtml", xhtml("", "<nav epub:type=\"toc\"><ol>" + toc.joinToString("") {
            "<li><a href=\"p/${number(it.first + 1)}.xhtml\">${esc(it.second)}</a></li>"
        } + "</ol></nav>"))
        zip.text("OEBPS/content.opf", "<?xml version=\"1.0\" encoding=\"utf-8\"?><package xmlns=\"http://www.idpf.org/2007/opf\" " +
            "version=\"3.0\" unique-identifier=\"id\"><metadata xmlns:dc=\"http://purl.org/dc/elements/1.1/\">" +
            "<dc:identifier id=\"id\">urn:uuid:${UUID.randomUUID()}</dc:identifier><dc:title>$t</dc:title>" +
            "<dc:language>vi</dc:language><meta property=\"dcterms:modified\">2026-01-01T00:00:00Z</meta>" +
            "<meta property=\"rendition:layout\">pre-paginated</meta><meta property=\"rendition:spread\">landscape</meta>" +
            "<meta name=\"cover\" content=\"i0001\"/></metadata><manifest><item id=\"nav\" href=\"nav.xhtml\" " +
            "media-type=\"application/xhtml+xml\" properties=\"nav\"/>$manifest</manifest>" +
            "<spine page-progression-direction=\"${if (rtl) "rtl" else "ltr"}\">$spine</spine></package>")
    }
}

private fun utf16(s: String) = "FEFF" + s.map { it.code.toString(16).padStart(4, '0') }.joinToString("")

/** PDF nhúng thẳng JPEG, không nén lại. jpeg: trả về byte JPEG của một trang. */
fun writePdf(out: OutputStream, pages: List<Done>, title: String, rtl: Boolean, marks: Marks = emptyList(),
             jpeg: (Done) -> ByteArray = { it.file.readBytes() }) {
    val offsets = sortedMapOf<Int, Long>()
    var length = 0L
    val stream = out.buffered()
    fun push(data: ByteArray) {
        stream.write(data)
        length += data.size
    }
    fun line(text: String) = push(text.toByteArray(Charsets.ISO_8859_1))
    fun obj(n: Int, body: String, data: ByteArray? = null) {
        offsets[n] = length
        line("$n 0 obj\n$body\n")
        if (data != null) {
            line("stream\n")
            push(data)
            line("\nendstream\n")
        }
        line("endobj\n")
    }
    line("%PDF-1.5\n")
    val toc = if (marks.size > 1) marks else emptyList()
    val first = 4 + 3 * pages.size
    val direction = if (rtl) " /ViewerPreferences << /Direction /R2L >>" else ""
    val outline = if (toc.isEmpty()) "" else " /Outlines $first 0 R /PageMode /UseOutlines"
    obj(1, "<< /Type /Catalog /Pages 2 0 R$direction$outline >>")
    obj(2, "<< /Type /Pages /Count ${pages.size} /Kids [${pages.indices.joinToString(" ") { "${4 + 3 * it} 0 R" }}] >>")
    obj(3, "<< /Title <${utf16(title)}> >>")
    pages.forEachIndexed { i, page ->
        val data = jpeg(page)
        val info = jpegInfo(data) ?: error("Không đọc được ảnh nào.")
        val n = 4 + 3 * i
        val w = info.width * 48 / 100.0  // 150 dpi
        val h = info.height * 48 / 100.0
        val draw = "q $w 0 0 $h 0 0 cm /Im Do Q".toByteArray()
        obj(n, "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 $w $h] /Contents ${n + 1} 0 R " +
            "/Resources << /XObject << /Im ${n + 2} 0 R >> >> >>")
        obj(n + 1, "<< /Length ${draw.size} >>", draw)
        val space = if (info.channels == 1) "/DeviceGray" else "/DeviceRGB"
        obj(n + 2, "<< /Type /XObject /Subtype /Image /Width ${info.width} /Height ${info.height} /ColorSpace $space " +
            "/BitsPerComponent 8 /Filter /DCTDecode /Length ${data.size} >>", data)
    }
    if (toc.isNotEmpty()) {
        obj(first, "<< /Type /Outlines /First ${first + 1} 0 R /Last ${first + toc.size} 0 R /Count ${toc.size} >>")
        toc.forEachIndexed { k, mark ->
            val n = first + 1 + k
            val prev = if (k > 0) " /Prev ${n - 1} 0 R" else ""
            val next = if (k + 1 < toc.size) " /Next ${n + 1} 0 R" else ""
            obj(n, "<< /Title <${utf16(mark.second)}> /Parent $first 0 R$prev$next /Dest [${4 + 3 * mark.first} 0 R /Fit] >>")
        }
    }
    val start = length
    val total = offsets.size + 1
    line("xref\n0 $total\n0000000000 65535 f \n")
    for (offset in offsets.values) line("${offset.toString().padStart(10, '0')} 00000 n \n")
    line("trailer\n<< /Size $total /Root 1 0 R /Info 3 0 R >>\nstartxref\n$start\n%%EOF\n")
    stream.flush()
}

// ---------- Chia tập thông minh ----------
const val TARGET = 700L * 1024 * 1024  // mỗi file cỡ này thì máy đọc sách còn mở nhanh

fun suggestEach(sizes: List<Long>): Int =
    maxOf(1L, TARGET / maxOf(1L, sizes.sum() / maxOf(1, sizes.size))).toInt()

fun span(a: Int, b: Int) = if (b > a) "$a-$b" else "$a"

/** Gộp mỗi `each` tập thành một phần: (từ tập, đến tập) đếm từ 1, kèm các trang. */
fun <T> bundle(volumes: List<List<T>>, each: Int): List<Pair<Pair<Int, Int>, List<T>>> =
    volumes.chunked(maxOf(1, each)).mapIndexed { k, part ->
        val from = k * maxOf(1, each) + 1
        (from to from + part.size - 1) to part.flatten()
    }
