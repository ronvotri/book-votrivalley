package vn.votrivalley.comics

import android.app.Activity
import android.app.AlertDialog
import android.app.DownloadManager
import android.app.PendingIntent
import android.content.ClipData
import android.content.ClipboardManager
import android.content.ContentValues
import android.content.Intent
import android.content.pm.PackageInstaller
import android.content.res.ColorStateList
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.provider.DocumentsContract
import android.provider.MediaStore
import android.provider.OpenableColumns
import android.text.Editable
import android.text.InputType
import android.text.TextWatcher
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.widget.AdapterView
import android.widget.ArrayAdapter
import android.widget.CheckBox
import android.widget.EditText
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.ProgressBar
import android.widget.ScrollView
import android.widget.Spinner
import android.widget.TextView
import org.json.JSONArray
import java.io.File
import java.net.URL
import kotlin.concurrent.thread

private const val PICK_FILES = 1
private const val PICK_FOLDER = 2
private const val PICK_MERGE = 3
private const val PICK_OUTPUT = 4
private const val PICK_COVER = 5

private const val DISCORD = "https://discord.gg/z36Hb9775K"
private const val ACCOUNT = "0161000887445"
private const val DONATE_TEXT = "Mọi dự án mình làm vẫn sẽ miễn phí.\n\nNhưng nếu bạn thích những gì mình đang làm " +
    "và muốn giúp mình có thêm thời gian để phát triển, sửa lỗi và làm thêm nhiều dự án mới, bạn có thể ủng hộ tại:" +
    "\n\nVietcombank\nLe Ngoc Hung\n$ACCOUNT"

private const val REPO = "ronvotri/book-votrivalley"  // chung repo với Books
private const val PREFIX = "comics-v"  // thẻ phát hành của riêng Comics
private const val INSTALL = "vn.votrivalley.comics.INSTALL"
private const val NEWS = "• RemoveAD và DownPic có bản web, dùng được trên iPhone\n• Bấm “Tải về” là tải luôn file"
private val BG = Color.parseColor("#F5E8DA")
private val CARD = Color.parseColor("#FDF6EC")
private val FIELD = Color.parseColor("#E9EBD5")
private val LINE = Color.parseColor("#EADCCB")
private val SOFT = Color.parseColor("#F9F0E3")
private val GREEN = Color.parseColor("#2F7A45")
private val INK = Color.parseColor("#3B2A24")

private fun human(n: Long) = if (n >= 1048576) String.format("%.1f MB", n / 1048576.0) else "${maxOf(1, (n + 512) / 1024)} KB"

class MainActivity : Activity() {
    private val prefs by lazy { getSharedPreferences("comics", MODE_PRIVATE) }
    private lateinit var place: TextView
    private lateinit var count: TextView
    private lateinit var list: TextView
    private lateinit var queueList: TextView
    private lateinit var status: TextView
    private lateinit var percent: TextView
    private lateinit var bar: ProgressBar
    private lateinit var go: TextView
    private lateinit var makePage: LinearLayout
    private lateinit var mergePage: LinearLayout
    private lateinit var nameBox: EditText
    private lateinit var joinTitle: EditText
    private lateinit var mode: Spinner
    private lateinit var joinMode: Spinner
    private lateinit var preset: Spinner
    private lateinit var coverMode: Spinner
    private lateinit var coverBook: Spinner
    private lateinit var coverName: TextView
    private lateinit var coverPick: TextView
    private lateinit var artName: TextView
    private lateinit var preview: LinearLayout
    private lateinit var smartBox: LinearLayout
    private lateinit var tip: TextView
    private lateinit var eachBox: EditText
    private lateinit var plan: TextView
    private var sizes = listOf<Long>()
    private var best = 1
    @Volatile private var round = 0
    private val boxes = mutableMapOf<String, CheckBox>()
    private val tabs = mutableListOf<TextView>()
    private val pages = mutableListOf<Page>()
    private val books = mutableListOf<Pair<String, List<Page>>>()
    private var art: Page? = null
    private var joinArt: Page? = null
    private var suggested = ""
    private var joinSuggested = ""
    private var serial = 0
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
        File(cacheDir, "in").deleteRecursively()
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
        val heading = row()
        heading.put(text("VotriValley Comics", 24f, true), -2)
        heading.put(ImageView(this).apply { setImageResource(R.drawable.cat); adjustViewBounds = true }, -2, 56, left = 8)
        card.put(heading, top = 6)

        val switcher = row().apply {
            background = shape(FIELD, 14)
            setPadding(dp(4), dp(4), dp(4), dp(4))
        }
        for ((i, name) in listOf("Chuyển truyện", "Ghép truyện").withIndex()) {
            val tab = text(name, 15f, true).apply { gravity = Gravity.CENTER; setOnClickListener { show(i == 1) } }
            tabs.add(tab)
            switcher.put(tab, 0, 38, 1f)
        }
        card.put(switcher, top = 10)

        makePage = column()
        makePage.put(text("Trang truyện", 19f, true), top = 18)
        list = field("Chưa có trang nào")
        makePage.put(list, top = 8)
        val pickers = row()
        pickers.put(button("Thêm file", R.drawable.file) { pick(PICK_FILES) }, 0, -2, 1f)
        pickers.put(button("Thêm thư mục", R.drawable.folder) { pick(PICK_FOLDER) }, 0, -2, 1f, left = 10)
        makePage.put(pickers, top = 10)
        makePage.put(button("Xóa hết", 0) { pages.clear(); showPages() }, top = 8)
        count = text("Chưa có trang nào", 14f, color = GREEN)
        makePage.put(count, top = 6)
        makePage.put(text("Chia phần", 19f, true), top = 12)
        mode = spinner(listOf("Đọc liền từ đầu đến cuối", "Chia phần theo tập (mục lục)", "Mỗi tập một file riêng",
            "Chia tập thông minh"))
        mode.setSelection(prefs.getInt("mode", TOC))
        makePage.put(mode, top = 6)
        smartBox = smartPanel()
        makePage.put(smartBox, top = 6)
        mode.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) = recount()
            override fun onNothingSelected(parent: AdapterView<*>?) {}
        }
        makePage.put(text("Tên truyện", 19f, true), top = 12)
        nameBox = input()
        makePage.put(nameBox, top = 6)
        makePage.put(text("Chất lượng", 19f, true), top = 12)
        preset = spinner(listOf("Giữ nét (nên dùng)", "Thu nhỏ cho nhẹ"))
        preset.setSelection(prefs.getInt("preset", 0))
        makePage.put(preset, top = 6)
        preset.onItemSelectedListener = mode.onItemSelectedListener
        makePage.put(button("Xem thử", R.drawable.picture) { showPreview() }, top = 6)
        preview = row()
        makePage.put(preview, top = 8)
        option(makePage, "Chuyển trắng đen", "gray")
        option(makePage, "Cắt viền trắng", "crop")
        option(makePage, "Tách trang đôi", "split")
        option(makePage, "Đọc phải → trái (manga)", "rtl")
        option(makePage, "Cắt trang dài (webtoon)", "webtoon")
        for (key in listOf("gray", "crop", "split", "webtoon")) boxes.getValue(key).setOnClickListener { recount() }
        makePage.put(text("Bìa", 19f, true), top = 12)
        makePage.put(button("Chọn ảnh bìa", R.drawable.picture) { pick(PICK_COVER) }, top = 6)
        artName = text("Bìa: trang đầu", 14f)
        makePage.put(artName, top = 4)
        divider(makePage)
        card.put(makePage)

        mergePage = column()
        mergePage.put(text("Các tập cần ghép (theo thứ tự)", 19f, true), top = 18)
        queueList = field("Chưa có tập nào. Thêm theo thứ tự muốn ghép.")
        mergePage.put(queueList, top = 8)
        mergePage.put(button("Thêm file", R.drawable.folder) { pick(PICK_MERGE) }, top = 10)
        val edit = row()
        edit.put(button("Đảo thứ tự", 0) { books.reverse(); showBooks() }, 0, -2, 1f)
        edit.put(button("Bỏ file cuối", 0) { books.removeLastOrNull(); showBooks() }, 0, -2, 1f, left = 8)
        edit.put(button("Xóa hết", 0) { books.clear(); showBooks() }, 0, -2, 1f, left = 8)
        mergePage.put(edit, top = 8)
        mergePage.put(text("Tên truyện", 19f, true), top = 12)
        joinTitle = input()
        mergePage.put(joinTitle, top = 6)
        mergePage.put(text("Bìa", 19f, true), top = 12)
        coverMode = spinner(listOf("Lấy bìa của một tập", "Chèn bìa mới", "Bỏ bìa các tập, dùng bìa mới"))
        mergePage.put(coverMode, top = 6)
        coverBook = spinner(listOf("Tập 1"))
        mergePage.put(coverBook)
        coverPick = button("Chọn ảnh bìa", R.drawable.picture) { pick(PICK_COVER) }
        mergePage.put(coverPick, top = 6)
        coverName = text("Chưa chọn ảnh bìa", 14f)
        mergePage.put(coverName, top = 4)
        coverMode.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
            override fun onItemSelected(parent: AdapterView<*>?, view: View?, position: Int, id: Long) = showCover()
            override fun onNothingSelected(parent: AdapterView<*>?) {}
        }
        mergePage.put(text("Chia phần", 19f, true), top = 12)
        joinMode = spinner(listOf("Đọc liền từ đầu đến cuối", "Chia phần theo tập (mục lục)"))
        joinMode.setSelection(prefs.getInt("joinMode", TOC))
        mergePage.put(joinMode, top = 6)
        option(mergePage, "Đọc phải → trái (manga)", "joinrtl")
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

        card.put(text("Định dạng đầu ra", 19f, true), top = 16)
        option(card, "CBZ", "cbz", true)
        option(card, "EPUB", "epub")
        option(card, "PDF", "pdf")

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
        card.put(link("Mở thư mục kết quả") { openOutput() }.apply { gravity = Gravity.CENTER }, top = 8)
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

    private fun smartPanel() = column().apply {
        background = shape(SOFT, 14, LINE)
        setPadding(dp(14), dp(12), dp(14), dp(12))
        visibility = View.GONE
        tip = text("", 14f, true, GREEN)
        put(tip)
        put(text("Chia nhỏ giúp máy đọc sách mở và lật trang nhanh hơn.", 13f), top = 4)
        put(text("Số tập mỗi file", 14f), top = 8)
        eachBox = input().apply {
            inputType = InputType.TYPE_CLASS_NUMBER
            gravity = Gravity.CENTER
            addTextChangedListener(object : TextWatcher {
                override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
                override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {}
                override fun afterTextChanged(s: Editable?) = showPlan()
            })
        }
        val controls = row()
        controls.put(button("−", 0) { eachBox.setText("${maxOf(1, perFile() - 1)}") }, 48)
        controls.put(eachBox, 64, left = 8)
        controls.put(button("+", 0) { eachBox.setText("${minOf(perFile() + 1, maxOf(1, sizes.size))}") }, 48, left = 8)
        controls.put(button("Dùng gợi ý", 0) { eachBox.setText("$best") }, 0, -2, 1f, left = 8)
        put(controls, top = 4)
        plan = text("", 14f)
        put(plan, top = 8)
    }

    private fun perFile() =
        (eachBox.text.toString().toIntOrNull()?.takeIf { it > 0 } ?: best).coerceAtMost(maxOf(1, sizes.size))

    private fun showPlan() {
        var from = 1
        plan.text = if (sizes.size < 2) "" else sizes.chunked(perFile()).mapIndexed { k, part ->
            val to = from + part.size - 1
            val line = t("Phần ${k + 1}: tập ${span(from, to)} · khoảng ${human(part.sum())}")
            from = to + 1
            line
        }.joinToString("\n")
    }

    /** Gợi ý chia tập: ước lại dung lượng khi danh sách trang hoặc chất lượng đổi. */
    private fun recount() {
        val mine = ++round
        val smart = mode.selectedItemPosition == SMART
        smartBox.visibility = if (smart) View.VISIBLE else View.GONE
        if (!smart) return
        sizes = emptyList()
        showPlan()
        val volumes = volumesOf(pages.toList())
        if (volumes.size < 2) {
            tip.text = t("Thêm thư mục có nhiều tập để xem gợi ý chia.")
            return
        }
        tip.text = t("Đang ước dung lượng...")
        val o = options()
        thread {
            if (mine != round) return@thread
            val found = try {
                volumeSizes(volumes, o)
            } catch (e: Throwable) {
                runOnUiThread { if (mine == round) tip.text = t("Lỗi: ${e.message}") }
                return@thread
            }
            runOnUiThread {
                if (mine != round) return@runOnUiThread
                sizes = found
                best = suggestEach(found)
                val total = human(found.sum())
                tip.text = t(if (best < found.size) "${found.size} tập, khoảng $total. Gợi ý: $best tập mỗi file."
                    else "${found.size} tập, khoảng $total. Đủ nhỏ để gộp một file.")
                eachBox.setText("${minOf(best, found.size)}")
            }
        }
    }

    private fun field(value: String) = text(value, 15f).apply {
        background = shape(FIELD, 14)
        setPadding(dp(16), dp(14), dp(16), dp(14))
    }

    private fun input() = EditText(this).apply {
        background = shape(FIELD, 14)
        setTextColor(INK)
        setPadding(dp(16), dp(12), dp(16), dp(12))
        maxLines = 1
    }

    private fun button(value: String, res: Int, onClick: () -> Unit) =
        chip(value, res, SOFT, LINE, true).apply { setOnClickListener { if (!busy) onClick() } }

    private fun option(parent: LinearLayout, label: String, key: String, initial: Boolean = false) {
        val box = check(label, key, initial)
        boxes[key] = box
        parent.put(box, -2, top = 2)
    }

    private fun on(key: String) = boxes.getValue(key).isChecked

    /** Hiện một lần sau mỗi bản cập nhật. */
    private fun showNews() {
        val version = packageManager.getPackageInfo(packageName, 0).versionName ?: return
        if (prefs.getString("seen", "") == version) return
        AlertDialog.Builder(this).setTitle(t("🆕 Có gì mới"))
            .setMessage(NEWS.lines().joinToString("\n") { t(it) })
            .setPositiveButton(t("Đã hiểu"), null)
            .setOnDismissListener { prefs.edit().putString("seen", version).apply() }
            .show()
    }

    /** Hỏi GitHub xem có bản phát hành mới hơn không; lỗi mạng thì bỏ qua. */
    private fun checkUpdate() = thread {
        val release = try {
            val url = URL("https://api.github.com/repos/$REPO/releases?per_page=50")
            val connection = url.openConnection().apply { connectTimeout = 6000; readTimeout = 6000 }
            val all = JSONArray(connection.getInputStream().bufferedReader().use { it.readText() })
            val mine = (0 until all.length()).map { all.getJSONObject(it) }.filter { it.optString("tag_name").startsWith(PREFIX) }
            mine.reduceOrNull { a, b -> if (isNewer(b.optString("tag_name"), a.optString("tag_name"))) b else a }
                ?: return@thread
        } catch (e: Exception) {
            return@thread
        }
        val tag = release.optString("tag_name").removePrefix("comics-")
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
        if (busy) return toast("Đang xử lý, hãy cập nhật sau.")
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

    private fun show(merge: Boolean) {
        if (busy) return
        merging = merge
        makePage.visibility = if (merge) View.GONE else View.VISIBLE
        mergePage.visibility = if (merge) View.VISIBLE else View.GONE
        go.text = t(if (merge) "▶  Ghép truyện" else "▶  Tạo truyện")
        tabs.forEachIndexed { i, tab ->
            val on = (i == 1) == merge
            tab.background = shape(if (on) GREEN else FIELD, 11)
            tab.setTextColor(if (on) Color.WHITE else INK)
        }
    }

    private fun spinner(items: List<String>) = Spinner(this).apply {
        adapter = ArrayAdapter(this@MainActivity, android.R.layout.simple_spinner_dropdown_item, items.map { t(it) })
    }

    private fun showCover() {
        val own = coverMode.selectedItemPosition == 0
        coverBook.visibility = if (own) View.VISIBLE else View.GONE
        coverPick.visibility = if (own) View.GONE else View.VISIBLE
        coverName.visibility = if (own) View.GONE else View.VISIBLE
        coverName.text = joinArt?.label ?: t("Chưa chọn ảnh bìa")
    }

    private fun showPages() {
        list.text = if (pages.isEmpty()) t("Chưa có trang nào")
        else pages.take(6).joinToString("\n") { it.label } + if (pages.size > 6) "\n…" else ""
        count.text = if (pages.isEmpty()) t("Chưa có trang nào")
        else t("${pages.size} trang · ${pages.map { it.volume }.distinct().size} tập")
        if (nameBox.text.toString() == suggested) {
            suggested = pages.firstOrNull()?.volume ?: ""
            nameBox.setText(suggested)
        }
        preview.removeAllViews()
        recount()
    }

    private fun showBooks() {
        queueList.text = if (books.isEmpty()) t("Chưa có tập nào. Thêm theo thứ tự muốn ghép.")
        else books.mapIndexed { i, b -> "${i + 1}. ${b.first}" }.joinToString("\n")
        coverBook.adapter = ArrayAdapter(this, android.R.layout.simple_spinner_dropdown_item,
            (1..maxOf(1, books.size)).map { t("Tập $it") })
        if (joinTitle.text.toString() == joinSuggested) {
            joinSuggested = books.firstOrNull()?.let { "${it.first} (${if (Lang.english) "merged" else "ghép"})" } ?: ""
            joinTitle.setText(joinSuggested)
        }
    }

    private fun openDiscord() = startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(DISCORD)))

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
        val intent = if (code == PICK_FOLDER || code == PICK_OUTPUT) Intent(Intent.ACTION_OPEN_DOCUMENT_TREE)
        else Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
            .setType(if (code == PICK_COVER) "image/*" else "*/*")  // CBZ không có kiểu MIME thống nhất
            .putExtra(Intent.EXTRA_ALLOW_MULTIPLE, code != PICK_COVER)
        startActivityForResult(intent, code)
    }

    private fun name(uri: Uri): String =
        contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use {
            if (it.moveToFirst()) it.getString(0) else null
        } ?: "truyen"

    /** Chép file được chọn vào bộ nhớ tạm của app. */
    private fun copy(uri: Uri): File {
        val file = File(cacheDir, "in").apply { mkdirs() }.resolve("${serial++}")
        contentResolver.openInputStream(uri)!!.use { i -> file.outputStream().use { i.copyTo(it) } }
        return file
    }

    /** Đường dẫn (tương đối) và địa chỉ của mọi file đọc được trong thư mục, kể cả thư mục con. */
    private fun walk(tree: Uri, id: String, path: String, out: MutableList<Pair<String, Uri>>) {
        val children = DocumentsContract.buildChildDocumentsUriUsingTree(tree, id)
        contentResolver.query(children, arrayOf(DocumentsContract.Document.COLUMN_DOCUMENT_ID,
            DocumentsContract.Document.COLUMN_DISPLAY_NAME, DocumentsContract.Document.COLUMN_MIME_TYPE),
            null, null, null)?.use {
            while (it.moveToNext()) {
                val name = it.getString(1)
                if (it.getString(2) == DocumentsContract.Document.MIME_TYPE_DIR) walk(tree, it.getString(0), "$path$name/", out)
                else if (INPUT.matches(name)) out.add("$path$name" to DocumentsContract.buildDocumentUriUsingTree(tree, it.getString(0)))
            }
        }
    }

    /** Chạy việc nặng ngoài luồng giao diện. */
    private fun <T> background(label: String, job: () -> T, done: (T) -> Unit) {
        busy = true
        go.alpha = 0.5f
        status.text = t(label)
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        thread {
            val result = try {
                Result.success(job())
            } catch (e: Throwable) {
                Result.failure(e)
            }
            runOnUiThread {
                busy = false
                go.alpha = 1f
                window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                result.onSuccess { status.text = t("Sẵn sàng"); done(it) }
                    .onFailure { status.text = t("Lỗi: ${it.message}") }
            }
        }
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (resultCode != RESULT_OK || data == null) return
        val clip = data.clipData
        val uris = if (clip != null) (0 until clip.itemCount).map { clip.getItemAt(it).uri }
        else listOfNotNull(data.data)
        if (uris.isEmpty()) return
        when (requestCode) {
            PICK_FILES, PICK_MERGE -> addFiles(uris, requestCode == PICK_MERGE)
            PICK_FOLDER -> addFolder(uris[0])
            PICK_COVER -> background("Đang đọc file...", { Page(name(uris[0]), "", copy(uris[0])) }) {
                if (merging) {
                    joinArt = it
                    showCover()
                } else {
                    art = it
                    artName.text = it.label
                }
            }
            PICK_OUTPUT -> {
                contentResolver.takePersistableUriPermission(uris[0],
                    Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
                prefs.edit().putString("outdir", uris[0].toString()).apply()
                showPlace()
            }
        }
    }

    private fun addFiles(uris: List<Uri>, merge: Boolean) = background("Đang đọc file...", {
        val skipped = mutableListOf<String>()
        val found = uris.map { name(it) to it }.sortedWith(compareBy(natural) { it.first }).mapNotNull { (name, uri) ->
            try {
                val stem = name.substringBeforeLast('.')
                stem to expand(copy(uri), name, null, stem)
            } catch (e: Exception) {
                skipped.add(name)
                null
            }
        }.filter { it.second.isNotEmpty() }
        found to skipped
    }) { (found, skipped) ->
        if (merge) {
            books.addAll(found)
            showBooks()
        } else {
            pages.addAll(found.flatMap { it.second })
            showPages()
        }
        report(skipped, found.isEmpty())
    }

    private fun addFolder(tree: Uri) = background("Đang đọc file...", {
        val id = DocumentsContract.getTreeDocumentId(tree)
        val root = id.substringAfterLast('/').substringAfter(':')
        val files = mutableListOf<Pair<String, Uri>>()
        walk(tree, id, "", files)
        val skipped = mutableListOf<String>()
        val found = files.sortedWith(compareBy(byPath) { it.first }).flatMap { (path, uri) ->
            val folder = if (path.contains('/')) path.substringBefore('/') else null
            try {
                expand(copy(uri), path.substringAfterLast('/'), folder, root)
            } catch (e: Exception) {
                skipped.add(path)
                emptyList()
            }
        }
        found to skipped
    }) { (found, skipped) ->
        pages.addAll(found)
        showPages()
        report(skipped, found.isEmpty())
    }

    private fun report(skipped: List<String>, empty: Boolean) {
        if (skipped.isNotEmpty()) toast("Bỏ qua: ${skipped.joinToString()}")
        else if (empty) toast("Không tìm thấy trang truyện nào.")
    }

    private fun options() = Options(preset.selectedItemPosition == 1, on("gray"), on("crop"), on("split"), on("rtl"),
        on("webtoon"))

    private fun showPreview() {
        if (pages.isEmpty()) return toast("Thêm ảnh trước đã.")
        val o = options()
        val list = pages.toList()
        background("Đang đọc file...", {
            val picks = listOf(0, list.size / 2, list.size - 1).distinct()
            val got = picks.map { it to render(list[it], o) }
            val sample = got.first { it.first == list.size / 2 }.second
            val before = got.sumOf { it.second.size } * list.size / got.size
            val after = got.sumOf { g -> g.second.parts.sumOf { it.data.size.toLong() } } * list.size / got.size
            val shown = BitmapFactory.decodeByteArray(sample.parts[0].data, 0, sample.parts[0].data.size)
            Triple(small(sample.image), small(shown), before to after)
        }) { (first, second, sizes) ->
            preview.removeAllViews()
            for ((label, image) in listOf("Trước" to first, "Sau" to second)) {
                val box = column()
                box.put(ImageView(this).apply { setImageBitmap(image); adjustViewBounds = true })
                box.put(text(label, 13f).apply { gravity = Gravity.CENTER })
                preview.put(box, 0, -2, 1f, left = 6)
            }
            status.text = t("Ảnh gốc ${human(sizes.first)} → sau khi nén khoảng ${human(sizes.second)} (ước tính)")
        }
    }

    private fun small(image: Bitmap): Bitmap {
        val k = minOf(1f, 1200f / maxOf(image.width, image.height))
        return Bitmap.createScaledBitmap(image, maxOf(1, (image.width * k).toInt()), maxOf(1, (image.height * k).toInt()), true)
    }

    private fun start() {
        if (busy) return
        val formats = listOf("cbz", "epub", "pdf").filter { on(it) }
        if (formats.isEmpty()) return toast("Chọn ít nhất một định dạng.")
        val progress = { label: String ->
            { done: Int, total: Int ->
                runOnUiThread {
                    bar.max = total
                    bar.progress = done
                    percent.text = "${done * 100 / total}%"
                    status.text = t("$label ${done + 1}/$total. Giữ app đang mở.")
                }
            }
        }
        val job: () -> Made
        if (merging) {
            if (books.size < 2) return toast("Thêm ít nhất 2 tập để ghép.")
            val cover = coverMode.selectedItemPosition
            if (cover != 0 && joinArt == null) return toast("Chưa chọn ảnh bìa mới.")
            val items = books.toList()
            val name = joinTitle.text.toString().ifBlank { joinSuggested }
            val toc = joinMode.selectedItemPosition == TOC
            val rtl = on("joinrtl")
            val volume = coverBook.selectedItemPosition.coerceAtLeast(0)
            val picture = joinArt.takeIf { cover != 0 }
            prefs.edit().putInt("joinMode", joinMode.selectedItemPosition).apply()
            job = { Engine(cacheDir).merge(items, name, formats, toc, rtl, volume, picture, cover == 2, progress("Đang ghép")) }
        } else {
            if (pages.isEmpty()) return toast("Thêm ảnh trước đã.")
            val list = pages.toList()
            val name = nameBox.text.toString().ifBlank { list[0].volume }
            val o = options()
            val how = mode.selectedItemPosition
            val picture = art
            val each = if (how == SMART) perFile() else 1
            prefs.edit().putInt("mode", how).putInt("preset", preset.selectedItemPosition).apply()
            job = { Engine(cacheDir).convert(list, name, formats, o, how, picture, each, progress("Đang xử lý")) }
        }
        bar.progress = 0
        percent.text = "0%"
        background("Đang đọc file...", {
            val result = job()
            result.files.forEach { save(it) }
            result
        }) { result ->
            bar.progress = bar.max
            percent.text = "100%"
            status.text = if (result.skipped.isEmpty()) t("Xong rồi! Đã lưu ${result.files.size} file.")
            else t("Bỏ qua: ${result.skipped.joinToString()}")
        }
    }

    private fun toast(message: String) {
        status.text = t(message)
    }

    /** Lưu vào thư mục đã chọn, mặc định là Downloads. */
    private fun save(file: File) {
        // CBZ để kiểu chung, nếu không Android tự đổi đuôi file
        val type = when (file.extension) { "epub" -> "application/epub+zip"; "pdf" -> "application/pdf"; else -> "application/octet-stream" }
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

}
