package vn.votrivalley.removead

import android.app.Activity
import android.app.AlertDialog
import android.app.PendingIntent
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.content.pm.PackageInstaller
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.view.Gravity
import android.view.View
import android.widget.CheckBox
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONArray
import java.net.URL
import kotlin.concurrent.thread

object Lang {
    var english = false
    fun t(vi: String, en: String) = if (english) en else vi
}

fun t(vi: String, en: String) = Lang.t(vi, en)

private const val DISCORD = "https://discord.gg/z36Hb9775K"
private const val ACCOUNT = "0161000887445"
private const val INSTALL = "vn.votrivalley.removead.INSTALL"

val BG = Color.parseColor("#F5E8DA")
val CARD = Color.parseColor("#FDF6EC")
val FIELD = Color.parseColor("#E9EBD5")
val LINE = Color.parseColor("#EADCCB")
val SOFT = Color.parseColor("#F9F0E3")
val GREEN = Color.parseColor("#2F7A45")
val INK = Color.parseColor("#3B2A24")

/** Khung chung của app VotriValley: đầu trang, bảng Có gì mới, tự cập nhật và vài hàm dựng giao diện. */
abstract class Shell : Activity() {
    abstract val appName: String
    abstract val tagPrefix: String
    abstract val apkName: String
    abstract fun news(): String

    /** Dựng phần riêng của app vào thẻ trắng. */
    abstract fun build(card: LinearLayout)

    val prefs by lazy { getSharedPreferences("app", MODE_PRIVATE) }
    var busy = false

    fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()

    fun shape(color: Int, radius: Int, stroke: Int? = null) = GradientDrawable().apply {
        cornerRadius = dp(radius).toFloat()
        setColor(color)
        if (stroke != null) setStroke(dp(1), stroke)
    }

    fun column() = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }

    fun row() = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }

    fun LinearLayout.put(view: View, width: Int = -1, height: Int = -2, weight: Float = 0f, top: Int = 0, left: Int = 0) {
        val params = LinearLayout.LayoutParams(if (width > 0) dp(width) else width,
            if (height > 0) dp(height) else height, weight)
        params.topMargin = dp(top)
        params.leftMargin = dp(left)
        addView(view, params)
    }

    fun text(value: String, size: Float = 16f, bold: Boolean = false, color: Int = INK) = TextView(this).apply {
        text = value
        textSize = size
        setTextColor(color)
        if (bold) typeface = Typeface.DEFAULT_BOLD
    }

    fun button(value: String, main: Boolean = false, onClick: () -> Unit) =
        text(value, if (main) 19f else 16f, main, if (main) Color.WHITE else INK).apply {
            gravity = Gravity.CENTER
            background = if (main) shape(GREEN, 18) else shape(SOFT, 14, LINE)
            setPadding(dp(16), dp(if (main) 16 else 12), dp(16), dp(if (main) 16 else 12))
            setOnClickListener { onClick() }
        }

    fun input(value: String = "") = EditText(this).apply {
        background = shape(FIELD, 14)
        setTextColor(INK)
        textSize = 15f
        setPadding(dp(16), dp(12), dp(16), dp(12))
        setText(value)
    }

    fun check(value: String, initial: Boolean = false) = CheckBox(this).apply {
        text = value
        textSize = 16f
        setTextColor(INK)
        buttonTintList = ColorStateList.valueOf(GREEN)
        isChecked = initial
    }

    fun progressBar() = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal).apply {
        progressTintList = ColorStateList.valueOf(GREEN)
        progressBackgroundTintList = ColorStateList.valueOf(LINE)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Lang.english = prefs.getString("ui", "vi") == "en"
        window.statusBarColor = BG
        window.navigationBarColor = BG
        window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR
        val card = column().apply {
            background = shape(CARD, 28)
            setPadding(dp(22), dp(20), dp(22), dp(24))
        }
        val head = row()
        head.put(ImageView(this).apply { setImageResource(R.drawable.logo); adjustViewBounds = true }, -2, 62)
        head.put(View(this), 0, 1, 1f)
        head.put(appsButton(), 44, 44)
        card.put(head)
        val links = row()
        links.put(button("Discord") { open(DISCORD) }, 0, -2, 1f)
        links.put(button("💜 Donate") { donate() }, 0, -2, 1f, left = 10)
        links.put(button(if (Lang.english) "🌐 VI" else "🌐 EN") {
            if (!busy) {
                prefs.edit().putString("ui", if (Lang.english) "vi" else "en").apply()
                recreate()
            }
        }, -2, -2, left = 10)
        card.put(links, top = 10)
        val heading = row()
        heading.put(text(appName, 22f, true), -2)
        heading.put(ImageView(this).apply { setImageResource(R.drawable.cat); adjustViewBounds = true }, -2, 56, left = 8)
        card.put(heading, top = 6)
        build(card)
        val root = column().apply { setPadding(dp(14), dp(14), dp(14), dp(14)) }
        root.put(card)
        setContentView(ScrollView(this).apply {
            setBackgroundColor(BG)
            addView(root)
        })
        showNews()
        checkUpdate()
    }

    fun open(address: String) {
        try {
            startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(address)))
        } catch (e: Exception) {
            open(t("Không mở được liên kết.", "Could not open the link."), "")
        }
    }

    private fun open(title: String, message: String) {
        AlertDialog.Builder(this).setTitle(title).setMessage(message).setPositiveButton("OK", null).show()
    }

    private fun donate() {
        val box = column().apply { setPadding(dp(20), dp(8), dp(20), 0) }
        val words = t("Mọi dự án mình làm vẫn sẽ miễn phí.\n\nNhưng nếu bạn thích những gì mình đang làm và muốn giúp mình " +
            "có thêm thời gian để phát triển, sửa lỗi và làm thêm nhiều dự án mới, bạn có thể ủng hộ tại:",
            "All my projects stay free.\n\nIf you like them and want to help me find more time to improve them and build " +
                "new ones, you can support me here:")
        box.put(text("$words\n\nVietcombank\nLe Ngoc Hung\n$ACCOUNT", 15f).apply { gravity = Gravity.CENTER })
        box.put(ImageView(this).apply { setImageResource(R.drawable.donate_qr); adjustViewBounds = true }, -1, 320, top = 10)
        AlertDialog.Builder(this).setTitle(t("💜 Ủng hộ các dự án của mình", "💜 Support my projects"))
            .setView(ScrollView(this).apply { addView(box) })
            .setPositiveButton(t("Đóng", "Close"), null)
            .setNeutralButton(t("Chép số tài khoản", "Copy account number")) { _, _ ->
                getSystemService(ClipboardManager::class.java).setPrimaryClip(ClipData.newPlainText("account", ACCOUNT))
            }.show()
    }

    /** Hiện một lần sau mỗi bản cập nhật. */
    private fun showNews() {
        val version = packageManager.getPackageInfo(packageName, 0).versionName ?: return
        if (prefs.getString("seen", "") == version) return
        AlertDialog.Builder(this).setTitle(t("🆕 Có gì mới", "🆕 What's new"))
            .setMessage(news())
            .setPositiveButton(t("Đã hiểu", "Got it"), null)
            .setOnDismissListener { prefs.edit().putString("seen", version).apply() }
            .show()
    }

    /** Hỏi GitHub xem có bản phát hành mới hơn không; lỗi mạng thì bỏ qua. */
    private fun checkUpdate() = thread {
        val release = try {
            val url = URL("https://api.github.com/repos/ronvotri/book-votrivalley/releases?per_page=100")
            val connection = url.openConnection().apply { connectTimeout = 6000; readTimeout = 6000 }
            val all = JSONArray(connection.getInputStream().bufferedReader().use { it.readText() })
            val mine = (0 until all.length()).map { all.getJSONObject(it) }
                .filter { it.optString("tag_name").startsWith(tagPrefix) }
            mine.reduceOrNull { a, b -> if (isNewer(b.optString("tag_name"), a.optString("tag_name"))) b else a }
                ?: return@thread
        } catch (e: Exception) {
            return@thread
        }
        val tag = release.optString("tag_name").removePrefix(tagPrefix)
        val current = packageManager.getPackageInfo(packageName, 0).versionName ?: return@thread
        if (!isNewer(tag, current)) return@thread
        val assets = release.optJSONArray("assets") ?: return@thread
        val apk = (0 until assets.length()).map { assets.getJSONObject(it) }
            .firstOrNull { it.getString("name") == apkName }?.getString("browser_download_url") ?: return@thread
        runOnUiThread {
            if (isFinishing) return@runOnUiThread
            AlertDialog.Builder(this).setTitle(t("Đã có bản mới $tag", "Version $tag is available"))
                .setMessage(t("Tải về và cài ngay?", "Download and install now?"))
                .setPositiveButton(t("Cập nhật", "Update")) { _, _ -> update(apk) }
                .setNegativeButton(t("Để sau", "Later"), null).show()
        }
    }

    /** Tải APK rồi đưa cho Android cài; người dùng vẫn phải bấm xác nhận. */
    private fun update(address: String) {
        if (busy) return
        thread {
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
                    val back = Intent(this, javaClass).setAction(INSTALL)
                    val flags = PendingIntent.FLAG_UPDATE_CURRENT or
                        (if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0)
                    session.commit(PendingIntent.getActivity(this, 0, back, flags).intentSender)
                }
            } catch (e: Exception) {
                runOnUiThread { open(t("Không cập nhật được", "Update failed"), "${e.message}") }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        if (intent.action != INSTALL) return
        when (intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE)) {
            PackageInstaller.STATUS_PENDING_USER_ACTION -> {
                @Suppress("DEPRECATION")
                val confirm = intent.getParcelableExtra<Intent>(Intent.EXTRA_INTENT)
                if (confirm != null) startActivity(confirm)
            }
            PackageInstaller.STATUS_SUCCESS -> {}
            else -> open(t("Chưa cài được", "Not installed"),
                t("Nếu báo xung đột, hãy gỡ app rồi cài bản mới.", "If there is a conflict, uninstall the app first."))
        }
    }
}
