package vn.votrivalley.reader

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFormat
import android.media.AudioTrack
import com.k2fsa.sherpa.onnx.OfflineTts
import com.k2fsa.sherpa.onnx.OfflineTtsConfig
import com.k2fsa.sherpa.onnx.OfflineTtsModelConfig
import com.k2fsa.sherpa.onnx.OfflineTtsVitsModelConfig
import java.io.File
import java.util.concurrent.Callable
import java.util.concurrent.Executors
import java.util.concurrent.Future
import java.util.concurrent.atomic.AtomicInteger

const val NEURAL = "Ngọc Huyền · thử nghiệm"
private const val RATE = 22050

/** Giọng Ngọc Huyền chạy ngay trên máy, không cần mạng. Tạo tiếng của câu kế trong lúc đang đọc câu này. */
class NeuralVoice(private val context: Context, private val done: (Int) -> Unit, private val failed: (String) -> Unit) {
    private val maker = Executors.newSingleThreadExecutor()
    private val player = Executors.newSingleThreadExecutor()
    private val turn = AtomicInteger()
    private var engine: OfflineTts? = null  // chỉ luồng maker dùng
    private var last: Pair<String, Future<FloatArray>>? = null
    @Volatile private var track: AudioTrack? = null
    @Volatile var info = ""  // kết quả câu vừa đọc, để bài thử kiểm tra

    fun available() = try { context.assets.open("giong/tokens.txt").close(); true } catch (e: Exception) { false }

    private fun load(): OfflineTts {
        engine?.let { return it }
        val data = File(context.filesDir, "espeak-ng-data")
        val ready = File(context.filesDir, "espeak-ready")
        if (!ready.exists()) {
            copy("giong/espeak-ng-data", data)
            ready.createNewFile()
        }
        val vits = OfflineTtsVitsModelConfig(model = "giong/model.onnx", tokens = "giong/tokens.txt", dataDir = data.absolutePath)
        return OfflineTts(context.assets, OfflineTtsConfig(model = OfflineTtsModelConfig(vits = vits, numThreads = 2)))
            .also { engine = it }
    }

    private fun copy(from: String, to: File) {
        val inside = context.assets.list(from).orEmpty()
        if (inside.isEmpty()) {
            context.assets.open(from).use { input -> to.outputStream().use { input.copyTo(it) } }
        } else {
            to.mkdirs()
            for (name in inside) copy("$from/$name", File(to, name))
        }
    }

    @Synchronized private fun audio(text: String, speed: Float): Future<FloatArray> {
        val key = "$speed|$text"
        last?.let { if (it.first == key) return it.second }
        val made = maker.submit(Callable { load().generate(text = text, sid = 0, speed = speed).samples })
        last = key to made
        return made
    }

    fun prepare(text: String, speed: Float) {
        if (text.isNotBlank()) audio(text, speed)
    }

    fun speak(text: String, speed: Float, id: Int) {
        stop()
        val mine = turn.get()
        val coming = audio(text, speed)
        player.execute {
            try {
                val samples = coming.get()
                if (mine != turn.get()) return@execute
                play(samples, mine)
                info = "ok ${samples.size}"
                if (mine == turn.get()) done(id)
            } catch (e: Throwable) {
                info = "error $e"
                failed("$e")
            }
        }
    }

    private fun play(samples: FloatArray, mine: Int) {
        val format = AudioFormat.Builder().setSampleRate(RATE).setEncoding(AudioFormat.ENCODING_PCM_FLOAT)
            .setChannelMask(AudioFormat.CHANNEL_OUT_MONO).build()
        val size = maxOf(AudioTrack.getMinBufferSize(RATE, AudioFormat.CHANNEL_OUT_MONO, AudioFormat.ENCODING_PCM_FLOAT), 32768)
        val output = AudioTrack.Builder()
            .setAudioAttributes(AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA)
                .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build())
            .setAudioFormat(format).setBufferSizeInBytes(size).build()
        track = output
        try {
            output.play()
            var at = 0
            while (at < samples.size && mine == turn.get()) {
                val sent = output.write(samples, at, minOf(2048, samples.size - at), AudioTrack.WRITE_BLOCKING)
                if (sent <= 0) break
                at += sent
            }
            output.stop()  // phát nốt phần còn trong bộ đệm
            val until = System.currentTimeMillis() + samples.size * 1000L / RATE + 500
            while (mine == turn.get() && output.playbackHeadPosition < at && System.currentTimeMillis() < until) Thread.sleep(20)
        } finally {
            track = null
            output.release()
        }
    }

    fun stop() {
        turn.incrementAndGet()
        try {
            track?.pause()
            track?.flush()
        } catch (e: IllegalStateException) {
            // vừa đóng xong
        }
    }
}
