package vn.votrivalley.ocrsach

import android.app.Activity
import android.app.AlertDialog
import android.app.DownloadManager
import android.app.PendingIntent
import android.content.ClipData
import android.content.ClipboardManager
import android.widget.AdapterView
import android.widget.ArrayAdapter
import android.widget.Spinner
import android.content.pm.PackageInstaller
import android.os.Build
import android.content.ContentValues
import android.content.Intent
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Bundle
import android.os.Environment
import android.provider.DocumentsContract
import android.provider.MediaStore
import android.provider.OpenableColumns
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.widget.CheckBox
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONObject
import java.net.URL
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlin.concurrent.thread

private const val PICK_SCAN = 1
private const val PICK_IMAGES = 2
private const val PICK_MERGE = 3
private const val PICK_OUTPUT = 4
private const val PICK_COVER = 5

private const val DISCORD = "https://discord.gg/z36Hb9775K"
private const val ACCOUNT = "0161000887445"
private const val DONATE_TEXT = "Mọi dự án mình làm vẫn sẽ miễn phí.\n\nNhưng nếu bạn thích những gì mình đang làm " +
    "và muốn giúp mình có thêm thời gian để phát triển, sửa lỗi và làm thêm nhiều dự án mới, bạn có thể ủng hộ tại:" +
    "\n\nVietcombank\nLe Ngoc Hung\n$ACCOUNT"

private const val REPO = "ronvotri/book-votrivalley"
private const val INSTALL = "vn.votrivalley.ocrsach.INSTALL"
private val BG = Color.parseColor("#F5E8DA")
private val CARD = Color.parseColor("#FDF6EC")
private val FIELD = Color.parseColor("#E9EBD5")
private val LINE = Color.parseColor("#EADCCB")
private val SOFT = Color.parseColor("#F9F0E3")
private val GREEN = Color.parseColor("#2F7A45")
private val INK = Color.parseColor("#3B2A24")

class MainActivity : Activity() {
    private val prefs by lazy { getSharedPreferences("ocr", MODE_PRIVATE) }
    private lateinit var chosen: TextView
    private lateinit var place: TextView
    private lateinit var list: TextView
    private lateinit var status: TextView
    private lateinit var percent: TextView
    private lateinit var bar: ProgressBar
    private lateinit var go: TextView
    private lateinit var scanPage: LinearLayout
    private lateinit var mergePage: LinearLayout
    private lateinit var txt: CheckBox
    private lateinit var epub: CheckBox
    private lateinit var pdfBox: CheckBox
    private lateinit var adsBox: CheckBox
    private lateinit var typosBox: CheckBox
    private lateinit var language: Spinner
    private lateinit var scanOnly: LinearLayout
    private lateinit var sections: Spinner
    private val tabs = mutableListOf<TextView>()
    private val queue = mutableListOf<Pair<String, Uri>>()
    private var source: Uri? = null
    private var newCover: Uri? = null
    private lateinit var coverName: TextView
    private lateinit var coverPick: TextView
    private lateinit var coverMode: Spinner
    private lateinit var coverBook: Spinner
    private var sourceIsFolder = false
    private var merging = false
    private var busy = false

    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()

    private fun shape(color: Int, radius: Int, stroke: Int? = null) = GradientDrawable().apply {
        cornerRadius = dp(radius).toFloat()
        setColor(color)
        if (stroke != null) setStroke(dp(1), stroke)
    }

    private fun column() = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL }

    private fun row() = LinearLayout(this).apply { gravity = Gravity.CENTER_VERTICAL }

    private fun LinearLayout.put(view: View, width: Int = -1, height: Int = -2, weight: Float = 0f, top: Int = 0,
                                 left: Int = 0) {
        val params = LinearLayout.LayoutParams(if (width > 0) dp(width) else width,
            if (height > 0) dp(height) else height, weight)
        params.topMargin = dp(top)
        params.leftMargin = dp(left)
        addView(view, params)
    }

    private fun text(value: String, size: Float = 16f, bold: Boolean = false, color: Int = INK) =
        TextView(this).apply {
            text = t(value)
            textSize = size
            setTextColor(color)
            if (bold) typeface = Typeface.DEFAULT_BOLD
        }

    private fun icon(res: Int, size: Int) = resources.getDrawable(res, theme).apply {
        val h = dp(size)
        setBounds(0, 0, h * intrinsicWidth / intrinsicHeight, h)
    }

    /** Ô chữ có biểu tượng, dùng cho ô đường dẫn và nút phụ. */
    private fun chip(value: String, res: Int, color: Int, stroke: Int? = null, center: Boolean = false) =
        text(value).apply {
            gravity = if (center) Gravity.CENTER else Gravity.CENTER_VERTICAL
            background = shape(color, 14, stroke)
            setPadding(dp(16), dp(12), dp(16), dp(12))
            if (res != 0) setCompoundDrawables(icon(res, 26), null, null, null)
            compoundDrawablePadding = dp(12)
            if (center) {
                // giữ biểu tượng nằm sát chữ ở giữa nút
                setPadding(dp(20), dp(12), dp(14), dp(12))
            }
        }

    private fun link(value: String, onClick: () -> Unit) = text(value, 16f, true, GREEN).apply {
        paintFlags = paintFlags or Paint.UNDERLINE_TEXT_FLAG
        setPadding(0, dp(8), 0, dp(8))
        setOnClickListener { onClick() }
    }

    private fun divider(parent: LinearLayout) =
        parent.put(View(this).apply { setBackgroundColor(LINE) }, -1, 2, top = 18)

    private fun check(value: String, key: String, initial: Boolean = true) = CheckBox(this).apply {
        text = t(value)
        textSize = 16f
        setTextColor(INK)
        buttonTintList = ColorStateList.valueOf(GREEN)
        isChecked = prefs.getBoolean(key, initial)
        setOnCheckedChangeListener { _, on -> prefs.edit().putBoolean(key, on).apply() }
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
        head.put(headIcon("↺", "Lịch sử") { showHistory() }, 44, 44)
        head.put(headIcon("⚙", "Cài đặt") { showSettings() }, 44, 44)
        card.put(head)
        val links = row()
        links.put(chip("Discord", 0, SOFT, LINE, true).apply { setOnClickListener { openDiscord() } }, 0, -2, 1f)
        links.put(chip("💜 Donate", 0, SOFT, LINE, true).apply { setOnClickListener { showDonate() } }, 0, -2, 1f,
            left = 10)
        links.put(chip(if (Lang.english) "🌐 VI" else "🌐 EN", 0, SOFT, LINE, true).apply {
            setOnClickListener {
                if (!busy) {
                    prefs.edit().putString("ui", if (Lang.english) "vi" else "en").apply()
                    recreate()
                }
            }
        }, -2, -2, left = 10)
        card.put(links, top = 10)
        val title = row()
        title.put(text("Votri Valley Books", 25f, true), -2)
        title.put(ImageView(this).apply { setImageResource(R.drawable.cat); adjustViewBounds = true }, -2, 62, left = 10)
        card.put(title, top = 6)

        val switcher = row().apply {
            background = shape(FIELD, 14)
            setPadding(dp(4), dp(4), dp(4), dp(4))
        }
        for ((i, name) in listOf("Chuyển sách", "Ghép sách").withIndex()) {
            val tab = text(name, 15f, true).apply { gravity = Gravity.CENTER; setOnClickListener { show(i == 1) } }
            tabs.add(tab)
            switcher.put(tab, 0, 38, 1f)
        }
        card.put(switcher, top = 10)

        scanPage = column()
        scanPage.put(text("Sách scan", 19f, true), top = 18)
        chosen = chip("Chưa chọn sách", R.drawable.file, FIELD)
        scanPage.put(chosen, top = 8)
        val pickers = row()
        pickers.put(chip("Chọn file", R.drawable.folder, SOFT, LINE, true)
            .apply { setOnClickListener { pick(PICK_SCAN) } }, 0, -2, 1f)
        pickers.put(chip("Thư mục ảnh", R.drawable.picture, SOFT, LINE, true)
            .apply { setOnClickListener { pick(PICK_IMAGES) } }, 0, -2, 1f, left = 10)
        scanPage.put(pickers, top = 10)
        divider(scanPage)
        card.put(scanPage)

        mergePage = column()
        mergePage.put(text("File cần ghép", 19f, true), top = 18)
        list = text("Chưa có file. Thêm theo thứ tự muốn ghép.", 15f).apply {
            background = shape(FIELD, 14)
            setPadding(dp(16), dp(14), dp(16), dp(14))
        }
        mergePage.put(list, top = 8)
        val edit = row()
        edit.put(chip("Thêm file", R.drawable.folder, SOFT, LINE, true)
            .apply { setOnClickListener { pick(PICK_MERGE) } }, 0, -2, 1f)
        edit.put(chip("Xóa hết", R.drawable.file, SOFT, LINE, true)
            .apply { setOnClickListener { if (!busy) { queue.clear(); showQueue() } } }, 0, -2, 1f, left = 10)
        mergePage.put(edit, top = 10)
        mergePage.put(text("Cách ghép", 19f, true), top = 12)
        sections = spinner(listOf("Chia phần theo tập (mục lục)", "Đọc liền từ đầu đến cuối"))
        sections.setSelection(prefs.getInt("sections", 0))
        mergePage.put(sections, top = 6)
        divider(mergePage)
        card.put(mergePage)

        card.put(text("Nơi lưu kết quả", 19f, true), top = 16)
        val where = row()
        place = text("").apply {
            gravity = Gravity.CENTER_VERTICAL
            compoundDrawablePadding = dp(12)
            setCompoundDrawables(icon(R.drawable.folder, 26), null, null, null)
        }
        where.put(place, 0, -2, 1f)
        where.put(link("Đổi thư mục") { pick(PICK_OUTPUT) }, -2)
        card.put(where, top = 8)
        showPlace()
        divider(card)

        card.put(text("Bìa sách (EPUB)", 19f, true), top = 16)
        coverMode = spinner(listOf("Bìa của quyển", "Chèn bìa mới", "Bỏ bìa cũ, dùng bìa mới"))
        card.put(coverMode, top = 6)
        coverBook = spinner(listOf("Quyển 1"))
        card.put(coverBook)
        coverPick = chip("Thay bìa (JPG, PNG)", R.drawable.picture, SOFT, LINE, true)
            .apply { setOnClickListener { pick(PICK_COVER) } }
        card.put(coverPick, top = 6)
        coverName = text("", 14f)
        card.put(coverName, top = 4)
        coverMode.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) = showCover()
            override fun onNothingSelected(parent: AdapterView<*>?) {}
        }
        divider(card)

        scanOnly = column()
        card.put(scanOnly)
        scanOnly.put(text("Ngôn ngữ sách", 19f, true), top = 16)
        language = spinner(listOf("Tiếng Việt", "Tiếng Anh"))
        language.setSelection(prefs.getInt("language", 0))
        scanOnly.put(language, top = 6)
        scanOnly.put(text("Làm sạch chữ", 19f, true), top = 12)
        adsBox = check("Xóa watermark", "ads")
        scanOnly.put(adsBox, -2, top = 6)
        typosBox = check("Sửa lỗi chính tả", "typos")
        scanOnly.put(typosBox, -2)
        scanOnly.put(link("Từ cần xóa / sửa") { editRules() }, -2)
        divider(scanOnly)

        card.put(text("Định dạng đầu ra", 19f, true), top = 16)
        txt = check("Văn bản (.txt)", "txt")
        epub = check("Sách điện tử (.epub)", "epub")
        card.put(txt, -2, top = 6)
        card.put(epub, -2)
        pdfBox = check("PDF", "pdf", false)
        card.put(pdfBox, -2)
        divider(card)

        val state = row()
        status = text("Sẵn sàng")
        percent = text("0%")
        state.put(status, 0, -2, 1f)
        state.put(percent, -2)
        card.put(state, top = 16)
        bar = ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal)
        bar.progressTintList = ColorStateList.valueOf(GREEN)
        bar.progressBackgroundTintList = ColorStateList.valueOf(LINE)
        card.put(bar, -1, 18, top = 6)

        go = text("", 20f, true, Color.WHITE).apply {
            gravity = Gravity.CENTER
            background = shape(GREEN, 18)
            setOnClickListener { start() }
        }
        card.put(go, -1, 60, top = 22)
        val open = link("Mở thư mục kết quả") { openOutput() }.apply { gravity = Gravity.CENTER }
        card.put(open, top = 8)
        show(false)

        val root = column().apply { setPadding(dp(14), dp(14), dp(14), dp(14)) }
        root.put(card)
        setContentView(ScrollView(this).apply {
            setBackgroundColor(BG)
            addView(root)
        })
        showNews()
        checkUpdate()
    }

    /** Hiện một lần sau mỗi bản cập nhật. */
    private fun showNews() {
        val version = packageManager.getPackageInfo(packageName, 0).versionName ?: return
        if (prefs.getString("seen", "") == version) return
        AlertDialog.Builder(this).setTitle(t("🆕 Có gì mới"))
            .setMessage(t("• Đọc được sách tiếng Anh\n• Chữ cái đầu in to không còn bị mất hay sai\n• Thêm tùy chọn xóa watermark, sửa lỗi chính tả\n• Sửa lỗi không chuyển được sách trên iPhone đời cũ"))
            .setPositiveButton(t("Đã hiểu"), null)
            .setOnDismissListener { prefs.edit().putString("seen", version).apply() }
            .show()
    }

    /** Hỏi GitHub xem có bản phát hành mới hơn không; lỗi mạng thì bỏ qua. */
    private fun checkUpdate() = thread {
        val release = try {
            val url = URL("https://api.github.com/repos/$REPO/releases/latest")
            val connection = url.openConnection().apply { connectTimeout = 6000; readTimeout = 6000 }
            JSONObject(connection.getInputStream().bufferedReader().use { it.readText() })
        } catch (e: Exception) {
            return@thread
        }
        val tag = release.optString("tag_name")
        val current = packageManager.getPackageInfo(packageName, 0).versionName ?: return@thread
        if (!isNewer(tag, current)) return@thread
        val assets = release.optJSONArray("assets") ?: return@thread
        val apk = (0 until assets.length()).map { assets.getJSONObject(it) }
            .firstOrNull { it.getString("name").endsWith(".apk") }?.getString("browser_download_url") ?: return@thread
        runOnUiThread {
            if (isFinishing) return@runOnUiThread
            AlertDialog.Builder(this).setTitle(t("Đã có bản mới $tag")).setMessage(t("Tải về và cài ngay?"))
                .setPositiveButton(t("Cập nhật")) { _, _ -> update(apk) }.setNegativeButton(t("Để sau"), null).show()
        }
    }

    /** Tải APK rồi đưa cho Android cài; người dùng vẫn phải bấm xác nhận. */
    private fun update(address: String) {
        if (busy) return toast("Đang xử lý sách, hãy cập nhật sau.")
        toast("Đang tải bản mới...")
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
                    val back = Intent(this, MainActivity::class.java).setAction(INSTALL)
                    val flags = PendingIntent.FLAG_UPDATE_CURRENT or
                        (if (Build.VERSION.SDK_INT >= 31) PendingIntent.FLAG_MUTABLE else 0)
                    session.commit(PendingIntent.getActivity(this, 0, back, flags).intentSender)
                }
            } catch (e: Exception) {
                runOnUiThread { toast("Không cập nhật được: ${e.message}") }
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
            PackageInstaller.STATUS_SUCCESS -> toast("Đã cập nhật.")
            else -> toast("Chưa cài được. Nếu báo xung đột, hãy gỡ app rồi cài bản mới.")
        }
    }
    private fun headIcon(symbol: String, description: String, onClick: () -> Unit) = text(symbol, 28f).apply {
        gravity = Gravity.CENTER
        contentDescription = description
        setOnClickListener { onClick() }
    }

    private fun show(merge: Boolean) {
        if (busy) return
        merging = merge
        scanPage.visibility = if (merge) View.GONE else View.VISIBLE
        mergePage.visibility = if (merge) View.VISIBLE else View.GONE
        scanOnly.visibility = if (merge) View.GONE else View.VISIBLE
        go.text = t(if (merge) "▶  Ghép sách" else "▶  Bắt đầu OCR")
        showCover()
        tabs.forEachIndexed { i, t ->
            val on = (i == 1) == merge
            t.background = shape(if (on) GREEN else FIELD, 11)
            t.setTextColor(if (on) Color.WHITE else INK)
        }
    }

    private fun spinner(items: List<String>) = Spinner(this).apply {
        adapter = ArrayAdapter(this@MainActivity, android.R.layout.simple_spinner_dropdown_item, items.map { t(it) })
    }

    private fun showCover() {
        if (!::coverName.isInitialized) return
        val fromBook = merging && coverMode.selectedItemPosition == 0
        coverMode.visibility = if (merging) View.VISIBLE else View.GONE
        coverBook.visibility = if (fromBook) View.VISIBLE else View.GONE
        coverPick.visibility = if (fromBook) View.GONE else View.VISIBLE
        coverName.text = newCover?.takeIf { !fromBook }?.let { name(it) }
            ?: t(if (fromBook) "Dùng bìa của quyển đã chọn" else if (merging) "Chưa chọn ảnh bìa" else "Giữ bìa gốc")
    }

    private fun openDiscord() {
        if (DISCORD.isEmpty()) {
            AlertDialog.Builder(this).setMessage(t("Link Discord sẽ được cập nhật trong bản sau."))
                .setPositiveButton(t("Đóng"), null).show()
        } else startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(DISCORD)))
    }

    private fun cleanRules(): Rules? = if (!adsBox.isChecked && !typosBox.isChecked) null
    else Rules(prefs.getString("rules", "")!!, adsBox.isChecked, typosBox.isChecked)

    private fun editRules() {
        val input = EditText(this).apply {
            setText(prefs.getString("rules", ""))
            hint = t("Sách được chia sẻ bởi nhóm ABC\nĐăm phần=Đàm phán")
            minLines = 5
            gravity = Gravity.TOP
        }
        AlertDialog.Builder(this).setTitle(t("Từ cần xóa hoặc sửa"))
            .setMessage(t("Mỗi dòng một mục. Gõ chữ cần xóa, hoặc viết sai=đúng để thay."))
            .setView(column().apply { setPadding(dp(20), 0, dp(20), 0); put(input) })
            .setPositiveButton(t("Lưu")) { _, _ -> prefs.edit().putString("rules", input.text.toString()).apply() }
            .setNegativeButton(t("Hủy"), null).show()
    }

    private fun showDonate() {
        val box = column().apply { setPadding(dp(20), dp(8), dp(20), 0) }
        box.put(text(if (Lang.english) "$DONATE_EN\n\nVietcombank\nLe Ngoc Hung\n$ACCOUNT" else DONATE_TEXT, 15f).apply { gravity = Gravity.CENTER })
        box.put(ImageView(this).apply { setImageResource(R.drawable.donate_qr); adjustViewBounds = true }, -1, 320,
            top = 10)
        AlertDialog.Builder(this).setTitle(t("💜 Ủng hộ các dự án của mình"))
            .setView(ScrollView(this).apply { addView(box) })
            .setPositiveButton(t("Đóng"), null)
            .setNeutralButton(t("Chép số tài khoản")) { _, _ ->
                getSystemService(ClipboardManager::class.java)
                    .setPrimaryClip(ClipData.newPlainText(t("Số tài khoản"), ACCOUNT))
                toast("Đã chép số tài khoản.")
            }.show()
    }

    private fun output(): Uri? = prefs.getString("outdir", null)?.let(Uri::parse)

    private fun showPlace() {
        place.text = output()?.let { DocumentsContract.getTreeDocumentId(it).substringAfter(':').ifEmpty { t("Bộ nhớ máy") } }
            ?: "Downloads"
    }

    private fun pick(code: Int) {
        if (busy) return
        val intent = if (code == PICK_IMAGES || code == PICK_OUTPUT) Intent(Intent.ACTION_OPEN_DOCUMENT_TREE)
        else {
            val types = mutableListOf("application/pdf", "application/epub+zip")
            if (code == PICK_MERGE) types.add("text/plain")
            if (code == PICK_COVER) {
                types.clear()
                types.addAll(listOf("image/jpeg", "image/png"))
            }
            Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*")
                .putExtra(Intent.EXTRA_MIME_TYPES, types.toTypedArray())
                .putExtra(Intent.EXTRA_ALLOW_MULTIPLE, code == PICK_MERGE)
        }
        startActivityForResult(intent, code)
    }

    private fun name(uri: Uri): String =
        contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use {
            if (it.moveToFirst()) it.getString(0) else null
        } ?: "sach"

    private fun copy(uri: Uri, file: File): File {
        contentResolver.openInputStream(uri)!!.use { i -> file.outputStream().use { i.copyTo(it) } }
        return file
    }

    /** Chép các ảnh trong thư mục đã chọn, đánh số theo thứ tự tên file. */
    private fun copyImages(tree: Uri): File {
        val children = DocumentsContract.buildChildDocumentsUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree))
        val found = mutableListOf<Pair<String, String>>()
        contentResolver.query(children, arrayOf(DocumentsContract.Document.COLUMN_DOCUMENT_ID,
            DocumentsContract.Document.COLUMN_DISPLAY_NAME, DocumentsContract.Document.COLUMN_MIME_TYPE),
            null, null, null)?.use {
            while (it.moveToNext()) {
                if (it.getString(2).startsWith("image/")) found.add(it.getString(1) to it.getString(0))
            }
        }
        val natural = { s: String -> Regex("\\d+").replace(s.lowercase()) { it.value.padStart(8, '0') } }
        val dir = File(cacheDir, "images").apply { deleteRecursively(); mkdirs() }
        found.sortedBy { natural(it.first) }.forEachIndexed { i, image ->
            copy(DocumentsContract.buildDocumentUriUsingTree(tree, image.second), File(dir, "%06d".format(i)))
        }
        return dir
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (resultCode != RESULT_OK || data == null) return
        val clip = data.clipData
        val uris = if (clip != null) (0 until clip.itemCount).map { clip.getItemAt(it).uri }
        else listOfNotNull(data.data)
        if (uris.isEmpty()) return
        when (requestCode) {
            PICK_SCAN, PICK_IMAGES -> {
                source = uris[0]
                sourceIsFolder = requestCode == PICK_IMAGES
                chosen.text = if (sourceIsFolder) DocumentsContract.getTreeDocumentId(uris[0]).substringAfterLast('/')
                    .substringAfter(':') else name(uris[0])
            }
            PICK_MERGE -> {
                queue.addAll(uris.map { name(it) to it })
                showQueue()
            }
            PICK_COVER -> {
                newCover = uris[0]
                showCover()
            }
            PICK_OUTPUT -> {
                contentResolver.takePersistableUriPermission(uris[0],
                    Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
                prefs.edit().putString("outdir", uris[0].toString()).apply()
                showPlace()
            }
        }
    }

    private fun showQueue() {
        list.text = if (queue.isEmpty()) t("Chưa có file. Thêm theo thứ tự muốn ghép.")
        else queue.mapIndexed { i, f -> "${i + 1}. ${f.first}" }.joinToString("\n")
        coverBook.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_dropdown_item,
            (1..maxOf(1, queue.size)).map { t("Quyển $it") })
    }

    private fun start() {
        if (busy) return
        val wanted = listOfNotNull("txt".takeIf { txt.isChecked }, "epub".takeIf { epub.isChecked },
            "pdf".takeIf { pdfBox.isChecked })
        if (wanted.isEmpty()) return toast("Hãy chọn ít nhất một định dạng.")
        if (merging) {
            val mode = listOf("book", "new", "replace")[coverMode.selectedItemPosition]
            if (queue.isEmpty() || (queue.size < 2 && mode == "book")) {
                return toast("Cần ít nhất 2 file để ghép (1 file nếu chỉ thay bìa).")
            }
            if (mode != "book" && newCover == null) return toast("Hãy chọn ảnh bìa mới.")
            val index = coverBook.selectedItemPosition.coerceAtLeast(0)
            val art = newCover
            val items = queue.toList()
            val parts = sections.selectedItemPosition == 0
            prefs.edit().putInt("sections", sections.selectedItemPosition).apply()
            run("Đang ghép", wanted) { progress ->
                val files = items.mapIndexed { i, f -> f.first to copy(f.second, File(cacheDir, "in$i")) }
                val picture = if (mode == "book") null else copy(art!!, File(cacheDir, "cover"))
                Engine(this).merge(files, "${items[0].first.substringBeforeLast('.')} (${if (Lang.english) "merged" else "ghép"})", mode, index,
                    picture, parts = parts, progress = progress)
            }
        } else {
            val uri = source ?: return toast("Hãy chọn sách trước.")
            val folder = sourceIsFolder
            val label = chosen.text.toString()
            val art = newCover
            val lang = if (language.selectedItemPosition == 1) "eng" else "vie"
            prefs.edit().putInt("language", language.selectedItemPosition).apply()
            // sửa lỗi chính tả chỉ dành cho tiếng Việt
            val rules = cleanRules()?.let { if (lang == "eng") it.copy(typos = false) else it }
            run("Đang nhận dạng", wanted) { progress ->
                val pdf = !folder && (label.lowercase().endsWith(".pdf") || contentResolver.getType(uri) == "application/pdf")
                val input = if (folder) copyImages(uri) else copy(uri, File(cacheDir, "in0"))
                val title = if (folder) label else label.substringBeforeLast('.')
                Engine(this).convert(input, pdf, "$title - OCR", art?.let { copy(it, File(cacheDir, "cover")) },
                    rules, lang, progress)
            }
        }
    }

    private fun toast(message: String) {
        status.text = t(message)
    }

    /** Lưu vào thư mục đã chọn, mặc định là Downloads. */
    private fun save(file: File) {
        val type = when (file.extension) { "epub" -> "application/epub+zip"; "pdf" -> "application/pdf"; else -> "text/plain" }
        val tree = output()
        val target = if (tree != null) {
            val folder = DocumentsContract.buildDocumentUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree))
            DocumentsContract.createDocument(contentResolver, folder, type, file.name)
        } else {
            val values = ContentValues().apply {
                put(MediaStore.Downloads.DISPLAY_NAME, file.name)
                put(MediaStore.Downloads.MIME_TYPE, type)
                put(MediaStore.Downloads.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS)
            }
            contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
        } ?: error("Không tạo được file ${file.name}. Hãy đổi thư mục lưu.")
        contentResolver.openOutputStream(target)!!.use { o -> file.inputStream().use { it.copyTo(o) } }
    }

    private fun run(label: String, wanted: List<String>, job: ((Int, Int) -> Unit) -> List<File>) {
        busy = true
        go.alpha = 0.5f
        bar.progress = 0
        percent.text = "0%"
        status.text = t("$label...")
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        thread {
            val result = try {
                val files = job { done, total ->
                    runOnUiThread {
                        bar.max = total
                        bar.progress = done
                        percent.text = "${done * 100 / total}%"
                        status.text = t("$label $done/$total. Giữ app đang mở.")
                    }
                }.filter { it.extension in wanted }
                check(files.isNotEmpty()) { "Định dạng đã chọn không xuất được (ghép từ PDF chỉ ra EPUB)." }
                files.forEach { save(it) }
                Result.success(files.map { it.name })
            } catch (e: Throwable) {
                Result.failure(e)
            }
            runOnUiThread { finishJob(result) }
        }
    }

    private fun finishJob(result: Result<List<String>>) {
        busy = false
        go.alpha = 1f
        window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        result.onSuccess { names ->
            bar.progress = bar.max
            percent.text = "100%"
            status.text = t("Xong rồi! Đã lưu ${names.size} file.")
            val time = SimpleDateFormat("dd/MM/yyyy HH:mm", Locale.US).format(Date())
            val old = prefs.getString("history", "")!!.lines().filter { it.isNotBlank() }
            prefs.edit().putString("history", (names.map { "$it\n" + time } .map { it.replace("\n", " · ") } + old)
                .take(40).joinToString("\n")).apply()
        }.onFailure { status.text = t("Lỗi: ${it.message}") }
    }

    private fun openOutput() {
        val tree = output()
        val intent = if (tree == null) Intent(DownloadManager.ACTION_VIEW_DOWNLOADS)
        else Intent(Intent.ACTION_VIEW).setDataAndType(
            DocumentsContract.buildDocumentUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree)),
            DocumentsContract.Document.MIME_TYPE_DIR).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        try {
            startActivity(intent)
        } catch (e: Exception) {
            toast("Hãy mở ứng dụng Tệp để xem thư mục kết quả.")
        }
    }

    private fun showHistory() {
        val history = prefs.getString("history", "")!!
        AlertDialog.Builder(this).setTitle(t("Lịch sử")).setMessage(history.ifBlank { t("Chưa có file nào.") })
            .setPositiveButton(t("Đóng"), null)
            .setNeutralButton(t("Xóa lịch sử")) { _, _ -> prefs.edit().remove("history").apply() }.show()
    }

    private fun showSettings() {
        AlertDialog.Builder(this).setTitle(t("Cài đặt"))
            .setMessage(if (Lang.english) "Books are processed on this phone and sent nowhere.\n\nSave folder: ${place.text}"
            else "Sách được xử lý ngay trên điện thoại, không gửi đi đâu.\n\nNơi lưu hiện tại: ${place.text}")
            .setPositiveButton(t("Đóng"), null)
            .setNeutralButton(t("Lưu vào Downloads")) { _, _ ->
                prefs.edit().remove("outdir").apply()
                showPlace()
            }.show()
    }
}
