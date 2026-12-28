package vn.votrivalley.ocrsach

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.RectF
import android.graphics.Color
import android.graphics.pdf.PdfRenderer
import android.os.ParcelFileDescriptor
import com.googlecode.tesseract.android.TessBaseAPI
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.zip.ZipFile

/** Phần chạy trên Android: đọc trang, OCR, ghép file. */
class Engine(private val context: Context) {
    private fun dataDir(lang: String): String {
        val file = File(context.filesDir, "tessdata/$lang.traineddata")
        if (!file.exists()) {
            file.parentFile!!.mkdirs()
            val part = File(file.path + ".part")
            context.assets.open("tessdata/$lang.traineddata").use { i -> part.outputStream().use { i.copyTo(it) } }
            check(part.renameTo(file)) { "Không chép được dữ liệu nhận dạng." }
        }
        return context.filesDir.path
    }

    fun <T> withOcr(lang: String = "vie", block: (TessBaseAPI) -> T): T {
        val api = TessBaseAPI()
        check(api.init(dataDir(lang), lang)) { "Không khởi tạo được OCR." }
        api.pageSegMode = TessBaseAPI.PageSegMode.PSM_SINGLE_COLUMN
        try {
            return block(api)
        } finally {
            api.recycle()
        }
    }

    /** Hạ chữ đầu đoạn in to xuống cỡ chữ thường; trang không có thì giữ nguyên. */
    private fun fixDropCaps(page: Bitmap): Bitmap {
        val w = 800
        val k = page.width.toFloat() / w
        val h = maxOf(1, Math.round(page.height / k))
        val small = Bitmap.createScaledBitmap(page, w, h, true)
        val pixels = IntArray(w * h)
        small.getPixels(pixels, 0, w, 0, 0, w, h)
        val mask = BooleanArray(w * h) {
            val c = pixels[it]
            0.299 * Color.red(c) + 0.587 * Color.green(c) + 0.114 * Color.blue(c) < 140
        }
        val found = DropCap.find(DropCap.boxes(mask, w, h))
        if (found.isEmpty()) return page
        val out = page.copy(Bitmap.Config.ARGB_8888, true)
        val canvas = Canvas(out)
        val white = Paint().apply { color = Color.WHITE }
        for (f in found) {
            val from = android.graphics.Rect(
                maxOf(0, Math.round(f.box.x0 * k) - 2), maxOf(0, Math.round(f.box.y0 * k) - 2),
                minOf(page.width, Math.round(f.box.x1 * k) + 2), minOf(page.height, Math.round(f.box.y1 * k) + 2))
            val height = maxOf(1f, f.cap * k)
            val width = maxOf(1f, from.width() * height / from.height())
            val left = maxOf(0f, f.left * k - width - maxOf(1f, k))
            canvas.drawRect(from, white)
            canvas.drawBitmap(page, from, RectF(left, f.base * k - height, left + width, f.base * k),
                Paint(Paint.FILTER_BITMAP_FLAG))
        }
        return out
    }

    fun read(api: TessBaseAPI, page: Bitmap): Pair<String, Int> {
        api.setImage(fixDropCaps(page))
        val result = (api.utF8Text ?: "") to api.meanConfidence()
        api.clear()
        return result
    }

    private fun jpeg(bitmap: Bitmap): ByteArray {
        val width = minOf(900, bitmap.width)
        val small = Bitmap.createScaledBitmap(bitmap, width, bitmap.height * width / bitmap.width, true)
        return ByteArrayOutputStream().also { small.compress(Bitmap.CompressFormat.JPEG, 80, it) }.toByteArray()
    }

    private fun render(renderer: PdfRenderer, i: Int): Bitmap = renderer.openPage(i).use { page ->
        val width = 1600
        val bitmap = Bitmap.createBitmap(width, width * page.height / page.width, Bitmap.Config.ARGB_8888)
        bitmap.eraseColor(Color.WHITE)
        page.render(bitmap, null, null, PdfRenderer.Page.RENDER_MODE_FOR_PRINT)
        bitmap
    }

    private fun <T> withPdf(file: File, block: (PdfRenderer) -> T): T =
        ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY).use { fd -> PdfRenderer(fd).use(block) }

    private fun scale(b: Bitmap): Bitmap =
        if (b.width in 1400..2400) b else Bitmap.createScaledBitmap(b, 1600, b.height * 1600 / b.width, true)

    /** Gọi block cho từng trang ảnh của PDF hoặc EPUB scan. */
    private fun pages(file: File, isPdf: Boolean, block: (Int, Int, Bitmap) -> Unit) {
        if (file.isDirectory) {
            val images = file.listFiles()!!.sortedBy { it.name }
            check(images.isNotEmpty()) { "Thư mục không có ảnh." }
            images.forEachIndexed { i, f ->
                block(i, images.size, scale(BitmapFactory.decodeFile(f.path) ?: error("Không đọc được ảnh ${f.name}")))
            }
        } else if (isPdf) withPdf(file) { r -> for (i in 0 until r.pageCount) block(i, r.pageCount, render(r, i)) }
        else ZipFile(file).use { zip ->
            val paths = Epub.imagePaths(zip)
            check(paths.isNotEmpty()) { "EPUB này không có ảnh trang (có thể đã là sách chữ)." }
            paths.forEachIndexed { i, path ->
                val data = Epub.read(zip, path)
                val bitmap = BitmapFactory.decodeByteArray(data, 0, data.size) ?: error("Không đọc được ảnh $path")
                block(i, paths.size, scale(bitmap))
            }
        }
    }

    /** Đưa ảnh về đúng khổ sách (theo [like]), thêm viền thay vì cắt. */
    fun prepareCover(file: File, like: ByteArray?): ByteArray {
        val image = BitmapFactory.decodeFile(file.path) ?: error("Không đọc được ảnh bìa. Hãy chọn JPG hoặc PNG.")
        val size = like?.let { BitmapFactory.decodeByteArray(it, 0, it.size) }?.takeIf { it.height > it.width }
        val height = (size?.height ?: 1800).coerceIn(1600, 2400)
        val width = if (size == null) height * 2 / 3 else size.width * height / size.height
        val out = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
        val canvas = Canvas(out)
        canvas.drawColor(Color.WHITE)
        if (!image.hasAlpha()) canvas.drawColor(image.getPixel(0, 0))
        val k = minOf(width.toFloat() / image.width, height.toFloat() / image.height)
        val left = (width - image.width * k) / 2
        val top = (height - image.height * k) / 2
        canvas.drawBitmap(image, null, RectF(left, top, left + image.width * k, top + image.height * k),
            Paint(Paint.FILTER_BITMAP_FLAG))
        return ByteArrayOutputStream().also { out.compress(Bitmap.CompressFormat.JPEG, 90, it) }.toByteArray()
    }

    private fun sourceCover(name: String, file: File): ByteArray? = when (name.substringAfterLast('.').lowercase()) {
        "epub" -> Epub.cover(file)
        "pdf" -> withPdf(file) { jpeg(render(it, 0)) }
        else -> null
    }

    fun convert(file: File, isPdf: Boolean, title: String, newCover: File? = null,
                rules: Rules? = null, lang: String = "vie", progress: (Int, Int) -> Unit): List<File> {
        val texts = mutableListOf<String>()
        val pictures = mutableSetOf<Int>()
        val images = File(context.cacheDir, "pages").apply { deleteRecursively(); mkdirs() }
        withOcr(lang) { api ->
            pages(file, isPdf) { i, total, bitmap ->
                val (text, confidence) = read(api, bitmap)
                texts.add(text)
                // bìa và trang đọc không rõ: giữ nguyên ảnh
                if (i == 0 || (confidence < 62 && text.isNotBlank())) {
                    pictures.add(i)
                    File(images, "$i.jpg").writeBytes(jpeg(bitmap))
                }
                progress(i + 1, total)
            }
        }
        // rules == null: không làm sạch
        val body0 = if (rules == null) texts else {
            val lines = texts.map { it.lines() }
            val tidy = Tidy(rules, lines)
            lines.map { page ->
                page.mapNotNull { if (it.isBlank()) it else tidy.text(it).ifBlank { null } }.joinToString("\n")
            }
        }
        val chapters = Cleaner.chapters(body0, pictures)
        val first = File(images, "0.jpg")
        if (newCover != null) first.writeBytes(prepareCover(newCover, first.readBytes()))
        val cover = first.readBytes()
        // trong EPUB, trang bìa đã có riêng nên bỏ ảnh trang đầu khỏi nội dung
        val body = chapters.map { c ->
            Chapter(c.title, c.blocks.filterNot { it.kind == "img" && it.text == "0" }.toMutableList())
        }.filter { it.blocks.isNotEmpty() }
        val out = output()
        val txt = File(out, "$title.txt").apply { writeText(Cleaner.toText(title, chapters)) }
        val epub = File(out, "$title.epub")
        epub.outputStream().use { s -> Epub.write(s, title, body, cover, if (lang == "eng") "en" else "vi") { File(images, "$it.jpg").readBytes() } }
        val pdf = File(out, "$title.pdf")
        writePdf(pdf, chapters) { File(images, "$it.jpg").readBytes() }
        images.deleteRecursively()
        return listOf(epub, txt, pdf)
    }

    /** sources: (tên gốc, file tạm). */
    /** mode: "book" (bìa quyển thứ index), "new" (chèn bìa mới) hoặc "replace" (bỏ bìa cũ). */
    fun merge(sources: List<Pair<String, File>>, title: String, mode: String = "book", index: Int = 0,
              newCover: File? = null, rules: Rules? = null, parts: Boolean = true,
              progress: (Int, Int) -> Unit): List<File> {
        val strip = mode == "replace"
        val tidy = rules?.let { Tidy(it, sourcePages(sources)) }
        fun clean(list: List<String>) = tidy?.list(list) ?: list
        val art = if (mode == "book") {
            val (name, file) = sources[index]
            sourceCover(name, file).also { check(it != null || index == 0) { "Quyển đã chọn không có ảnh bìa." } }
        } else {
            val like = sources.firstNotNullOfOrNull { sourceCover(it.first, it.second) }
            prepareCover(newCover ?: error("Hãy chọn ảnh bìa mới."), like)
        }
        val out = output()
        val epub = File(out, "$title.epub")
        val text = StringBuilder("\uFEFF")
        var skipped = false
        val chapters = mutableListOf<Chapter>()
        EpubWriter(epub.outputStream(), title).use { w ->
            art?.let { w.cover(it) }
            sources.forEachIndexed { n, (name, file) ->
                progress(n, sources.size)
                val label = name.substringBeforeLast('.')
                if (parts) text.append("===== $label =====\n\n")
                when (name.substringAfterLast('.').lowercase()) {
                    "epub" -> {
                        Epub.append(w, file, "b$n/", label, strip, tidy)
                        val lines = clean(Epub.text(file))
                        lines.forEach { text.append(it).append("\n\n") }
                        chapters.add(Chapter(label, lines.map { Block("p", it) }.toMutableList()))
                    }
                    "txt" -> {
                        val raw = file.readText().removePrefix("\uFEFF").replace("\r\n", "\n")
                        val split = if (Regex("\n\\s*\n").containsMatchIn(raw)) Regex("\n\\s*\n") else Regex("\n")
                        val lines = clean(raw.split(split).map { it.trim() }.filter { it.isNotEmpty() })
                        val body = lines.joinToString("") { "<p>${esc(it)}</p>" }
                        val heading = if (parts) "<h1>${esc(label)}</h1>" else ""
                        w.chapter("b$n/text.xhtml", label, heading + body)
                        w.entry(label, "b$n/text.xhtml")
                        text.append(if (tidy == null) raw.trim() else lines.joinToString("\n\n")).append("\n\n")
                        chapters.add(Chapter(label, lines.map { Block("p", it) }.toMutableList()))
                    }
                    "pdf" -> withPdf(file) { r ->
                        val body = StringBuilder(if (parts) "<h1>${esc(label)}</h1>" else "")
                        for (i in (if (strip) 1 else 0) until r.pageCount) {
                            w.add("b$n/p$i.jpg", jpeg(render(r, i)), "image/jpeg")
                            body.append("<div><img src=\"p$i.jpg\" alt=\"Trang ${i + 1}\" style=\"max-width:100%\"/></div>")
                        }
                        w.chapter("b$n/text.xhtml", label, body.toString())
                        w.entry(label, "b$n/text.xhtml")
                        skipped = true
                    }
                    else -> error("Không hỗ trợ: $name")
                }
            }
            if (!parts && sources.size > 1) w.single(title)
        }
        if (skipped) return listOf(epub)  // PDF chỉ có ảnh trong EPUB, TXT sẽ thiếu nên không xuất
        val pdf = File(out, "$title.pdf")
        val whole = if (parts) chapters else listOf(Chapter(title, chapters.flatMap { it.blocks }.toMutableList()))
        writePdf(pdf, whole) { ByteArray(0) }
        return listOf(epub, File(out, "$title.txt").apply { writeText(text.toString()) }, pdf)
    }

    /** Các "trang" chữ của file nguồn, để nhận ra dòng và địa chỉ web lặp lại. */
    private fun sourcePages(sources: List<Pair<String, File>>): List<List<String>> = sources.flatMap { (name, file) ->
        when (name.substringAfterLast('.').lowercase()) {
            "epub" -> Epub.pages(file)
            "txt" -> file.readText().lines().chunked(15)
            else -> emptyList()
        }
    }

    private fun output() = File(context.cacheDir, "out").apply { deleteRecursively(); mkdirs() }
}
