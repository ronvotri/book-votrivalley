package vn.votrivalley.downpic

import java.net.URL
import java.net.URLDecoder

val EXTENSIONS = mapOf("image/jpeg" to "jpg", "image/png" to "png", "image/webp" to "webp", "image/gif" to "gif",
    "image/bmp" to "bmp", "image/avif" to "avif")

private fun safe(name: String) = name.replace(Regex("[<>:\"/\\\\|?*\\x00-\\x1f]+"), "_").trim(' ', '.', '_').take(90)
    .ifEmpty { "trang-web" }

/** Tên thư mục lưu: hai đoạn cuối của địa chỉ, giống bản web. */
fun folderFor(address: String): String {
    val url = URL(address)
    val parts = url.path.split('/').filter { it.isNotEmpty() }.takeLast(2).map {
        try {
            URLDecoder.decode(it.replace("+", "%2B"), "UTF-8")
        } catch (e: IllegalArgumentException) {
            it
        }
    }
    return parts.ifEmpty { listOf(url.host) }.joinToString("/") { safe(it) }
}
