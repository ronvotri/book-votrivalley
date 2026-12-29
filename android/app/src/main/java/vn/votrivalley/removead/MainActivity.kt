package vn.votrivalley.removead

import android.app.AlertDialog
import android.content.Intent
import android.graphics.BitmapFactory
import android.net.Uri
import android.provider.DocumentsContract
import android.provider.DocumentsContract.Document
import android.text.InputType
import android.view.View
import android.view.WindowManager
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import org.json.JSONArray
import org.json.JSONObject
import java.security.MessageDigest
import kotlin.concurrent.thread

private const val PICK_ROOT = 1
private const val BACKUP = "_removed_ads"
private val IMAGE = Regex(".*\\.(jpe?g|png|webp|gif|bmp)$", RegexOption.IGNORE_CASE)

class MainActivity : Shell() {
    override val appName = "VotriValley RemoveAD"
    override val tagPrefix = "removead-v"
    override val apkName = "VotriValley-RemoveAD-Android.apk"
    override fun news() = t("• RemoveAD và DownPic đã có app Android", "• RemoveAD and DownPic now have Android apps")

    private lateinit var chosen: TextView
    private lateinit var status: TextView
    private lateinit var list: LinearLayout
    private lateinit var go: TextView
    private lateinit var cut: TextView
    private lateinit var undo: TextView
    private var groups = listOf<Group>()
    private var minimum = "3"
    private var odd = false

    private fun root(): Uri? = prefs.getString("root", null)?.let(Uri::parse)

    override fun build(card: LinearLayout) {
        card.put(text(t("Thư mục truyện (chứa các thư mục tập)", "Comic folder (with one folder per volume)"), 18f, true), top = 16)
        chosen = text("", 15f).apply {
            background = shape(FIELD, 14)
            setPadding(dp(16), dp(14), dp(16), dp(14))
        }
        card.put(chosen, top = 8)
        card.put(button(t("Chọn thư mục", "Choose folder")) {
            if (!busy) startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), PICK_ROOT)
        }, top = 10)
        card.put(text(t("Ảnh quảng cáo phải giống nhau ở ít nhất mấy tập?", "An ad must repeat in at least how many volumes?"), 14f), top = 12)
        val box = input(minimum).apply { inputType = InputType.TYPE_CLASS_NUMBER }
        card.put(box, top = 6)
        val listOdd = check(t("Liệt kê cả trang khác khổ", "Also list odd-sized pages"), odd)
        card.put(listOdd, -2, top = 6)
        status = text(t("Sẵn sàng", "Ready"), 15f, color = GREEN)
        go = button(t("🔍  Quét ngay", "🔍  Scan"), true) {
            minimum = box.text.toString()
            odd = listOdd.isChecked
            scan()
        }
        card.put(go, top = 12)
        card.put(status, top = 10)
        list = column()
        card.put(list, top = 6)
        cut = button(t("Chuyển ảnh đã tick vào thư mục backup", "Move ticked images to the backup folder"), true) { confirm() }
        cut.visibility = View.GONE
        card.put(cut, top = 10)
        undo = button(t("Hoàn tác lần lọc trước", "Undo the last removal")) { restore() }
        card.put(undo, top = 10)
        card.put(text(t("Ảnh không bị xóa, chỉ chuyển vào thư mục $BACKUP bên trong thư mục truyện.",
            "Nothing is deleted: images move to the $BACKUP folder inside the comic folder."), 13f), top = 10)
        show()
    }

    private fun show() {
        val tree = root()
        chosen.text = tree?.let { DocumentsContract.getTreeDocumentId(it).substringAfter(':') }
            ?: t("Chưa chọn thư mục", "No folder chosen")
        undo.visibility = if (moves().length() > 0) View.VISIBLE else View.GONE
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        val tree = data?.data ?: return
        if (requestCode != PICK_ROOT || resultCode != RESULT_OK) return
        contentResolver.takePersistableUriPermission(tree,
            Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION)
        // lịch sử hoàn tác thuộc về thư mục cũ
        if (tree.toString() != prefs.getString("root", null)) prefs.edit().remove("moves").apply()
        prefs.edit().putString("root", tree.toString()).apply()
        groups = emptyList()
        list.removeAllViews()
        cut.visibility = View.GONE
        status.text = t("Sẵn sàng", "Ready")
        show()
    }

    private fun uri(tree: Uri, id: String) = DocumentsContract.buildDocumentUriUsingTree(tree, id)

    /** (mã, tên, có phải thư mục) của mọi mục trong một thư mục. */
    private fun children(tree: Uri, id: String): List<Triple<String, String, Boolean>> {
        val out = mutableListOf<Triple<String, String, Boolean>>()
        contentResolver.query(DocumentsContract.buildChildDocumentsUriUsingTree(tree, id),
            arrayOf(Document.COLUMN_DOCUMENT_ID, Document.COLUMN_DISPLAY_NAME, Document.COLUMN_MIME_TYPE), null, null, null)
            ?.use {
                while (it.moveToNext()) out.add(Triple(it.getString(0), it.getString(1), it.getString(2) == Document.MIME_TYPE_DIR))
            }
        return out
    }

    private fun walk(tree: Uri, id: String, path: String, out: MutableList<Triple<String, String, String>>) {
        for ((child, name, folder) in children(tree, id)) {
            if (folder) {
                if (!name.startsWith(BACKUP)) walk(tree, child, "$path$name/", out)
            } else if (IMAGE.matches(name)) out.add(Triple(child, id, "$path$name"))
        }
    }

    private fun read(tree: Uri, id: String, parent: String, path: String): Picture {
        val data = contentResolver.openInputStream(uri(tree, id))!!.use { it.readBytes() }
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(data, 0, data.size, bounds)
        val hash = MessageDigest.getInstance("SHA-256").digest(data).joinToString("") { "%02x".format(it) }
        return Picture(id, parent, path.substringBeforeLast('/', ""), path,
            path.substringAfterLast('.').lowercase().replace("jpeg", "jpg"),
            maxOf(0, bounds.outWidth), maxOf(0, bounds.outHeight), hash)
    }

    /** Chạy việc nặng ngoài luồng giao diện. */
    private fun background(job: () -> Unit) {
        busy = true
        go.alpha = 0.5f
        cut.alpha = 0.5f
        window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        thread {
            val error = try {
                job()
                null
            } catch (e: Throwable) {
                e.message ?: e.javaClass.simpleName
            }
            runOnUiThread {
                busy = false
                go.alpha = 1f
                cut.alpha = 1f
                window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
                if (error != null) status.text = t("Lỗi: $error", "Error: $error")
                show()
            }
        }
    }

    private fun say(message: String) = runOnUiThread { status.text = message }

    private fun scan() {
        if (busy) return
        val tree = root() ?: run { status.text = t("Hãy chọn thư mục trước.", "Choose a folder first."); return }
        val need = maxOf(2, minimum.toIntOrNull() ?: 3)
        list.removeAllViews()
        cut.visibility = View.GONE
        background {
            val files = mutableListOf<Triple<String, String, String>>()
            say(t("Đang tìm ảnh...", "Looking for images..."))
            walk(tree, DocumentsContract.getTreeDocumentId(tree), "", files)
            val pages = files.mapIndexed { i, (id, parent, path) ->
                if (i % 10 == 0) say(t("Đang quét ${i + 1}/${files.size}", "Scanning ${i + 1}/${files.size}"))
                read(tree, id, parent, path)
            }
            val found = findAds(pages, need, odd)
            val volumes = pages.map { it.volume }.distinct().size
            val thumbs = found.map { group ->
                val options = BitmapFactory.Options().apply { inSampleSize = maxOf(1, group.items[0].width / 300) }
                contentResolver.openInputStream(uri(tree, group.items[0].id))!!.use { BitmapFactory.decodeStream(it, null, options) }
            }
            runOnUiThread {
                groups = found
                found.forEachIndexed { i, group -> list.addView(card(group, thumbs[i])) }
                cut.visibility = if (found.isEmpty()) View.GONE else View.VISIBLE
                status.text = when {
                    found.isNotEmpty() -> t("${pages.size} ảnh, $volumes tập: ${found.size} nhóm. Xem lại rồi bấm chuyển.",
                        "${pages.size} images, $volumes volumes: ${found.size} groups. Check them, then move.")
                    pages.isEmpty() -> t("Không thấy ảnh nào.", "No images found.")
                    volumes < need -> t("Chỉ có $volumes tập nên chưa nhận ra được quảng cáo.",
                        "Only $volumes volume(s), not enough to recognise ads.")
                    else -> t("${pages.size} ảnh, không thấy quảng cáo lặp lại.", "${pages.size} images, no repeated ads found.")
                }
            }
        }
    }

    private fun card(group: Group, thumb: android.graphics.Bitmap?): View {
        val row = row().apply { setPadding(0, dp(8), 0, dp(8)) }
        row.put(ImageView(this).apply { setImageBitmap(thumb); adjustViewBounds = true }, 96, 128)
        val first = group.items[0]
        val box = check(t("${group.items.size} ảnh ở ${group.volumes} tập\n${first.width}×${first.height}",
            "${group.items.size} images in ${group.volumes} volumes\n${first.width}×${first.height}"), group.picked)
        box.setOnCheckedChangeListener { _, on -> group.picked = on }
        row.put(box, 0, -2, 1f, left = 10)
        return row
    }

    private fun confirm() {
        if (busy) return
        val picked = groups.filter { it.picked }.flatMap { it.items }
        if (picked.isEmpty()) {
            status.text = t("Chưa tick ảnh nào.", "Nothing is ticked.")
            return
        }
        AlertDialog.Builder(this)
            .setMessage(t("Chuyển ${picked.size} ảnh vào thư mục $BACKUP?", "Move ${picked.size} images to $BACKUP?"))
            .setPositiveButton(t("Chuyển", "Move")) { _, _ -> move(picked) }
            .setNegativeButton(t("Hủy", "Cancel"), null).show()
    }

    private fun moves() = JSONArray(prefs.getString("moves", "[]"))

    /** Thư mục con theo tên, chưa có thì tạo. */
    private fun folder(tree: Uri, parent: String, name: String): String =
        children(tree, parent).firstOrNull { it.third && it.second == name }?.first
            ?: DocumentsContract.getDocumentId(
                DocumentsContract.createDocument(contentResolver, uri(tree, parent), Document.MIME_TYPE_DIR, name)
                    ?: error(t("Không tạo được thư mục $name", "Could not create folder $name")))

    private fun shift(tree: Uri, id: String, from: String, to: String): String {
        val moved = DocumentsContract.moveDocument(contentResolver, uri(tree, id), uri(tree, from), uri(tree, to))
            ?: error(t("Máy không cho chuyển file trong thư mục này.", "This folder does not allow moving files."))
        return DocumentsContract.getDocumentId(moved)
    }

    private fun move(picked: List<Picture>) = background {
        val tree = root()!!
        val backup = folder(tree, DocumentsContract.getTreeDocumentId(tree), BACKUP)
        val made = mutableMapOf<String, String>()
        val log = JSONArray()
        try {
            picked.forEachIndexed { i, page ->
                if (i % 5 == 0) say(t("Đang chuyển ${i + 1}/${picked.size}", "Moving ${i + 1}/${picked.size}"))
                val target = made.getOrPut(page.volume) {
                    page.volume.split('/').filter { it.isNotEmpty() }.fold(backup) { at, name -> folder(tree, at, name) }
                }
                val id = shift(tree, page.id, page.parent, target)
                log.put(JSONObject().put("id", id).put("from", target).put("to", page.parent))
            }
        } finally {
            // lỡ dừng giữa chừng vẫn hoàn tác được phần đã chuyển
            prefs.edit().putString("moves", log.toString()).commit()
        }
        runOnUiThread {
            groups = emptyList()
            list.removeAllViews()
            cut.visibility = View.GONE
            status.text = t("Đã chuyển ${log.length()} ảnh vào $BACKUP.", "Moved ${log.length()} images to $BACKUP.")
        }
    }

    private fun restore() {
        if (busy) return
        val tree = root() ?: return
        background {
            val log = moves()
            val left = JSONArray()
            var back = 0
            for (i in 0 until log.length()) {
                val item = log.getJSONObject(i)
                try {
                    shift(tree, item.getString("id"), item.getString("from"), item.getString("to"))
                    back++
                } catch (e: Exception) {
                    left.put(item)
                }
            }
            prefs.edit().putString("moves", left.toString()).commit()
            say(t("Đã trả lại $back ảnh. Còn ${left.length()} ảnh trong $BACKUP.",
                "Restored $back images. ${left.length()} still in $BACKUP."))
        }
    }
}
