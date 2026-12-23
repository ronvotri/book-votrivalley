package vn.votrivalley.ocrsach

import android.graphics.BitmapFactory
import android.graphics.RectF
import android.graphics.Typeface
import android.graphics.pdf.PdfDocument
import android.text.Layout
import android.text.StaticLayout
import android.text.TextPaint
import java.io.File

private const val W = 420
private const val H = 595
private const val M = 36

/** PDF khổ A5 có chữ chọn được; trang ảnh (bìa, sơ đồ) giữ nguyên ảnh. */
fun writePdf(file: File, chapters: List<Chapter>, image: (Int) -> ByteArray) {
    val doc = PdfDocument()
    var page: PdfDocument.Page? = null
    var y = M.toFloat()
    var number = 0

    fun finish() {
        page?.let { doc.finishPage(it) }
        page = null
        y = M.toFloat()
    }

    fun current(): PdfDocument.Page = page ?: doc.startPage(PdfDocument.PageInfo.Builder(W, H, ++number).create())
        .also { page = it }

    fun text(value: String, size: Float, bold: Boolean = false, center: Boolean = false) {
        val paint = TextPaint(TextPaint.ANTI_ALIAS_FLAG).apply {
            textSize = size
            typeface = Typeface.create(Typeface.SERIF, if (bold) Typeface.BOLD else Typeface.NORMAL)
        }
        val layout = StaticLayout.Builder.obtain(value, 0, value.length, paint, W - 2 * M)
            .setAlignment(if (center) Layout.Alignment.ALIGN_CENTER else Layout.Alignment.ALIGN_NORMAL)
            .setLineSpacing(0f, 1.25f).build()
        var line = 0
        while (line < layout.lineCount) {
            if (page != null && y + layout.getLineBottom(line) - layout.getLineTop(line) > H - M) finish()
            val canvas = current().canvas
            val top = layout.getLineTop(line)
            var last = line
            while (last + 1 < layout.lineCount && y + layout.getLineBottom(last + 1) - top <= H - M) last++
            canvas.save()
            canvas.translate(M.toFloat(), y - top)
            canvas.clipRect(0, top, W - 2 * M, layout.getLineBottom(last))
            layout.draw(canvas)
            canvas.restore()
            y += layout.getLineBottom(last) - top
            line = last + 1
        }
        y += size * 0.7f
    }

    for (chapter in chapters) {
        finish()
        text(chapter.title, 16f, bold = true, center = true)
        for (block in chapter.blocks) when (block.kind) {
            "img" -> {
                val data = image(block.text.toInt())
                BitmapFactory.decodeByteArray(data, 0, data.size)?.let { bitmap ->
                    finish()
                    val scale = minOf(W.toFloat() / bitmap.width, H.toFloat() / bitmap.height)
                    current().canvas.drawBitmap(bitmap, null,
                        RectF(0f, 0f, bitmap.width * scale, bitmap.height * scale), null)
                    finish()
                }
            }
            "h" -> text(block.text, 13f, bold = true, center = true)
            else -> text(block.text, 12f)
        }
    }
    finish()
    file.outputStream().use { doc.writeTo(it) }
    doc.close()
}
