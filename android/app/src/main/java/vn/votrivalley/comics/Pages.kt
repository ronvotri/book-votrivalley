package vn.votrivalley.comics

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ColorMatrix
import android.graphics.ColorMatrixColorFilter
import android.graphics.ImageDecoder
import android.graphics.Paint
import android.graphics.Rect
import android.graphics.pdf.PdfRenderer
import android.os.ParcelFileDescriptor
import java.io.ByteArrayOutputStream
import java.io.File
import java.net.URLDecoder
import java.nio.ByteBuffer
import java.util.zip.ZipFile
import kotlin.math.abs
import kotlin.math.roundToInt

private val IMAGE = Regex("(?i).*\\.(jpe?g|png|webp|bmp|gif)$")
val INPUT = Regex("(?i).*\\.(jpe?g|png|webp|bmp|gif|cbz|zip|pdf|epub)$")

/** Một trang nguồn: file ảnh, ảnh trong file nén (entry) hoặc trang PDF (pdfPage). */
data class Page(val label: String, val volume: String, val file: File, val entry: String? = null, val pdfPage: Int = -1,
                val size: Long = 0)

class Options(val small: Boolean = false, val gray: Boolean = false, val crop: Boolean = false, val split: Boolean = false,
              val rtl: Boolean = false, val webtoon: Boolean = false) {
    val short get() = if (small) 1264 else 1800
    val long get() = if (small) 1680 else 2560
    val quality get() = if (small) 78 else 92
}

private fun epubImages(zip: ZipFile): List<String> {
    fun text(name: String) = zip.getEntry(name)?.let { e -> zip.getInputStream(e).use { String(it.readBytes()) } }
    fun join(base: String, rel: String): String {
        val parts = base.split('/').dropLast(1).toMutableList()
        for (p in URLDecoder.decode(rel.replace("&amp;", "&").replace("+", "%2B"), "UTF-8").split('/')) {
            if (p == "..") parts.removeLastOrNull() else if (p != "." && p.isNotEmpty()) parts.add(p)
        }
        return parts.joinToString("/")
    }
    fun attr(tag: String, key: String) = Regex("\\b$key=\"([^\"]*)\"").find(tag)?.groupValues?.get(1) ?: ""
    val opf = Regex("full-path=\"([^\"]+)\"").find(text("META-INF/container.xml") ?: return emptyList())?.groupValues?.get(1)
        ?: return emptyList()
    val body = text(opf) ?: return emptyList()
    val items = Regex("<(?:opf:)?item\\s[^>]*>").findAll(body)
        .associate { attr(it.value, "id") to join(opf, attr(it.value, "href")) }
    val out = mutableListOf<String>()
    for (ref in Regex("<(?:opf:)?itemref\\s[^>]*>").findAll(body)) {
        val page = items[attr(ref.value, "idref")] ?: continue
        val html = text(page) ?: continue
        for (m in Regex("(?:src|xlink:href)=\"([^\"]+)\"").findAll(html)) {
            val image = join(page, m.groupValues[1])
            if (zip.getEntry(image) != null && IMAGE.matches(image) && out.lastOrNull() != image) out.add(image)
        }
    }
    return out
}

/** File đã chép vào máy → các trang. name: tên gốc; folder: tên tập nếu file nằm trong thư mục con đã chọn. */
fun expand(file: File, name: String, folder: String?, fallback: String): List<Page> {
    val stem = name.substringBeforeLast('.')
    return when (name.substringAfterLast('.').lowercase()) {
        "cbz", "zip", "epub" -> ZipFile(file).use { zip ->
            val all = zip.entries().asSequence().filter { !it.isDirectory }.map { it.name }.toList()
            var names = if (name.lowercase().endsWith(".epub")) epubImages(zip) else emptyList()
            if (names.isEmpty()) names = all.filter { IMAGE.matches(it) && !it.startsWith("__MACOSX") }.sortedWith(byPath)
            names.map { Page("$name › ${it.substringAfterLast('/')}", folder ?: stem, file, it,
                size = zip.getEntry(it)?.size ?: 0) }
        }
        "pdf" -> withPdf(file) { r ->
            (0 until r.pageCount).map { Page("$name › trang ${it + 1}", folder ?: stem, file, pdfPage = it,
                size = file.length() / r.pageCount) }
        }
        else -> if (IMAGE.matches(name)) listOf(Page(name, folder ?: fallback, file, size = file.length())) else emptyList()
    }
}

private fun <T> withPdf(file: File, block: (PdfRenderer) -> T): T =
    ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY).use { PdfRenderer(it).use(block) }

private fun bytes(page: Page): ByteArray? = when {
    page.pdfPage >= 0 -> null
    page.entry != null -> ZipFile(page.file).use { zip -> zip.getInputStream(zip.getEntry(page.entry)).use { it.readBytes() } }
    else -> page.file.readBytes()
}

private fun blank(w: Int, h: Int) = Bitmap.createBitmap(maxOf(1, w), maxOf(1, h), Bitmap.Config.ARGB_8888)

private fun draw(source: Bitmap, from: Rect, w: Int, h: Int, gray: Boolean = false): Bitmap {
    val out = blank(w, h)
    val paint = Paint(Paint.FILTER_BITMAP_FLAG or Paint.ANTI_ALIAS_FLAG)
    if (gray) paint.colorFilter = ColorMatrixColorFilter(ColorMatrix().apply { setSaturation(0f) })
    Canvas(out).apply {
        drawColor(Color.WHITE)  // nền trong suốt → trắng
        drawBitmap(source, from, Rect(0, 0, out.width, out.height), paint)
    }
    return out
}

private fun cut(b: Bitmap, x: Int, y: Int, w: Int, h: Int) = draw(b, Rect(x, y, x + w, y + h), w, h)

private fun decode(data: ByteArray): Bitmap =
    ImageDecoder.decodeBitmap(ImageDecoder.createSource(ByteBuffer.wrap(data))) { decoder, info, _ ->
        decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
        // ảnh quá lớn thì giảm ngay khi đọc để không hết bộ nhớ
        var sample = 1
        while (info.size.width.toLong() * info.size.height / (sample * sample) > 40_000_000) sample *= 2
        if (sample > 1) decoder.setTargetSampleSize(sample)
    }

private fun load(page: Page, data: ByteArray?): Bitmap = if (data != null) decode(data) else withPdf(page.file) { r ->
    r.openPage(page.pdfPage).use { sheet ->
        val scale = minOf(4f, 2600f / maxOf(sheet.width, sheet.height))
        val out = blank((sheet.width * scale).roundToInt(), (sheet.height * scale).roundToInt())
        out.eraseColor(Color.WHITE)
        sheet.render(out, null, null, PdfRenderer.Page.RENDER_MODE_FOR_PRINT)
        out
    }
}

private fun gray(color: Int) = (Color.red(color) * 299 + Color.green(color) * 587 + Color.blue(color) * 114) / 1000

/** Cắt viền trắng hoặc đen đều màu; giữ nguyên nếu cắt quá nhiều. */
private fun trim(b: Bitmap): Bitmap {
    if (b.width < 5 || b.height < 5) return b
    val corner = gray(b.getPixel(2, 2))
    if (corner in 26..229) return b
    val columns = IntArray(b.width)
    val rows = IntArray(b.height)
    val line = IntArray(b.width)
    for (y in 0 until b.height) {
        b.getPixels(line, 0, b.width, 0, y, b.width, 1)
        for (x in 0 until b.width) if (abs(gray(line[x]) - corner) > 30) {
            columns[x]++
            rows[y]++
        }
    }
    var left = columns.indexOfFirst { it > 2 }
    var top = rows.indexOfFirst { it > 2 }
    if (left < 0 || top < 0) return b
    var right = columns.indexOfLast { it > 2 } + 1
    var bottom = rows.indexOfLast { it > 2 } + 1
    if (right - left < b.width * .6 || bottom - top < b.height * .6) return b
    val pad = maxOf(4, b.width / 150)
    left = maxOf(0, left - pad)
    top = maxOf(0, top - pad)
    right = minOf(b.width, right + pad)
    bottom = minOf(b.height, bottom + pad)
    return if (right - left == b.width && bottom - top == b.height) b else cut(b, left, top, right - left, bottom - top)
}

/** Cắt dải webtoon dài, ưu tiên cắt ở dòng trống. */
private fun slices(b: Bitmap): List<Bitmap> {
    if (b.height <= b.width * 2.4) return listOf(b)
    val step = (b.width * 1.5).roundToInt()
    val line = IntArray(b.width)
    val out = mutableListOf<Bitmap>()
    var top = 0
    while (b.height - top > step * 1.3) {
        var at = top + step
        var y = top + step
        while (y > top + step * .65) {
            b.getPixels(line, 0, b.width, 0, y, b.width, 1)
            var low = 255
            var high = 0
            for (c in line) {
                val v = gray(c)
                low = minOf(low, v)
                high = maxOf(high, v)
            }
            if (high - low < 12) {
                at = y
                break
            }
            y -= 4
        }
        out.add(cut(b, 0, top, b.width, at - top))
        top = at
    }
    out.add(cut(b, 0, top, b.width, b.height - top))
    return out
}

private fun pieces(b: Bitmap, o: Options): List<Bitmap> {
    var parts = if (o.webtoon) slices(b) else listOf(b)
    if (o.split) parts = parts.flatMap { p ->
        if (p.width <= p.height * 1.15) listOf(p) else {
            val half = p.width / 2
            val two = listOf(cut(p, 0, 0, half, p.height), cut(p, half, 0, p.width - half, p.height))
            if (o.rtl) two.reversed() else two
        }
    }
    return parts
}

private fun compress(b: Bitmap, format: Bitmap.CompressFormat, quality: Int) =
    ByteArrayOutputStream().also { b.compress(format, quality, it) }.toByteArray()

class Part(val data: ByteArray, val width: Int, val height: Int)

private fun encode(source: Bitmap, o: Options, png: Int): Part {
    val b = if (o.crop) trim(source) else source
    val (maxW, maxH) = if (b.width > b.height) o.long to o.short else o.short to o.long
    val k = minOf(1f, maxW.toFloat() / b.width, maxH.toFloat() / b.height)
    val sized = draw(b, Rect(0, 0, b.width, b.height), (b.width * k).roundToInt(), (b.height * k).roundToInt(), o.gray)
    var data = compress(sized, Bitmap.CompressFormat.JPEG, if (k < 1) o.quality else 92)
    if (png > 0) {  // giữ PNG, trừ khi JPEG nhẹ hơn hẳn
        val lossless = compress(sized, Bitmap.CompressFormat.PNG, 100)
        if (data.size > lossless.size * .7 && (lossless.size <= png * 1.1 || lossless.size < data.size)) data = lossless
    }
    return Part(data, sized.width, sized.height)
}

class Rendered(val parts: List<Part>, val size: Long, val image: Bitmap)

/** Ảnh vừa khung và không phải sửa thì giữ nguyên byte gốc. whole: ảnh bìa, không cắt đôi. */
fun render(page: Page, o: Options, whole: Boolean = false): Rendered {
    val data = bytes(page)
    val image = load(page, data)
    val size = data?.size?.toLong() ?: page.size
    val split = if (whole) listOf(image) else pieces(image, o)
    val png = if (data != null && isPng(data)) data.size else 0
    var kept: Part? = null
    var keptGray = false
    if (png > 0) kept = Part(data!!, image.width, image.height)
    else if (data != null) jpegInfo(data)?.let {
        if (!it.rotated && (it.channels == 1 || it.channels == 3)) {
            kept = Part(data, it.width, it.height)
            keptGray = it.channels == 1
        }
    }
    val original = kept
    val untouched = original != null && split.size == 1 && split[0] === image && (!o.crop || trim(image) === image)
    val colorOk = !o.gray || keptGray
    if (untouched && colorOk && maxOf(original!!.width, original.height) <= o.long &&
        minOf(original.width, original.height) <= o.short) return Rendered(listOf(original), size, image)
    val parts = split.map { encode(it, o, png) }
    // thu nhỏ mà nặng hơn ảnh gốc thì giữ ảnh gốc
    if (untouched && colorOk && parts[0].data.size >= original!!.data.size) return Rendered(listOf(original), size, image)
    return Rendered(parts, size, image)
}

/** Ghép truyện: giữ nguyên ảnh JPEG/PNG, chỉ nén lại khi buộc phải. */
fun keep(page: Page): Part {
    val data = bytes(page)
    if (data != null) {
        val info = jpegInfo(data)
        if (info != null && !info.rotated && info.channels != 4) return Part(data, info.width, info.height)
    }
    val image = load(page, data)
    if (data != null && isPng(data)) return Part(data, image.width, image.height)
    return Part(compress(image, Bitmap.CompressFormat.JPEG, 90), image.width, image.height)
}

/** PDF chỉ nhúng JPEG: trang PNG được đổi sang JPEG chất lượng cao. */
fun asJpeg(done: Done): ByteArray {
    val data = done.file.readBytes()
    if (!isPng(data)) return data
    val image = decode(data)
    return compress(draw(image, Rect(0, 0, image.width, image.height), image.width, image.height),
        Bitmap.CompressFormat.JPEG, 95)
}
