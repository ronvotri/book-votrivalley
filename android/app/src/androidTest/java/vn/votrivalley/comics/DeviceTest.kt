package vn.votrivalley.comics

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.pdf.PdfRenderer
import android.os.ParcelFileDescriptor
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import java.util.zip.ZipFile

@RunWith(AndroidJUnit4::class)
class DeviceTest {
    private val context = InstrumentationRegistry.getInstrumentation().targetContext

    @Test fun appOpens() {
        ActivityScenario.launch(MainActivity::class.java).close()
    }

    private fun image(name: String, format: Bitmap.CompressFormat): Page {
        val bitmap = Bitmap.createBitmap(800, 1200, Bitmap.Config.ARGB_8888)
        Canvas(bitmap).apply {
            drawColor(Color.WHITE)
            drawCircle(400f, 600f, 250f, Paint().apply { color = Color.RED })
        }
        val file = File(context.cacheDir, name)
        file.outputStream().use { bitmap.compress(format, 90, it) }
        return Page(name, name.substringBeforeLast('.'), file, size = file.length())
    }

    @Test fun convertsThenMerges() {
        val pages = listOf(image("a.jpg", Bitmap.CompressFormat.JPEG), image("b.png", Bitmap.CompressFormat.PNG))
        val engine = Engine(context.cacheDir)
        val result = engine.convert(pages, "thu", listOf("cbz", "epub", "pdf"), Options(), TOC) { _, _ -> }
        assertEquals(emptyList<String>(), result.skipped)
        val pdf = result.files.first { it.extension == "pdf" }
        ParcelFileDescriptor.open(pdf, ParcelFileDescriptor.MODE_READ_ONLY).use { PdfRenderer(it).use { r -> assertEquals(2, r.pageCount) } }
        // ảnh đã vừa khung phải được giữ nguyên byte
        val cbz = result.files.first { it.extension == "cbz" }
        ZipFile(cbz).use { zip ->
            val entry = zip.entries().asSequence().first { it.name.endsWith(".jpg") }
            assertTrue(zip.getInputStream(entry).readBytes().contentEquals(pages[0].file.readBytes()))
        }
        val copy = File(context.cacheDir, "tap.cbz").apply { cbz.copyTo(this, true) }
        val epub = File(context.cacheDir, "tap.epub").apply { result.files.first { it.extension == "epub" }.copyTo(this, true) }
        val books = listOf("Tap 1" to expand(copy, "tap.cbz", null, "x"), "Tap 2" to expand(epub, "tap.epub", null, "x"))
        assertEquals(listOf(2, 2), books.map { it.second.size })
        val merged = engine.merge(books, "ghep", listOf("cbz"), true, false) { _, _ -> }
        ZipFile(merged.files[0]).use { zip -> assertEquals(5, zip.size()) }
        // đổi trắng đen, thu nhỏ
        val small = engine.convert(pages, "nho", listOf("cbz"), Options(small = true, gray = true, crop = true), JOINED) { _, _ -> }
        assertTrue(small.files[0].length() > 0)
    }
}
