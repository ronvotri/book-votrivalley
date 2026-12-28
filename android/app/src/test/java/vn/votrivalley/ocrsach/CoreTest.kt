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

    @Test fun removesWatermarksAndFixesTypos() {
        val tidy = Tidy("Đăm phần=Đàm phán")
        assertEquals("Không phán xét", tidy.text("Khôn6 phán xét"))
        assertEquals("lười biếng", tidy.text("lười biếng 53 Xem Thêm Ebook Https://www.Tbooks.Cloud"))
        assertEquals("Đàm phán CO2 1996", tidy.text("Đăm phần CO2 1996"))
        val pages = (1..8).map { listOf("Trang $it", "Https://www.Tbooks.Cloud") }
        assertEquals("hết.", Tidy("", pages).text("hết. 12 Https://www.Tbooks.Cloud"))
        assertEquals("<body><p>Xong</p></body>", tidy.xhtml("<body><p>Xong</p><p>Xem thêm sách tại www.abc.vn</p></body>"))
    }

    @Test fun watermarkAndTypoOptionsAreSeparate() {
        val line = "Khôn6 sai. Xem Thêm Ebook Https://www.Tbooks.Cloud"
        assertEquals("Khôn6 sai.", Tidy(Rules(typos = false)).text(line))
        assertEquals("Không sai. Xem Thêm Ebook Https://www.Tbooks.Cloud", Tidy(Rules(ads = false)).text(line))
    }

    @Test fun findsDropCap() {
        fun box(x: Int, y: Int, w: Int, h: Int) = DropCap.Box(x, y, x + w, y + h, w * h / 3)
        val text = (0 until 3).flatMap { row -> (0 until 20).map { box(80 + it * 14, 100 + row * 30, 10, 14) } }
        val found = DropCap.find(text + box(30, 100, 40, 70))
        assertEquals(1, found.size)
        assertEquals(114, found[0].base)
        assertTrue(DropCap.find(text).isEmpty())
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

    @Test
    fun translatesAndJoinsContents() {
        Lang.english = true
        assertEquals("Merging 1/2. Keep the app open.", t("Đang ghép 1/2. Giữ app đang mở."))
        assertEquals("Book 3", t("Quyển 3"))
        assertEquals("Error: Choose a new cover image.", t("Lỗi: Hãy chọn ảnh bìa mới."))
        assertEquals("Recognising...", t("Đang nhận dạng..."))
        Lang.english = false
        assertEquals("Quyển 3", t("Quyển 3"))
        val joined = java.io.File.createTempFile("joined", ".epub")
        EpubWriter(joined.outputStream(), "B").use { w ->
            w.chapter("a.xhtml", "A", "<p>1</p>")
            w.entry("A", "a.xhtml")
            w.chapter("b.xhtml", "B", "<p>2</p>")
            w.entry("B", "b.xhtml")
            w.single("Cả cuốn")
        }
        java.util.zip.ZipFile(joined).use { zip ->
            val nav = String(Epub.read(zip, "OEBPS/nav.xhtml"))
            assertEquals(1, Regex("<li>").findAll(nav).count())
            assertTrue("Cả cuốn" in nav)
        }
    }

    @Test
    fun replacingCoverDropsTheOldOne() {
        val old = byteArrayOf(1, 2, 3)
        val source = java.io.File.createTempFile("cover", ".epub")
        source.outputStream().use { out ->
            Epub.write(out, "A", listOf(Chapter("Một", mutableListOf(Block("p", "chữ")))), old) { old }
        }
        assertTrue(Epub.cover(source)!!.contentEquals(old))
        val merged = java.io.File.createTempFile("merged", ".epub")
        EpubWriter(merged.outputStream(), "B").use { w ->
            w.cover(byteArrayOf(9, 9))
            Epub.append(w, source, "b0/", "A", strip = true)
        }
        assertTrue(Epub.cover(merged)!!.contentEquals(byteArrayOf(9, 9)))
        java.util.zip.ZipFile(merged).use { zip ->
            val names = zip.entries().asSequence().map { it.name }.toList()
            assertTrue(names.none { it.startsWith("OEBPS/b0/") && (it.endsWith("cover.jpg") || it.endsWith("cover_page.xhtml")) })
        }
    }
}
