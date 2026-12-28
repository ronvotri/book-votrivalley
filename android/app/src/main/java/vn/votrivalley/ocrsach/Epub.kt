package vn.votrivalley.ocrsach

import org.w3c.dom.Element
import java.io.ByteArrayInputStream
import java.io.File
import java.io.OutputStream
import java.net.URI
import java.net.URLDecoder
import java.util.UUID
import java.util.zip.ZipEntry
import java.util.zip.ZipFile
import java.util.zip.ZipOutputStream
import javax.xml.parsers.DocumentBuilderFactory

data class Block(val kind: String, val text: String)
data class Chapter(val title: String, val blocks: MutableList<Block>)

fun esc(s: String): String = s.filter { it >= ' ' || it == '\n' || it == '\t' }
    .replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\"", "&quot;")

private fun href(path: String): String = URI(null, null, path, null).rawPath

/** Ghi EPUB từng phần để không phải giữ cả cuốn sách trong bộ nhớ. */
class EpubWriter(out: OutputStream, private val title: String, private val lang: String = "vi") : AutoCloseable {
    private val zip = ZipOutputStream(out)
    private val manifest = StringBuilder()
    private val spine = StringBuilder()
    private val toc = mutableListOf<Pair<String, String>>()
    private var count = 0
    private var coverId: String? = null

    init {
        // mục mimetype phải đứng đầu và không nén
        val data = "application/epub+zip".toByteArray()
        val entry = ZipEntry("mimetype")
        entry.method = ZipEntry.STORED
        entry.size = data.size.toLong()
        entry.crc = java.util.zip.CRC32().apply { update(data) }.value
        zip.putNextEntry(entry)
        zip.write(data)
        zip.closeEntry()
        put("META-INF/container.xml", ("<?xml version=\"1.0\"?><container version=\"1.0\" " +
            "xmlns=\"urn:oasis:names:tc:opendocument:xmlns:container\"><rootfiles><rootfile " +
            "full-path=\"OEBPS/content.opf\" media-type=\"application/oebps-package+xml\"/></rootfiles></container>")
            .toByteArray())
    }

    private fun put(name: String, data: ByteArray) {
        zip.putNextEntry(ZipEntry(name))
        zip.write(data)
        zip.closeEntry()
    }

    fun add(name: String, data: ByteArray, type: String, inSpine: Boolean = false, props: String = "") {
        val id = "x${count++}"
        put("OEBPS/$name", data)
        manifest.append("<item id=\"$id\" href=\"${esc(href(name))}\" media-type=\"${esc(type)}\"")
        if (props.isNotEmpty()) manifest.append(" properties=\"${esc(props)}\"")
        manifest.append("/>")
        if (inSpine) spine.append("<itemref idref=\"$id\"/>")
    }

    /** Gọi trước khi thêm chương để bìa đứng đầu sách. */
    fun cover(jpeg: ByteArray) {
        coverId = "x$count"
        add("cover.jpg", jpeg, "image/jpeg", props = "cover-image")
        chapter("cover_page.xhtml", "Bìa", "<div style=\"text-align:center\"><img src=\"cover.jpg\" alt=\"Bìa\" " +
            "style=\"max-width:100%;max-height:100%\"/></div>")
    }

    fun entry(label: String, path: String) {
        toc.add(label to path)
    }

    /** Đọc liền: mục lục chỉ còn một mục ở đầu sách. */
    fun single(label: String) {
        val start = toc.firstOrNull()?.second ?: return
        toc.clear()
        toc.add(label to start)
    }

    private fun page(t: String, body: String) = ("<?xml version=\"1.0\" encoding=\"utf-8\"?><!DOCTYPE html>" +
        "<html xmlns=\"http://www.w3.org/1999/xhtml\" xmlns:epub=\"http://www.idpf.org/2007/ops\" lang=\"$lang\">" +
        "<head><title>${esc(t)}</title></head><body>$body</body></html>").toByteArray()

    fun chapter(name: String, t: String, body: String) {
        add(name, page(t, body), "application/xhtml+xml", inSpine = true)
    }

    override fun close() {
        val uid = "urn:uuid:" + UUID.randomUUID()
        val nav = toc.joinToString("") { "<li><a href=\"${esc(href(it.second))}\">${esc(it.first)}</a></li>" }
        add("nav.xhtml", page("Mục lục", "<nav epub:type=\"toc\"><h1>Mục lục</h1><ol>$nav</ol></nav>"),
            "application/xhtml+xml", props = "nav")
        val points = toc.mapIndexed { i, p ->
            "<navPoint id=\"n$i\" playOrder=\"${i + 1}\"><navLabel><text>${esc(p.first)}</text></navLabel>" +
                "<content src=\"${esc(href(p.second))}\"/></navPoint>"
        }.joinToString("")
        val ncxId = "x$count"
        add("toc.ncx", ("<?xml version=\"1.0\" encoding=\"utf-8\"?><ncx xmlns=\"http://www.daisy.org/z3986/2005/ncx/\" " +
            "version=\"2005-1\"><head><meta name=\"dtb:uid\" content=\"$uid\"/></head><docTitle><text>${esc(title)}" +
            "</text></docTitle><navMap>$points</navMap></ncx>").toByteArray(), "application/x-dtbncx+xml")
        put("OEBPS/content.opf", ("<?xml version=\"1.0\" encoding=\"utf-8\"?><package " +
            "xmlns=\"http://www.idpf.org/2007/opf\" version=\"3.0\" unique-identifier=\"id\"><metadata " +
            "xmlns:dc=\"http://purl.org/dc/elements/1.1/\"><dc:identifier id=\"id\">$uid</dc:identifier>" +
            "<dc:title>${esc(title)}</dc:title><dc:language>$lang</dc:language>" +
            "<meta property=\"dcterms:modified\">2026-01-01T00:00:00Z</meta>" +
            (coverId?.let { "<meta name=\"cover\" content=\"$it\"/>" } ?: "") + "</metadata>" +
            "<manifest>$manifest</manifest><spine toc=\"$ncxId\">$spine</spine></package>").toByteArray())
        zip.close()
    }
}

object Epub {
    fun write(out: OutputStream, title: String, chapters: List<Chapter>, cover: ByteArray? = null,
              lang: String = "vi", image: (Int) -> ByteArray) {
        EpubWriter(out, title, lang).use { w ->
            cover?.let { w.cover(it) }
            chapters.forEachIndexed { i, c ->
                val body = StringBuilder("<h1>${esc(c.title)}</h1>")
                for (b in c.blocks) when (b.kind) {
                    "img" -> {
                        val n = b.text.toInt()
                        w.add("img$n.jpg", image(n), "image/jpeg")
                        body.append("<div><img src=\"img$n.jpg\" alt=\"Trang ${n + 1}\" style=\"max-width:100%\"/></div>")
                    }
                    "h" -> body.append("<h2>${esc(b.text)}</h2>")
                    else -> body.append("<p>${esc(b.text)}</p>")
                }
                w.chapter("ch$i.xhtml", c.title, body.toString())
                w.entry(c.title, "ch$i.xhtml")
            }
        }
    }

    private class Item(val path: String, val type: String, val props: String)
    private class Package(val items: Map<String, Item>, val spine: List<String>, val coverMeta: String?)

    private fun xml(data: ByteArray) = DocumentBuilderFactory.newInstance().apply { isNamespaceAware = true }
        .newDocumentBuilder().apply { setEntityResolver { _, _ -> org.xml.sax.InputSource(ByteArrayInputStream(ByteArray(0))) } }
        .parse(ByteArrayInputStream(data))

    private fun elements(data: ByteArray, name: String): List<Element> {
        val list = xml(data).getElementsByTagNameNS("*", name)
        return (0 until list.length).map { list.item(it) as Element }
    }

    fun read(zip: ZipFile, name: String): ByteArray =
        zip.getInputStream(zip.getEntry(name) ?: error("EPUB thiếu file $name")).use { it.readBytes() }

    private fun open(zip: ZipFile): Package {
        val opf = elements(read(zip, "META-INF/container.xml"), "rootfile").first().getAttribute("full-path")
        val data = read(zip, opf)
        val base = opf.substringBeforeLast('/', "")
        val items = elements(data, "item").associate {
            val rel = URLDecoder.decode(it.getAttribute("href").replace("+", "%2B"), "UTF-8")
            val path = URI(null, null, if (base.isEmpty()) "/$rel" else "/$base/$rel", null).normalize().path.trimStart('/')
            it.getAttribute("id") to Item(path, it.getAttribute("media-type"), it.getAttribute("properties"))
        }
        val meta = elements(data, "meta").firstOrNull { it.getAttribute("name") == "cover" }?.getAttribute("content")
        return Package(items, elements(data, "itemref").map { it.getAttribute("idref") }.filter { it in items }, meta)
    }

    /** Đường dẫn ảnh theo đúng thứ tự đọc (dùng cho EPUB scan). */
    fun imagePaths(zip: ZipFile): List<String> {
        val pkg = open(zip)
        val pattern = Regex("(?:<img\\b[^>]*?\\ssrc|<image\\b[^>]*?href)=\"([^\"]+)\"")
        val out = mutableListOf<String>()
        for (id in pkg.spine) {
            val doc = pkg.items.getValue(id).path
            if (zip.getEntry(doc) == null) continue
            for (m in pattern.findAll(String(read(zip, doc)))) {
                val src = URLDecoder.decode(m.groupValues[1].replace("+", "%2B"), "UTF-8")
                val path = URI(null, null, "/$doc", null).resolve(URI(null, null, src, null)).normalize().path.trimStart('/')
                if (zip.getEntry(path) != null) out.add(path)
            }
        }
        return out
    }

    private val image = Regex("<(?:img|image)\\b[^>]*?(?:src|xlink:href)=\"([^\"]+)\"[^>]*?/?>")

    /** (thẻ ảnh, đường dẫn trong zip) của một trang. */
    private fun pageImages(zip: ZipFile, doc: String, html: String): List<Pair<String, String>> =
        image.findAll(html).map { m ->
            val src = URLDecoder.decode(m.groupValues[1].replace("+", "%2B"), "UTF-8")
            m.value to URI(null, null, "/$doc", null).resolve(URI(null, null, src, null)).normalize().path.trimStart('/')
        }.filter { zip.getEntry(it.second) != null }.toList()

    private fun coverPath(zip: ZipFile, pkg: Package): String? {
        val declared = pkg.items.values.firstOrNull { "cover-image" in it.props.split(" ") }
            ?: pkg.items[pkg.coverMeta]?.takeIf { it.type.startsWith("image/") }
        if (declared != null && zip.getEntry(declared.path) != null) return declared.path
        val doc = pkg.spine.firstOrNull()?.let { pkg.items.getValue(it).path } ?: return null
        if (zip.getEntry(doc) == null) return null
        val html = String(read(zip, doc))
        return if (htmlText(html).joinToString("").length < 2) pageImages(zip, doc, html).firstOrNull()?.second else null
    }

    fun cover(file: File): ByteArray? = ZipFile(file).use { zip -> coverPath(zip, open(zip))?.let { read(zip, it) } }

    fun htmlText(html: String): List<String> {
        var s = html.replace(Regex("(?is)<head\\b.*?</head>|<(script|style)\\b.*?</(script|style)>"), "")
        s = s.replace(Regex("(?i)</(p|div|h[1-6]|li|tr|blockquote)>|<br\\s*/?>"), "\n\n").replace(Regex("<[^>]+>"), "")
        s = s.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", "\"").replace("&nbsp;", " ")
            .replace(Regex("&#(\\d+);")) { String(Character.toChars(it.groupValues[1].toInt())) }
            .replace("&amp;", "&")
        return s.split(Regex("\n\\s*\n")).map { it.trim().replace(Regex("\\s+"), " ") }.filter { it.isNotEmpty() }
    }

    fun text(file: File): List<String> = ZipFile(file).use { zip ->
        val pkg = open(zip)
        pkg.spine.map { pkg.items.getValue(it).path }.filter { zip.getEntry(it) != null }
            .flatMap { htmlText(String(read(zip, it))) }
    }

    /** Chữ từng trang theo thứ tự đọc. */
    fun pages(file: File): List<List<String>> = ZipFile(file).use { zip ->
        val pkg = open(zip)
        pkg.spine.map { pkg.items.getValue(it).path }.filter { zip.getEntry(it) != null }
            .map { htmlText(String(read(zip, it))) }
    }

    /** Chép toàn bộ một EPUB vào sách đang ghép, giữ nguyên định dạng. */
    fun append(w: EpubWriter, file: File, prefix: String, label: String, strip: Boolean = false,
               tidy: Tidy? = null) {
        ZipFile(file).use { zip ->
            if (zip.getEntry("META-INF/encryption.xml") != null &&
                Regex("xmlenc#(aes|tripledes)").containsMatchIn(String(read(zip, "META-INF/encryption.xml")))) {
                error("$label bị khóa DRM, không ghép được.")
            }
            val pkg = open(zip)
            val spinePaths = pkg.spine.map { pkg.items.getValue(it).path }
            // bỏ bìa cũ: trang chỉ có bìa thì bỏ cả trang, không thì chỉ gỡ ảnh
            val old = if (strip) coverPath(zip, pkg) else null
            val dropped = mutableSetOf<String>()
            val trimmed = mutableMapOf<String, ByteArray>()
            if (old != null) {
                val oldData = read(zip, old)
                for (doc in spinePaths.filter { zip.getEntry(it) != null }) {
                    var html = String(read(zip, doc))
                    val images = pageImages(zip, doc, html)
                    val same = images.filter { read(zip, it.second).contentEquals(oldData) }
                    if (same.isEmpty()) continue
                    if (htmlText(html).joinToString("").length < 2 && same.size == images.size) dropped.add(doc)
                    else {
                        same.forEach { html = html.replace(it.first, "") }
                        trimmed[doc] = html.toByteArray()
                    }
                }
            }
            for (item in pkg.items.values) {
                if (item.type == "application/x-dtbncx+xml" || "nav" in item.props.split(" ")) continue
                if (item.path !in spinePaths && item.path != old && zip.getEntry(item.path) != null) {
                    w.add(prefix + item.path, read(zip, item.path), item.type)
                }
            }
            var first = true
            for (id in pkg.spine) {
                val item = pkg.items.getValue(id)
                if (zip.getEntry(item.path) == null || item.path in dropped) continue
                val props = item.props.split(" ").filter { it != "nav" && it.isNotEmpty() }.joinToString(" ")
                var data = trimmed[item.path] ?: read(zip, item.path)
                if (tidy != null) data = tidy.xhtml(String(data)).toByteArray()
                w.add(prefix + item.path, data, item.type, inSpine = true,
                    props = props)
                if (first) w.entry(label, prefix + item.path)
                first = false
            }
        }
    }
}
