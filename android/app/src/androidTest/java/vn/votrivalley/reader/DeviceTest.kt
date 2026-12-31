package vn.votrivalley.reader

import android.app.NotificationManager
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit

/** Thêm một file TXT, một PDF, một CBZ vào tủ rồi mở từng cuốn, ngay trong WebView của app. */
private const val SCRIPT = """(function () {
  window.__result = '';
  var wait = function (ms) { return new Promise(function (r) { setTimeout(r, ms); }); };
  (async function () {
    var zip = new JSZip();
    var canvas = document.createElement('canvas'); canvas.width = 300; canvas.height = 450;
    var png = await new Promise(function (r) { canvas.toBlob(r, 'image/png'); });
    zip.file('1.png', png); zip.file('2.png', png);
    var cbz = await zip.generateAsync({ type: 'blob', compression: 'DEFLATE' });
    var pdf = '%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n' +
      '3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 300]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF';
    var data = new DataTransfer();
    data.items.add(new File(['Chương 1\nĐường về quê hương.'], 'chu.txt'));
    data.items.add(new File([pdf], 'trang.pdf'));
    data.items.add(new File([cbz], 'truyen.cbz'));
    var input = document.getElementById('files');
    input.files = data.files;
    input.dispatchEvent(new Event('change'));
    var cards = [];
    for (var i = 0; i < 60 && cards.length < 3; i++) { await wait(500); cards = document.querySelectorAll('.book'); }
    var out = [];
    for (var name of ['chu', 'trang', 'truyen']) {
      var card = Array.from(document.querySelectorAll('.book')).find(function (b) { return b.querySelector('b').textContent === name; });
      if (!card) { out.push(name + ':missing ' + document.getElementById('message').textContent); continue; }
      card.click();
      await wait(3000);
      var content = document.getElementById('content');
      var picture = content.querySelector('canvas, img');
      out.push(name + ':' + (picture ? (picture.width || picture.naturalWidth) > 0 : content.textContent.indexOf('quê hương') >= 0));
      document.getElementById('back').click();
      await wait(1000);
    }
    window.__result = out.join(',');
  })().catch(function (e) { window.__result = 'error ' + e.message; });
})()"""

@RunWith(AndroidJUnit4::class)
class DeviceTest {
    private fun eval(scenario: ActivityScenario<MainActivity>, script: String): String {
        val done = CountDownLatch(1)
        var answer = ""
        scenario.onActivity { it.web.evaluateJavascript(script) { value -> answer = value ?: ""; done.countDown() } }
        done.await(10, TimeUnit.SECONDS)
        return answer.trim('"')
    }

    @Test fun showsPlayerNotification() {
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            var ready = ""
            for (i in 1..60) {
                Thread.sleep(500)
                ready = eval(scenario, "typeof speech + '-' + document.readyState")
                if (ready == "object-complete") break
            }
            assertEquals("object-complete", ready)
            var shown = false
            val look = {
                scenario.onActivity { activity ->
                    shown = activity.getSystemService(NotificationManager::class.java)
                        .activeNotifications.any { it.id == PLAYER_NOTE }
                }
            }
            eval(scenario, "window.Android.player('Thử', true)")
            Thread.sleep(3000)
            look()
            assertEquals(true, shown)
            eval(scenario, "window.Android.player('Thử', false)")
            Thread.sleep(1000)
            eval(scenario, "window.Android.playerStop()")
            Thread.sleep(2000)
            look()
            assertEquals(false, shown)
        }
    }

    @Test fun readsWithNeuralVoice() {
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            var ready = ""
            for (i in 1..60) {
                Thread.sleep(500)
                ready = eval(scenario, "typeof speech + '-' + document.readyState")
                if (ready == "object-complete") break
            }
            assertEquals("object-complete", ready)
            eval(scenario, "window.__said = 0; window.ttsDone = function (id) { window.__said = id; }; " +
                "Android.speak('Chiều xuống chậm trên con đường làng.', '" + NEURAL + "', 1, 7)")
            var result = ""
            for (i in 1..180) {
                Thread.sleep(1000)
                result = eval(scenario, "Android.neuralInfo() + ' | ' + window.__said")
                if (result.startsWith("error") || result.endsWith("| 7")) break
            }
            assertEquals(result, true, result.startsWith("ok ") && result.endsWith("| 7"))
        }
    }

    @Test fun addsAndOpensBooks() {
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            var ready = ""
            for (i in 1..60) {
                Thread.sleep(500)
                ready = eval(scenario, "typeof OPENERS + '-' + typeof JSZip + '-' + typeof pdfjsLib + '-' + document.readyState")
                if (ready == "object-function-object-complete") break
            }
            var errors = ""
            scenario.onActivity { errors = it.errors.toString() + " UA " + it.web.settings.userAgentString }
            assertEquals(errors, "object-function-object-complete", ready)
            eval(scenario, SCRIPT)
            var result = ""
            for (i in 1..90) {
                Thread.sleep(1000)
                result = eval(scenario, "window.__result")
                if (result.isNotEmpty()) break
            }
            assertEquals("chu:true,trang:true,truyen:true", result)
        }
    }
}
