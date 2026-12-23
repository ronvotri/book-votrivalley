package vn.votrivalley.ocrsach

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.pdf.PdfRenderer
import android.os.ParcelFileDescriptor
import com.googlecode.tesseract.android.TessBaseAPI
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.zip.ZipFile

/** Phần chạy trên Android: đọc trang, OCR, ghép file. */
class Engine(private val context: Context) {
    private fun dataDir(): String {
        val file = File(context.filesDir, "tessdata/vie.traineddata")
        if (!file.exists()) {
            file.parentFile!!.mkdirs()
            val part = File(file.path + ".part")
            context.assets.open("tessdata/vie.traineddata").use { i -> part.outputStream().use { i.copyTo(it) } }
            check(part.renameTo(file)) { "Không chép được dữ liệu tiếng Việt." }
        }
        return context.filesDir.path
    }

    fun <T> withOcr(block: (TessBaseAPI) -> T): T {
        val api = TessBaseAPI()
        check(api.init(dataDir(), "vie")) { "Không khởi tạo được OCR." }
        api.pageSegMode = TessBaseAPI.PageSegMode.PSM_SINGLE_COLUMN
        try {
            return block(api)
        } finally {
            api.recycle()
        }
    }

    fun read(api: TessBaseAPI, page: Bitmap): Pair<String, Int> {
        api.setImage(page)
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

    fun convert(file: File, isPdf: Boolean, title: String, progress: (Int, Int) -> Unit): List<File> {
        val texts = mutableListOf<String>()
        val pictures = mutableSetOf<Int>()
        val images = File(context.cacheDir, "pages").apply { deleteRecursively(); mkdirs() }
        withOcr { api ->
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
        val chapters = Cleaner.chapters(texts, pictures)
        val out = output()
        val txt = File(out, "$title.txt").apply { writeText(Cleaner.toText(title, chapters)) }
        val epub = File(out, "$title.epub")
        epub.outputStream().use { s -> Epub.write(s, title, chapters) { File(images, "$it.jpg").readBytes() } }
        val pdf = File(out, "$title.pdf")
        writePdf(pdf, chapters) { File(images, "$it.jpg").readBytes() }
        images.deleteRecursively()
        return listOf(epub, txt, pdf)
    }

    /** sources: (tên gốc, file tạm). */
    fun merge(sources: List<Pair<String, File>>, title: String, progress: (Int, Int) -> Unit): List<File> {
        val out = output()
        val epub = File(out, "$title.epub")
        val text = StringBuilder("\uFEFF")
        var skipped = false
        val chapters = mutableListOf<Chapter>()
        EpubWriter(epub.outputStream(), title).use { w ->
            sources.forEachIndexed { n, (name, file) ->
                progress(n, sources.size)
                val label = name.substringBeforeLast('.')
                text.append("===== $label =====\n\n")
                when (name.substringAfterLast('.').lowercase()) {
                    "epub" -> {
                        Epub.append(w, file, "b$n/", label)
                        val parts = Epub.text(file)
                        parts.forEach { text.append(it).append("\n\n") }
                        chapters.add(Chapter(label, parts.map { Block("p", it) }.toMutableList()))
                    }
                    "txt" -> {
                        val raw = file.readText().removePrefix("\uFEFF").replace("\r\n", "\n")
                        val split = if (Regex("\n\\s*\n").containsMatchIn(raw)) Regex("\n\\s*\n") else Regex("\n")
                        val body = raw.split(split).filter { it.isNotBlank() }
                            .joinToString("") { "<p>${esc(it.trim())}</p>" }
                        w.chapter("b$n/text.xhtml", label, "<h1>${esc(label)}</h1>$body")
                        w.entry(label, "b$n/text.xhtml")
                        text.append(raw.trim()).append("\n\n")
                        chapters.add(Chapter(label, raw.split(split).filter { it.isNotBlank() }
                            .map { Block("p", it.trim()) }.toMutableList()))
                    }
                    "pdf" -> withPdf(file) { r ->
                        val body = StringBuilder("<h1>${esc(label)}</h1>")
                        for (i in 0 until r.pageCount) {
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
        }
        if (skipped) return listOf(epub)  // PDF chỉ có ảnh trong EPUB, TXT sẽ thiếu nên không xuất
        val pdf = File(out, "$title.pdf")
        writePdf(pdf, chapters) { ByteArray(0) }
        return listOf(epub, File(out, "$title.txt").apply { writeText(text.toString()) }, pdf)
    }

    private fun output() = File(context.cacheDir, "out").apply { deleteRecursively(); mkdirs() }
}
