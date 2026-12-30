package vn.votrivalley.removead

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.view.Gravity
import android.view.View
import android.widget.ImageButton
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONArray
import java.net.URL
import kotlin.concurrent.thread

/** Nút và bảng VotriValley Apps của bản Android: chỉ liệt kê bản Android. */
private class Entry(val icon: Int, val name: String, val vi: String, val en: String, val pkg: String, val page: String,
                    val prefix: String, val asset: String)

private const val RELEASES = "https://github.com/ronvotri/book-votrivalley/releases"
private const val API = "https://api.github.com/repos/ronvotri/book-votrivalley/releases?per_page=100"
private const val GREEN_DOT = 0xFF2F7A45.toInt()
private const val TEXT_INK = 0xFF3B2A24.toInt()

private val ENTRIES = listOf(
    Entry(R.drawable.hub_books, "VotriValley Books", "Sách scan → ebook chữ, ghép sách", "Scanned books → text ebooks, merge",
        "vn.votrivalley.ocrsach", "$RELEASES/latest",
        "v", "VotriValleyBooks-Android.apk"),
    Entry(R.drawable.hub_comics, "VotriValley Comics", "Ảnh, PDF → ebook truyện tranh", "Images, PDF → comic ebooks",
        "vn.votrivalley.comics", "$RELEASES?q=comics&expanded=true",
        "comics-v", "VotriValleyComics-Android.apk"),
    Entry(R.drawable.hub_reader, "VotriValley Reader", "Đọc sách, truyện và nhớ chỗ đang đọc", "Read books and comics, keeps your place",
        "vn.votrivalley.reader", "$RELEASES?q=reader&expanded=true",
        "reader-v", "VotriValley-Reader-Android.apk"),
    Entry(R.drawable.hub_cleaner, "VotriValley RemoveAD", "Lọc ảnh quảng cáo trong truyện", "Remove ad images from comics",
        "vn.votrivalley.removead", "$RELEASES?q=removead&expanded=true",
        "removead-v", "VotriValley-RemoveAD-Android.apk"),
    Entry(R.drawable.hub_downloader, "VotriValley DownPic", "Tải ảnh và PDF từ trang web",
        "Download images and PDFs from web pages", "vn.votrivalley.downpic", "$RELEASES?q=downpic&expanded=true",
        "downpic-v", "VotriValley-DownPic-Android.apk"),
)

private fun Activity.px(v: Int) = (v * resources.displayMetrics.density).toInt()

fun Activity.appsButton(): View = ImageButton(this).apply {
    setImageResource(R.drawable.hub_apps)
    scaleType = ImageView.ScaleType.FIT_CENTER
    setPadding(px(12), px(12), px(12), px(12))
    background = GradientDrawable().apply { shape = GradientDrawable.OVAL; setColor(GREEN_DOT) }
    contentDescription = "VotriValley Apps"
    setOnClickListener { showApps() }
}

private fun Activity.label(value: String, size: Float, color: Int = TEXT_INK) = TextView(this).apply {
    text = value
    textSize = size
    setTextColor(color)
}

/** Tải thẳng file của bản mới nhất; không hỏi được GitHub thì mở trang phát hành. */
private fun Activity.download(app: Entry) = thread {
    val link = try {
        val connection = URL(API).openConnection().apply { connectTimeout = 6000; readTimeout = 6000 }
        val releases = JSONArray(connection.getInputStream().bufferedReader().use { it.readText() })
        val newest = (0 until releases.length()).map { releases.getJSONObject(it) }
            .filter { it.getString("tag_name").startsWith(app.prefix) && !it.optBoolean("draft") }
            .maxByOrNull { release ->
                Regex("\\d+").findAll(release.getString("tag_name")).fold(0L) { sum, part -> sum * 1000 + part.value.toLong() }
            }
        val files = newest!!.getJSONArray("assets")
        (0 until files.length()).map { files.getJSONObject(it) }.first { it.getString("name") == app.asset }
            .getString("browser_download_url")
    } catch (e: Exception) {
        app.page
    }
    runOnUiThread { startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(link))) }
}

private fun Activity.showApps() {
    var dialog: AlertDialog? = null
    fun tr(vi: String, en: String) = if (Lang.english) en else vi
    val list = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(px(16), px(8), px(16), 0) }
    for (app in ENTRIES) {
        val row = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL; setPadding(0, px(8), 0, px(8)) }
        row.addView(ImageView(this).apply { setImageResource(app.icon) }, px(48), px(48))
        val text = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(px(10), 0, px(8), 0) }
        text.addView(label(app.name, 15f).apply { paint.isFakeBoldText = true })
        text.addView(label(tr(app.vi, app.en), 12f))
        row.addView(text, LinearLayout.LayoutParams(0, -2, 1f))
        val launch = packageManager.getLaunchIntentForPackage(app.pkg)
        val current = app.pkg == packageName
        val there = current || launch != null
        val side = label(if (there) tr("Mở", "Open") else tr("Tải về", "Get"), 15f, GREEN_DOT).apply {
            paint.isFakeBoldText = true
            setPadding(px(10), px(12), px(4), px(12))
            setOnClickListener {
                if (current) dialog?.dismiss()
                else if (launch != null) startActivity(launch)
                else download(app)
            }
        }
        row.addView(side)
        list.addView(row)
    }
    dialog = AlertDialog.Builder(this).setTitle("VotriValley Apps")
        .setView(ScrollView(this).apply { addView(list) })
        .setPositiveButton(tr("Đóng", "Close"), null)
        .show()
}
