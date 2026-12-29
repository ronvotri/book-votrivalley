package vn.votrivalley.ocrsach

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

/** Nút và bảng VotriValley Apps của bản Android: chỉ liệt kê bản Android. */
private class Entry(val icon: Int, val name: String, val vi: String, val en: String, val pkg: String?, val page: String)

private const val RELEASES = "https://github.com/ronvotri/book-votrivalley/releases"
private const val GREEN_DOT = 0xFF2F7A45.toInt()
private const val TEXT_INK = 0xFF3B2A24.toInt()

private val ENTRIES = listOf(
    Entry(R.drawable.hub_books, "VotriValley Books", "Sách scan → ebook chữ, ghép sách", "Scanned books → text ebooks, merge",
        "vn.votrivalley.ocrsach", "$RELEASES/latest"),
    Entry(R.drawable.hub_comics, "VotriValley Comics", "Ảnh, PDF → ebook truyện tranh", "Images, PDF → comic ebooks",
        "vn.votrivalley.comics", "$RELEASES?q=comics&expanded=true"),
    Entry(R.drawable.hub_cleaner, "VotriValley RemoveAD", "Lọc ảnh quảng cáo trong truyện", "Remove ad images from comics",
        null, "$RELEASES?expanded=true&q=removead"),
    Entry(R.drawable.hub_downloader, "VotriValley DownPic", "Tải ảnh và PDF từ trang web",
        "Download images and PDFs from web pages", null, "$RELEASES?expanded=true&q=downpic"),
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
        val launch = app.pkg?.let { packageManager.getLaunchIntentForPackage(it) }
        val current = app.pkg == packageName
        val there = current || launch != null
        val side = label(if (there) tr("Mở", "Open") else tr("Tải về", "Get"), 15f, GREEN_DOT).apply {
            paint.isFakeBoldText = true
            setPadding(px(10), px(12), px(4), px(12))
            setOnClickListener {
                if (current) dialog?.dismiss()
                else startActivity(launch ?: Intent(Intent.ACTION_VIEW, Uri.parse(app.page)))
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
