package vn.votrivalley.downpic

import android.graphics.Bitmap
import android.provider.MediaStore
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import java.io.ByteArrayOutputStream
import java.net.ServerSocket
import kotlin.concurrent.thread

@RunWith(AndroidJUnit4::class)
class DeviceTest {
    private val context = InstrumentationRegistry.getInstrumentation().targetContext

    private fun png(size: Int) = ByteArrayOutputStream().also {
        Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888).compress(Bitmap.CompressFormat.PNG, 100, it)
    }.toByteArray()

    /** Trang thử nạp ảnh bằng JavaScript: 2 ảnh lớn, 1 biểu tượng nhỏ, 1 ảnh hỏng. */
    private fun serve(server: ServerSocket) = thread {
        val html = "<html><body><div id=x></div><script>['a.png','icon.png','gone.png','b.png'].forEach(function(n){" +
            "var i=document.createElement('img');i.setAttribute('data-src',n);document.getElementById('x').appendChild(i)})" +
            "</script></body></html>"
        while (!server.isClosed) {
            val socket = try { server.accept() } catch (e: Exception) { break }
            thread {
                socket.use {
                    val path = it.getInputStream().bufferedReader().readLine()?.split(" ")?.getOrNull(1) ?: return@use
                    val (status, type, body) = when {
                        path.startsWith("/truyen/tap-1") -> Triple("200 OK", "text/html", html.toByteArray())
                        path.endsWith("/a.png") || path.endsWith("/b.png") -> Triple("200 OK", "image/png", png(400))
                        path.endsWith("/icon.png") -> Triple("200 OK", "image/png", png(32))
                        else -> Triple("404 Not Found", "text/plain", ByteArray(0))
                    }
                    it.getOutputStream().apply {
                        write("HTTP/1.1 $status\r\nContent-Type: $type\r\nContent-Length: ${body.size}\r\nConnection: close\r\n\r\n".toByteArray())
                        write(body)
                        flush()
                    }
                }
            }
        }
    }

    @Test fun downloadsImagesAddedByScript() {
        val server = ServerSocket(0)
        serve(server)
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity {
                it.urls.setText("http://127.0.0.1:${server.localPort}/truyen/tap-1/")
                // bấm nút tải
                fun find(view: android.view.View): android.widget.TextView? =
                    if (view is android.widget.TextView && view.text.startsWith("⬇")) view
                    else (view as? android.view.ViewGroup)?.let { g -> (0 until g.childCount).firstNotNullOfOrNull { i -> find(g.getChildAt(i)) } }
                find(it.window.decorView)!!.performClick()
            }
            var status = ""
            for (i in 1..120) {
                Thread.sleep(1000)
                scenario.onActivity { status = it.status.text.toString() }
                if (status.startsWith("Xong")) break
            }
            assertEquals("Xong: 2 file, thiếu 1.", status)
        }
        server.close()
        val names = mutableListOf<String>()
        context.contentResolver.query(MediaStore.Downloads.EXTERNAL_CONTENT_URI, arrayOf(MediaStore.MediaColumns.DISPLAY_NAME),
            "${MediaStore.MediaColumns.RELATIVE_PATH}=?", arrayOf("Download/VotriValley DownPic/truyen/tap-1/"), null)?.use {
            while (it.moveToNext()) names.add(it.getString(0))
        }
        assertEquals(listOf("001.png", "003.png"), names.sorted())
    }
}
