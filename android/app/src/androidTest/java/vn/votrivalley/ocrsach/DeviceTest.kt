package vn.votrivalley.ocrsach

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.pdf.PdfDocument
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File

@RunWith(AndroidJUnit4::class)
class DeviceTest {
    private val context = InstrumentationRegistry.getInstrumentation().targetContext
    private val line = "Xin chào các bạn đọc sách"
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { textSize = 40f; color = Color.BLACK }

    @Test fun appOpens() {
        ActivityScenario.launch(MainActivity::class.java).close()
    }

    @Test fun readsVietnameseFromPdf() {
        val pdf = File(context.cacheDir, "test.pdf")
        val doc = PdfDocument()
        val page = doc.startPage(PdfDocument.PageInfo.Builder(600, 400, 1).create())
        page.canvas.drawColor(Color.WHITE)
        page.canvas.drawText(line, 40f, 200f, paint)
        doc.finishPage(page)
        pdf.outputStream().use { doc.writeTo(it) }
        doc.close()
        val files = Engine(context).convert(pdf, true, "thu") { _, _ -> }
        assertTrue(files.all { it.length() > 0 })
        assertTrue(files.any { it.extension == "pdf" })
        val bitmap = Bitmap.createBitmap(900, 200, Bitmap.Config.ARGB_8888)
        Canvas(bitmap).apply { drawColor(Color.WHITE); drawText(line, 40f, 120f, paint) }
        val engine = Engine(context)
        val text = engine.withOcr { engine.read(it, bitmap).first }
        assertTrue(text, text.contains("sách"))
    }
}
