package vn.votrivalley.comics

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.File
import java.util.zip.ZipInputStream

class CoreTest {
    // đủ phần đầu để đọc được kích thước: SOI + SOF0 (rộng 300, cao 400, 3 kênh)
    private val jpeg = byteArrayOf(-1, -40, -1, -64, 0, 17, 8, 1, -112, 1, 44, 3, 1, 34, 0, 2, 17, 1, 3, 17, 1, -1, -39)

    private fun pages() = (1..3).map { Done(File.createTempFile("trang$it", ".jpg").apply { writeBytes(jpeg) }, 300, 400) }

    private fun entries(data: ByteArray): Map<String, String> {
        val out = linkedMapOf<String, String>()
        ZipInputStream(ByteArrayInputStream(data)).use { zip ->
            while (true) {
                val entry = zip.nextEntry ?: break
                out[entry.name] = String(zip.readBytes())
            }
        }
        return out
    }

    private val marks = listOf(0 to "Tập 1", 2 to "Tập 2")

    @Test fun sortsNumbersAndFolders() {
        assertEquals(listOf("Chap 2", "Chap 10"), listOf("Chap 10", "Chap 2").sortedWith(natural))
        assertEquals(listOf("Chap 2/10.jpg", "Chap 10/1.jpg"), listOf("Chap 10/1.jpg", "Chap 2/10.jpg").sortedWith(byPath))
    }

    @Test fun splitsVolumesIntoParts() {
        assertEquals(11, suggestEach(List(67) { 63L * 1024 * 1024 }))
        val parts = bundle(listOf(listOf(1), listOf(2), listOf(3, 4), listOf(5), listOf(6)), 2)
        assertEquals(listOf("1-2", "3-4", "5"), parts.map { span(it.first.first, it.first.second) })
        assertEquals(listOf(listOf(1, 2), listOf(3, 4, 5), listOf(6)), parts.map { it.second })
    }

    @Test fun readsJpegSize() {
        val info = jpegInfo(jpeg)!!
        assertEquals(listOf(300, 400, 3), listOf(info.width, info.height, info.channels))
        assertNull(jpegInfo(byteArrayOf(1, 2, 3, 4)))
    }

    @Test fun cbzHasOneFolderPerVolume() {
        val out = ByteArrayOutputStream()
        writeCbz(out, pages(), "Truyện", true, marks)
        val names = entries(out.toByteArray()).keys.toList()
        assertEquals(listOf("01 Tập 1/0001.jpg", "01 Tập 1/0002.jpg", "02 Tập 2/0003.jpg", "ComicInfo.xml"), names)
    }

    @Test fun epubHasContents() {
        val out = ByteArrayOutputStream()
        writeEpub(out, pages(), "Truyện", false, marks)
        val files = entries(out.toByteArray())
        assertEquals("mimetype", files.keys.first())
        assertTrue(files.getValue("OEBPS/nav.xhtml").contains("Tập 2</a>"))
    }

    @Test fun pdfOffsetsPointAtObjects() {
        val out = ByteArrayOutputStream()
        writePdf(out, pages(), "Truyện", false, marks)
        val text = String(out.toByteArray(), Charsets.ISO_8859_1)
        val start = text.substringAfter("startxref\n").substringBefore('\n').toInt()
        val offsets = text.substring(start).lines().drop(3).takeWhile { it.endsWith(" n ") }.map { it.take(10).toInt() }
        offsets.forEachIndexed { i, at -> assertTrue(text.substring(at).startsWith("${i + 1} 0 obj")) }
        assertTrue(text.contains("/Outlines"))
    }

    @Test fun translates() {
        Lang.english = true
        assertEquals("3 pages · 2 volumes", t("3 trang · 2 tập"))
        Lang.english = false
    }
}
