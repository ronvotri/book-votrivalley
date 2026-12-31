package vn.votrivalley.reader

import android.app.Activity
import android.app.AlertDialog
import android.app.PendingIntent
import android.content.ContentValues
import android.content.Intent
import android.content.pm.PackageInstaller
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.provider.MediaStore
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import android.view.KeyEvent
import android.view.View
import android.view.WindowManager
import android.widget.Toast
import android.webkit.ConsoleMessage
import android.webkit.JavascriptInterface
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.net.URL
import java.util.Locale
import kotlin.concurrent.thread

object Lang {
    var english = false
}

private const val HOST = "appassets.votrivalley.local"
const val START = "https://$HOST/reader/index.html"
private const val PICK = 1
private const val INSTALL = "vn.votrivalley.reader.INSTALL"
private const val PREFIX = "reader-v"
private const val APK = "VotriValley-Reader-Android.apk"
private val TYPES = mapOf("html" to "text/html", "js" to "text/javascript", "css" to "text/css", "png" to "image/png")

/** Màn hình đọc là trang web Reader đóng gói sẵn trong app; phần này lo chọn file, phím lật trang và cập nhật. */
class MainActivity : Activity() {
    lateinit var web: WebView
    val errors = StringBuilder()  // lỗi của trang, để bài thử in ra
    private var chooser: ValueCallback<Array<Uri>>? = null
    @Volatile private var reading = false
    @Volatile private var listening = false
    private var tts: TextToSpeech? = null
    @Volatile private var voiceReady = false
    private val neural by lazy {
        NeuralVoice(applicationContext, { spoken("$it") }) { error ->
            runOnUiThread { Toast.makeText(this, "Giọng mới lỗi: $error", Toast.LENGTH_LONG).show() }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = Color.parseColor("#F5E8DA")
        window.navigationBarColor = Color.parseColor("#F5E8DA")
        window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR
        web = WebView(this)
        web.settings.javaScriptEnabled = true
        web.settings.domStorageEnabled = true
        web.settings.databaseEnabled = true
        web.settings.allowFileAccess = false
        web.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest) = local(request.url)

            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                if (request.url.host == HOST) return false
                // liên kết ra ngoài (Discord...) mở bằng trình duyệt; app không rời trang của mình
                if (request.url.scheme == "https") open(request.url)
                return true
            }
        }
        web.webChromeClient = object : WebChromeClient() {
            override fun onConsoleMessage(message: ConsoleMessage): Boolean {
                if (message.messageLevel() == ConsoleMessage.MessageLevel.ERROR && errors.length < 1500)
                    errors.append(message.message()).append(" @").append(message.sourceId().substringAfterLast('/'))
                        .append(':').append(message.lineNumber()).append(" | ")
                return false
            }

            override fun onShowFileChooser(view: WebView, callback: ValueCallback<Array<Uri>>,
                                           params: FileChooserParams): Boolean {
                chooser?.onReceiveValue(null)
                chooser = callback
                val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*")
                    .putExtra(Intent.EXTRA_ALLOW_MULTIPLE, params.mode == FileChooserParams.MODE_OPEN_MULTIPLE)
                startActivityForResult(intent, PICK)
                return true
            }
        }
        web.addJavascriptInterface(Bridge(), "Android")
        setContentView(web)
        PlayerService.control = { command -> runOnUiThread { web.evaluateJavascript("window.playerCommand && playerCommand('$command')", null) } }
        tts = TextToSpeech(this) { status ->
            voiceReady = status == TextToSpeech.SUCCESS
            tts?.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
                override fun onStart(id: String) {}
                override fun onDone(id: String) = spoken(id)
                @Deprecated("Deprecated in Java")
                override fun onError(id: String) = spoken(id)
            })
        }
        web.loadUrl(START)
        checkUpdate()
    }

    /** Trả file trong app thay cho mạng: trang Reader và thư viện đọc ZIP, PDF. */
    private fun local(url: Uri): WebResourceResponse? {
        val path = when (url.host) {
            HOST -> "web" + url.path
            "cdn.jsdelivr.net" -> "web/lib/" + url.lastPathSegment
            else -> return null
        }
        val type = TYPES[path.substringAfterLast('.')] ?: "application/octet-stream"
        return try {
            WebResourceResponse(type, "utf-8", assets.open(path))
        } catch (e: Exception) {
            WebResourceResponse("text/plain", "utf-8", 404, "Not found", emptyMap(), ByteArrayInputStream(ByteArray(0)))
        }
    }

    private fun spoken(id: String) = runOnUiThread { web.evaluateJavascript("window.ttsDone && ttsDone(${id.toInt()})", null) }

    override fun onDestroy() {
        PlayerService.control = null
        stopService(Intent(this, PlayerService::class.java))
        neural.stop()
        tts?.shutdown()
        super.onDestroy()
    }

    inner class Bridge {
        /** Các giọng Việt, Anh đã cài; giọng cần mạng được ghi thêm chữ network. */
        @JavascriptInterface
        fun voices(): String {
            val list = JSONArray()
            if (neural.available()) list.put(JSONObject().put("name", NEURAL).put("lang", "vi-VN"))
            val own = list.length()
            if (voiceReady) try {
                for (v in tts?.voices.orEmpty()) {
                    if (v.locale.language !in listOf("vi", "en") || TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED in v.features) continue
                    val name = v.name + if (v.isNetworkConnectionRequired) " · network" else ""
                    list.put(JSONObject().put("name", name).put("lang", v.locale.toLanguageTag()))
                }
                // máy không kê danh sách giọng thì vẫn cho đọc bằng giọng mặc định của ngôn ngữ
                if (list.length() == own && (tts?.isLanguageAvailable(Locale("vi", "VN")) ?: -1) >= 0)
                    list.put(JSONObject().put("name", "Mặc định").put("lang", "vi-VN"))
            } catch (e: Exception) {
                // bộ đọc lỗi thì coi như không có giọng
            }
            return list.toString()
        }

        @JavascriptInterface
        fun speak(text: String, voice: String, rate: Float, id: Int) {
            if (voice == NEURAL) {
                tts?.stop()
                neural.speak(text, rate, id)
                return
            }
            neural.stop()
            val engine = tts ?: return
            val wanted = voice.removeSuffix(" · network")
            val found = try { engine.voices?.firstOrNull { it.name == wanted } } catch (e: Exception) { null }
            if (found != null) engine.voice = found else engine.language = Locale("vi", "VN")
            engine.setSpeechRate(rate)
            engine.speak(text, TextToSpeech.QUEUE_FLUSH, null, "$id")
        }

        /** Đang nghe: chạy dịch vụ nền, cho màn hình tắt được. */
        @JavascriptInterface
        fun player(title: String, playing: Boolean) = runOnUiThread {
            listening = true
            window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            try {
                startForegroundService(Intent(this@MainActivity, PlayerService::class.java)
                    .putExtra("title", title).putExtra("playing", playing))
            } catch (e: Exception) {
                // Android không cho bật từ nền thì vẫn đọc khi app đang mở
            }
        }

        @JavascriptInterface
        fun playerStop() = runOnUiThread {
            listening = false
            if (reading) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            stopService(Intent(this@MainActivity, PlayerService::class.java))
        }

        @JavascriptInterface
        fun stopSpeaking() {
            neural.stop()
            tts?.stop()
        }

        /** Tạo trước tiếng của câu sắp đọc. */
        @JavascriptInterface
        fun prepare(text: String, voice: String, rate: Float) {
            if (voice == NEURAL) neural.prepare(text, rate)
        }

        @JavascriptInterface
        fun neuralInfo(): String = neural.info

        @JavascriptInterface
        fun reading(on: Boolean) = runOnUiThread {
            reading = on
            if (on) window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            else window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        }

        @JavascriptInterface
        fun apps(english: Boolean) = runOnUiThread {
            Lang.english = english
            showApps()
        }

        @JavascriptInterface
        fun save(name: String, text: String) {
            val values = ContentValues().apply {
                put(MediaStore.MediaColumns.DISPLAY_NAME, name)
                put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS)
            }
            val target = contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values) ?: return
            contentResolver.openOutputStream(target)?.use { it.write(text.toByteArray()) }
        }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != PICK) return
        val clip = data?.clipData
        val uris = if (resultCode != RESULT_OK) emptyList()
        else if (clip != null) (0 until clip.itemCount).map { clip.getItemAt(it).uri }
        else listOfNotNull(data?.data)
        chooser?.onReceiveValue(uris.toTypedArray())
        chooser = null
    }

    /** Khi đang đọc, nút âm lượng lật trang. */
    override fun dispatchKeyEvent(event: KeyEvent): Boolean {
        val step = when (event.keyCode) {
            KeyEvent.KEYCODE_VOLUME_DOWN -> 1
            KeyEvent.KEYCODE_VOLUME_UP -> -1
            else -> 0
        }
        if (!reading || listening || step == 0) return super.dispatchKeyEvent(event)
        if (event.action == KeyEvent.ACTION_DOWN && event.repeatCount == 0) web.evaluateJavascript("turnPage($step)", null)
        return true
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        if (web.canGoBack()) web.goBack() else super.onBackPressed()
    }

    private fun open(address: Uri) {
        try {
            startActivity(Intent(Intent.ACTION_VIEW, address))
        } catch (e: Exception) {
            // máy không có trình duyệt
        }
    }

    /** Hỏi GitHub xem có bản phát hành mới hơn không; lỗi mạng thì bỏ qua. */
    private fun checkUpdate() = thread {
        val release = try {
            val url = URL("https://api.github.com/repos/ronvotri/book-votrivalley/releases?per_page=100")
            val connection = url.openConnection().apply { connectTimeout = 6000; readTimeout = 6000 }
            val all = JSONArray(connection.getInputStream().bufferedReader().use { it.readText() })
            val mine = (0 until all.length()).map { all.getJSONObject(it) }.filter { it.optString("tag_name").startsWith(PREFIX) }
            mine.reduceOrNull { a, b -> if (isNewer(b.optString("tag_name"), a.optString("tag_name"))) b else a }
                ?: return@thread
        } catch (e: Exception) {
            return@thread
        }
        val tag = release.optString("tag_name").removePrefix(PREFIX)
        val current = packageManager.getPackageInfo(packageName, 0).versionName ?: return@thread
        if (!isNewer(tag, current)) return@thread
        val assets = release.optJSONArray("assets") ?: return@thread
        val apk = (0 until assets.length()).map { assets.getJSONObject(it) }
            .firstOrNull { it.getString("name") == APK }?.getString("browser_download_url") ?: return@thread
        runOnUiThread {
            if (isFinishing) return@runOnUiThread
            AlertDialog.Builder(this).setTitle("Đã có bản mới $tag / New version")
                .setMessage("Tải về và cài ngay? / Download and install now?")
                .setPositiveButton("OK") { _, _ -> update(apk) }.setNegativeButton("✕", null).show()
        }
    }

    /** Tải APK rồi đưa cho Android cài; người dùng vẫn phải bấm xác nhận. */
    private fun update(address: String) = thread {
        try {
            val installer = packageManager.packageInstaller
            val params = PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL)
            params.setAppPackageName(packageName)
            val id = installer.createSession(params)
            installer.openSession(id).use { session ->
                URL(address).openStream().use { input ->
                    session.openWrite("app.apk", 0, -1).use { output ->
                        input.copyTo(output)
                        session.fsync(output)
                    }
                }
                val back = Intent(this, MainActivity::class.java).setAction(INSTALL)
                val flags = PendingIntent.FLAG_UPDATE_CURRENT or
                    (if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0)
                session.commit(PendingIntent.getActivity(this, 0, back, flags).intentSender)
            }
        } catch (e: Exception) {
            runOnUiThread { AlertDialog.Builder(this).setMessage("${e.message}").setPositiveButton("OK", null).show() }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        if (intent.action != INSTALL) return
        if (intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE) !=
            PackageInstaller.STATUS_PENDING_USER_ACTION) return
        @Suppress("DEPRECATION")
        val confirm = intent.getParcelableExtra<Intent>(Intent.EXTRA_INTENT)
        if (confirm != null) startActivity(confirm)
    }
}
