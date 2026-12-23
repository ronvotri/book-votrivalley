package vn.votrivalley.ocrsach

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.util.zip.ZipFile

class CoreTest {
    @Test fun headerAndDuplicates() {
        assertEquals("Nội dung", Cleaner.stripHeader("12 Đàm phán\nNội dung\n13"))
        val page = (1..60).joinToString(" ") { "chữ$it" }
        assertEquals(setOf(1), Cleaner.duplicates(listOf(page, page, "trang khác")))
    }

    @Test fun dividerAndParagraphs() {
        assertEquals("BƯỚC 1: CẢM XÚC", Cleaner.divider("IV\nBƯỚC 1:\nCẢM XÚC\nHạnh phúc.")!!.first)
        assertEquals(listOf("một hai", "ba"), Cleaner.paragraphs("một\nhai\n\nba"))
    }

    @Test fun versions() {
        assertTrue(isNewer("v1.10", "1.9"))
        assertTrue(!isNewer("v1.0", "1.0"))
    }

    @Test fun writeAndMergeEpub() {
        val a = File.createTempFile("sach", ".epub")
        a.outputStream().use { s ->
            Epub.write(s, "Sách <A>", listOf(Chapter("Một & hai", mutableListOf(Block("p", "Xin chào"))))) { ByteArray(0) }
        }
        assertTrue("Xin chào" in Epub.text(a))
        val merged = File.createTempFile("ghep", ".epub")
        EpubWriter(merged.outputStream(), "Ghép").use { w ->
            Epub.append(w, a, "b0/", "A")
            Epub.append(w, a, "b1/", "B")
        }
        ZipFile(merged).use { assertNotNull(it.getEntry("OEBPS/b1/OEBPS/ch0.xhtml")) }
        assertEquals(2, Epub.text(merged).count { it == "Xin chào" })
    }
}
