package vn.votrivalley.comics

import java.io.File

const val JOINED = 0
const val TOC = 1
const val SPLIT = 2
const val SMART = 3

fun volumesOf(pages: List<Page>) = pages.groupBy { it.volume }.values.toList()

/** Ước dung lượng ra của từng tập: nén thử vài trang rải đều để lấy tỉ lệ, rồi nhân với dung lượng gốc. */
fun volumeSizes(volumes: List<List<Page>>, o: Options): List<Long> {
    val pages = volumes.flatten()
    val picks = if (pages.size > 8) (0 until 8).map { pages[it * (pages.size - 1) / 7] } else pages
    var before = 0L
    var after = 0L
    var count = 0
    for (page in picks) {
        try {
            val got = render(page, o)
            before += got.size
            after += got.parts.sumOf { it.data.size.toLong() }
            count++
        } catch (e: Exception) {
        } catch (e: OutOfMemoryError) {
        }
    }
    check(count > 0) { "Không đọc được ảnh nào." }
    return volumes.map { v ->
        v.sumOf { if (it.size > 0 && before > 0) (it.size.toDouble() * after / before).toLong() else after / count }
    }
}

class Made(val files: List<File>, val skipped: List<String>)

/** Chuyển và ghép truyện; file kết quả nằm trong thư mục tạm, nơi gọi chép đi. */
class Engine(private val cache: File) {
    private val out = File(cache, "out")
    private val temp = File(cache, "pages")

    private fun reset(dir: File) {
        dir.deleteRecursively()
        dir.mkdirs()
    }

    private fun store(done: MutableList<Done>, part: Part) {
        val file = File(temp, "${done.size}.${if (isPng(part.data)) "png" else "jpg"}")
        file.writeBytes(part.data)
        done.add(Done(file, part.width, part.height))
    }

    private fun export(done: List<Done>, name: String, formats: List<String>, rtl: Boolean, marks: Marks) =
        formats.map { kind ->
            val file = File(out, "${safe(name)}.$kind")
            file.outputStream().use { stream ->
                when (kind) {
                    "cbz" -> writeCbz(stream, done, name, rtl, marks)
                    "epub" -> writeEpub(stream, done, name, rtl, marks)
                    else -> writePdf(stream, done, name, rtl, marks, ::asJpeg)
                }
            }
            file
        }

    /** mode: JOINED, TOC, SPLIT hoặc SMART (mỗi file `each` tập). */
    fun convert(pages: List<Page>, title: String, formats: List<String>, o: Options, mode: Int, cover: Page? = null, each: Int = 1,
                progress: (Int, Int) -> Unit): Made {
        check(pages.isNotEmpty()) { "Thêm ảnh trước đã." }
        reset(out)
        val files = mutableListOf<File>()
        val skipped = mutableListOf<String>()
        var groups = pages.groupBy { if (mode == SPLIT) it.volume else "" }.toList()
        if (mode == SMART) {
            val parts = bundle(volumesOf(pages), each)
            if (parts.size > 1) groups = parts.mapIndexed { k, (range, list) ->
                t("Phần ${k + 1} (tập ${span(range.first, range.second)})") to list
            }
        }
        var index = 0
        for ((volume, list) in groups) {
            reset(temp)
            val done = mutableListOf<Done>()
            val marks = mutableListOf<Pair<Int, String>>()
            var last: String? = null
            for (page in listOfNotNull(cover) + list) {
                val isCover = page === cover
                progress(minOf(index, pages.size - 1), pages.size)
                if (!isCover) index++
                try {
                    val got = render(page, o, isCover)
                    if (!isCover && (mode == TOC || mode == SMART) && page.volume != last) {
                        marks.add((if (marks.isEmpty()) 0 else done.size) to page.volume)
                        last = page.volume
                    }
                    got.parts.forEach { store(done, it) }
                } catch (e: Exception) {
                    skipped.add(page.label)
                } catch (e: OutOfMemoryError) {
                    skipped.add(page.label)
                }
            }
            check(done.isNotEmpty()) { "Không đọc được ảnh nào." }
            files += export(done, if (groups.size > 1) "$title - $volume" else title, formats, o.rtl, marks)
        }
        return Made(files, skipped)
    }

    /** books: (tên tập, các trang). cover: ảnh mới; null = lấy bìa của tập thứ volume. replace: bỏ bìa các tập. */
    fun merge(books: List<Pair<String, List<Page>>>, title: String, formats: List<String>, toc: Boolean, rtl: Boolean,
              volume: Int = 0, cover: Page? = null, replace: Boolean = false, progress: (Int, Int) -> Unit): Made {
        check(books.size >= 2) { "Thêm ít nhất 2 tập để ghép." }
        reset(out)
        reset(temp)
        val volumes = books.map { (name, pages) -> (if (replace) pages.drop(1) else pages).map { it.copy(volume = name) } }
        val list = volumes.flatten().toMutableList()
        if (cover != null) list.add(0, cover.copy(volume = ""))
        else list.add(0, list.removeAt(volumes.take(volume).sumOf { it.size }))
        val done = mutableListOf<Done>()
        val marks = mutableListOf<Pair<Int, String>>()
        val skipped = mutableListOf<String>()
        var last: String? = null
        list.forEachIndexed { i, page ->
            progress(i, list.size)
            try {
                val part = keep(page)
                if (page.volume.isNotEmpty() && i > 0 && page.volume != last) {
                    marks.add((if (marks.isEmpty()) 0 else done.size) to page.volume)
                    last = page.volume
                }
                store(done, part)
            } catch (e: Exception) {
                skipped.add(page.label)
            }
        }
        check(done.isNotEmpty()) { "Không đọc được ảnh nào." }
        return Made(export(done, title, formats, rtl, if (toc) marks else emptyList()), skipped)
    }
}
