package vn.votrivalley.downpic

import android.app.DownloadManager
import android.content.ContentValues
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.os.Environment
import android.provider.MediaStore
import android.text.InputType
import android.view.Gravity
import android.view.WindowManager
import android.webkit.CookieManager
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject
import org.json.JSONTokener
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread

private const val TOP = "VotriValley DownPic"

/** Chạy trong trang: gom địa chỉ ảnh lớn nhất và file PDF, kể cả ảnh nạp chậm. */
private const val COLLECT = """(function(){
  var images = [], pdfs = [];
  function add(list, a) { if (!a) return; try { var u = new URL(a.trim(), document.baseURI).href;
    if (/^https?:/.test(u) && list.indexOf(u) < 0) list.push(u); } catch (e) {} }
  function biggest(set) { var best = null, size = -1, m, re = /(\S+?)(?:\s+([\d.]+)[wx])?\s*(?:,\s+|,?$)/g;
    while ((m = re.exec(set || '')) && m[0]) { var v = parseFloat(m[2] || '1'); if (v > size) { size = v; best = m[1]; } }
    return best; }
  var lazy = ['data-src', 'data-lazy-src', 'data-original', 'data-url', 'data-full-url'];
  document.querySelectorAll('img, a[href], iframe[src], embed[src]').forEach(function (el) {
    if (el.tagName === 'IMG') {
      var l = lazy.map(function (a) { return el.getAttribute(a); }).filter(Boolean)[0];
      add(images, biggest(el.getAttribute('data-srcset') || el.getAttribute('srcset')) || l || el.getAttribute('src'));
    } else {
      var a = el.getAttribute('href') || el.getAttribute('src'), p = a.split(/[?#]/)[0];
      if (/\.pdf$/i.test(p)) add(pdfs, a);
      else if (el.tagName === 'A' && /\.(jpe?g|png|webp|gif|avif|bmp)$/i.test(p)) add(images, a);
    }
  });
  return JSON.stringify({images: images, pdfs: pdfs});
})()"""

class MainActivity : Shell() {
    override val appName = "VotriValley DownPic"
    override val tagPrefix = "downpic-v"
    override val apkName = "VotriValley-DownPic-Android.apk"
    override fun news() = t("• RemoveAD và DownPic đã có app Android", "• RemoveAD and DownPic now have Android apps")

    lateinit var urls: android.widget.EditText
    lateinit var status: TextView
    private lateinit var smallest: android.widget.EditText
    private lateinit var log: TextView
    private lateinit var bar: ProgressBar
    private lateinit var go: TextView
    private lateinit var web: WebView
    private lateinit var agent: String
    @Volatile private var stop = false

    override fun build(card: LinearLayout) {
        card.put(text(t("Địa chỉ trang web (mỗi dòng một địa chỉ)", "Page addresses (one per line)"), 18f, true), top = 16)
        urls = input().apply {
            inputType = InputType.TYPE_CLASS_TEXT or InputType.TYPE_TEXT_FLAG_MULTI_LINE or InputType.TYPE_TEXT_VARIATION_URI
            minLines = 4
            gravity = Gravity.TOP
            hint = "https://..."
        }
        card.put(urls, top = 8)
        card.put(text(t("Bỏ qua ảnh nhỏ hơn (px)", "Skip images smaller than (px)"), 14f), top = 12)
        smallest = input("200").apply { inputType = InputType.TYPE_CLASS_NUMBER }
        card.put(smallest, top = 6)
        go = button(t("⬇  Tải ảnh", "⬇  Download images"), true) { if (busy) stop = true else start() }
        card.put(go, top = 14)
        status = text(t("Sẵn sàng", "Ready"), 15f, color = GREEN)
        card.put(status, top = 10)
        bar = progressBar()
        card.put(bar, -1, 18, top = 6)
        card.put(button(t("Mở thư mục tải về", "Open downloads")) {
            try {
                startActivity(Intent(DownloadManager.ACTION_VIEW_DOWNLOADS))
            } catch (e: Exception) {
                status.text = t("Hãy mở ứng dụng Tệp để xem.", "Open the Files app to see them.")
            }
        }, top = 10)
        card.put(text(t("Ảnh lưu vào Downloads/$TOP. Chỉ tải nội dung bạn được phép tải.",
            "Images are saved to Downloads/$TOP. Only download content you are allowed to."), 13f), top = 10)
        log = text("", 13f)
        card.put(log, top = 8)
        // trình duyệt ẩn để đọc cả trang nạp ảnh bằng JavaScript
        web = WebView(this).apply {
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.blockNetworkImage = true
            settings.allowFileAccess = false
            settings.allowContentAccess = false
            alpha = 0f
        }
        agent = web.settings.userAgentString
        card.put(web, 1, 1)
    }

    private fun say(message: String) = runOnUiThread { status.text = message }

    private fun note(message: String) = runOnUiThread { log.append("$message\n") }

    private fun start() {
        val list = urls.text.toString().split(Regex("\\s+")).filter { it.startsWith("http://") || it.startsWith("https://") }
        if (list.isEmpty()) {
            status.text = t("Hãy dán địa chỉ trang web.", "Paste a web page address.")
            return
        }
        val minimum = smallest.text.toString().toIntOrNull() ?: 0
        busy = true
        stop = false
        log.text = ""
        go.text = t("■  Dừng", "■  Stop")
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        thread {
            var saved = 0
            var missing = 0
            for ((i, address) in list.withIndex()) {
                if (stop) break
                note("[${i + 1}/${list.size}] $address")
                try {
                    val (done, lost) = page(address, minimum)
                    saved += done
                    missing += lost
                    note(t("  Lưu $done, thiếu $lost", "  Saved $done, missing $lost"))
                } catch (e: Exception) {
                    missing++
                    note(t("  Không mở được: ${e.message}", "  Could not open: ${e.message}"))
                }
            }
            runOnUiThread {
                busy = false
                go.text = t("⬇  Tải ảnh", "⬇  Download images")
                window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                bar.progress = bar.max
                status.text = if (stop) t("Đã dừng: $saved file.", "Stopped: $saved file(s).")
                else t("Xong: $saved file, thiếu $missing.", "Done: $saved file(s), $missing missing.")
            }
        }
    }

    private fun request(address: String, referer: String?): Pair<ByteArray, String> {
        var last: Exception? = null
        for (attempt in 0 until 3) {
            if (attempt > 0) Thread.sleep(1500L * attempt)
            try {
                val connection = URL(address).openConnection() as HttpURLConnection
                connection.connectTimeout = 15000
                connection.readTimeout = 30000
                connection.setRequestProperty("User-Agent", agent)
                if (referer != null) connection.setRequestProperty("Referer", referer)
                CookieManager.getInstance().getCookie(address)?.let { connection.setRequestProperty("Cookie", it) }
                val code = connection.responseCode
                if (code in 200..299) {
                    val type = connection.contentType?.substringBefore(';')?.trim()?.lowercase() ?: ""
                    return connection.inputStream.use { it.readBytes() } to type
                }
                last = Exception("HTTP $code")
                if (code < 500 && code != 429) break
            } catch (e: Exception) {
                last = e
            }
        }
        throw last!!
    }

    /** Mở trang trong WebView, cuộn hết trang rồi lấy danh sách ảnh. */
    private fun collect(address: String): Pair<JSONObject, String> {
        val loaded = CountDownLatch(1)
        val read = CountDownLatch(1)
        var answer = ""
        var final = address
        runOnUiThread {
            web.webViewClient = object : WebViewClient() {
                override fun onPageFinished(view: WebView, url: String) = loaded.countDown()
            }
            web.loadUrl(address)
        }
        loaded.await(30, TimeUnit.SECONDS)
        Thread.sleep(1500)
        for (step in 1..10) {
            if (stop) break
            runOnUiThread { web.evaluateJavascript("window.scrollTo(0, document.body.scrollHeight * $step / 10)", null) }
            Thread.sleep(250)
        }
        Thread.sleep(800)
        runOnUiThread {
            final = web.url ?: address
            web.evaluateJavascript(COLLECT) {
                answer = it ?: ""
                read.countDown()
            }
        }
        if (!read.await(15, TimeUnit.SECONDS)) error(t("Trang không phản hồi", "The page did not respond"))
        val value = JSONTokener(answer).nextValue() as? String ?: error(t("Không đọc được trang", "Could not read the page"))
        return JSONObject(value) to final
    }

    private fun page(address: String, minimum: Int): Pair<Int, Int> {
        val folder = folderFor(address)
        val kind = address.substringBefore('?').substringAfterLast('.').lowercase()
        if (kind in EXTENSIONS.values || kind == "pdf" || kind == "jpeg") {
            val (data, type) = request(address, null)
            val name = folder.substringAfterLast('/').substringBeforeLast('.')
            val ext = if (type == "application/pdf") "pdf" else EXTENSIONS[type] ?: kind
            store(folder.substringBeforeLast('/', ""), "$name.$ext", data)
            return 1 to 0
        }
        say(t("Đang mở trang...", "Opening the page..."))
        val (found, final) = collect(address)
        val images = found.getJSONArray("images").strings()
        val pdfs = found.getJSONArray("pdfs").strings()
        if (images.isEmpty() && pdfs.isEmpty()) note(t("  Không thấy ảnh nào.", "  No images found."))
        runOnUiThread { bar.max = maxOf(1, images.size) }
        var number = 0
        var saved = 0
        var missing = 0
        for ((i, url) in images.withIndex()) {
            if (stop) break
            say(t("Đang tải ${i + 1}/${images.size}", "Downloading ${i + 1}/${images.size}"))
            runOnUiThread { bar.progress = i }
            try {
                val (data, type) = request(url, final)
                val ext = EXTENSIONS[type] ?: continue
                val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
                BitmapFactory.decodeByteArray(data, 0, data.size, bounds)
                if (bounds.outWidth in 1 until minimum || bounds.outHeight in 1 until minimum) continue
                number++
                store(folder, "%03d.%s".format(number, ext), data)
                saved++
            } catch (e: Exception) {
                number++  // giữ chỗ để thấy ngay trang bị thiếu
                missing++
                note(t("  Thiếu trang $number: ${e.message}", "  Page $number missing: ${e.message}"))
            }
        }
        for ((i, url) in pdfs.withIndex()) {
            if (stop) break
            try {
                store(folder, "file-${i + 1}.pdf", request(url, final).first)
                saved++
            } catch (e: Exception) {
                missing++
                note(t("  Không tải được PDF: ${e.message}", "  Could not download the PDF: ${e.message}"))
            }
        }
        return saved to missing
    }

    private fun JSONArray.strings() = (0 until length()).map { getString(it) }

    /** Lưu vào Downloads/VotriValley DownPic/...; tải lại thì ghi đè file cũ cùng tên. */
    private fun store(folder: String, name: String, data: ByteArray) {
        val path = listOf(Environment.DIRECTORY_DOWNLOADS, TOP, folder).filter { it.isNotEmpty() }.joinToString("/") + "/"
        val downloads = MediaStore.Downloads.EXTERNAL_CONTENT_URI
        val old: Uri? = contentResolver.query(downloads, arrayOf(MediaStore.MediaColumns._ID),
            "${MediaStore.MediaColumns.RELATIVE_PATH}=? AND ${MediaStore.MediaColumns.DISPLAY_NAME}=?",
            arrayOf(path, name), null)?.use {
            if (it.moveToFirst()) Uri.withAppendedPath(downloads, it.getString(0)) else null
        }
        val target = old ?: contentResolver.insert(downloads, ContentValues().apply {
            put(MediaStore.MediaColumns.DISPLAY_NAME, name)
            put(MediaStore.MediaColumns.RELATIVE_PATH, path)
        }) ?: error(t("Không tạo được file $name", "Could not create $name"))
        contentResolver.openOutputStream(target, "wt")!!.use { it.write(data) }
    }

    override fun onDestroy() {
        stop = true
        super.onDestroy()
    }
}
