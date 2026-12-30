package vn.votrivalley.reader

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ServiceInfo
import android.graphics.drawable.Icon
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioTrack
import android.media.session.MediaSession
import android.media.session.PlaybackState
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager

private const val CHANNEL = "listen"
const val PLAYER_NOTE = 7
private val COMMANDS = listOf("play", "pause", "next", "prev", "stop")

/** Giữ app sống khi khóa màn hình và đưa nút phát lên thông báo, tai nghe. Việc đọc vẫn do trang Reader làm. */
class PlayerService : Service() {
    companion object {
        var control: ((String) -> Unit)? = null
    }

    private lateinit var session: MediaSession
    private lateinit var lock: PowerManager.WakeLock
    private lateinit var focus: AudioFocusRequest
    private var title = "VotriValley Reader"
    private val speech = AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_MEDIA)
        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build()

    // rút tai nghe thì tạm dừng
    private val unplugged = object : BroadcastReceiver() {
        override fun onReceive(context: Context, intent: Intent) {
            control?.invoke("pause")
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        getSystemService(NotificationManager::class.java).createNotificationChannel(
            NotificationChannel(CHANNEL, "Nghe sách / Read aloud", NotificationManager.IMPORTANCE_LOW))
        session = MediaSession(this, "reader")
        session.setCallback(object : MediaSession.Callback() {
            override fun onPlay() { control?.invoke("play") }
            override fun onPause() { control?.invoke("pause") }
            override fun onSkipToNext() { control?.invoke("next") }
            override fun onSkipToPrevious() { control?.invoke("prev") }
            override fun onStop() { control?.invoke("stop") }
        })
        session.isActive = true
        lock = getSystemService(PowerManager::class.java).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "reader:listen")
        val audio = getSystemService(AudioManager::class.java)
        focus = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN).setAudioAttributes(speech)
            .setOnAudioFocusChangeListener { change ->
                // app nhạc chiếm loa hoặc có cuộc gọi thì tạm dừng
                if (change == AudioManager.AUDIOFOCUS_LOSS ||
                    (change == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT && audio.mode != AudioManager.MODE_NORMAL)
                ) control?.invoke("pause")
            }.build()
        audio.requestAudioFocus(focus)
        registerReceiver(unplugged, IntentFilter(AudioManager.ACTION_AUDIO_BECOMING_NOISY))
        claimButtons()
        show(true)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val action = intent?.action
        if (action != null && action in COMMANDS) {
            control?.invoke(action) ?: stopSelf()
        } else {
            title = intent?.getStringExtra("title") ?: title
            show(intent?.getBooleanExtra("playing", true) ?: true)
        }
        return START_NOT_STICKY
    }

    /** Tiếng đọc phát từ app giọng nói, nên phát một đoạn lặng ngắn để nút tai nghe tìm đến app này. */
    private fun claimButtons() {
        try {
            val silence = ByteArray(3200)
            val track = AudioTrack.Builder().setAudioAttributes(speech)
                .setAudioFormat(AudioFormat.Builder().setSampleRate(8000).setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                    .setChannelMask(AudioFormat.CHANNEL_OUT_MONO).build())
                .setTransferMode(AudioTrack.MODE_STATIC).setBufferSizeInBytes(silence.size).build()
            track.write(silence, 0, silence.size)
            track.play()
            Handler(Looper.getMainLooper()).postDelayed({ track.release() }, 600)
        } catch (e: Exception) {
            // máy không cho tạo thì chỉ mất nút tai nghe
        }
    }

    private fun button(icon: Int, name: String, command: String) = Notification.Action.Builder(
        Icon.createWithResource(this, icon), name,
        PendingIntent.getService(this, COMMANDS.indexOf(command), Intent(this, PlayerService::class.java).setAction(command),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)).build()

    private fun show(playing: Boolean) {
        val actions = PlaybackState.ACTION_PLAY or PlaybackState.ACTION_PAUSE or PlaybackState.ACTION_PLAY_PAUSE or
            PlaybackState.ACTION_SKIP_TO_NEXT or PlaybackState.ACTION_SKIP_TO_PREVIOUS or PlaybackState.ACTION_STOP
        session.setPlaybackState(PlaybackState.Builder().setActions(actions).setState(
            if (playing) PlaybackState.STATE_PLAYING else PlaybackState.STATE_PAUSED,
            PlaybackState.PLAYBACK_POSITION_UNKNOWN, 1f).build())
        // chỉ giữ máy thức khi đang đọc
        if (playing) lock.acquire(3 * 60 * 60 * 1000L) else if (lock.isHeld) lock.release()
        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val note = Notification.Builder(this, CHANNEL)
            .setSmallIcon(android.R.drawable.ic_media_play)
            .setContentTitle(title)
            .setContentText(if (playing) "Đang đọc / Reading aloud" else "Tạm dừng / Paused")
            .setContentIntent(open)
            .setOnlyAlertOnce(true)
            .setVisibility(Notification.VISIBILITY_PUBLIC)
            .addAction(button(android.R.drawable.ic_media_previous, "Lùi", "prev"))
            .addAction(if (playing) button(android.R.drawable.ic_media_pause, "Tạm dừng", "pause")
                       else button(android.R.drawable.ic_media_play, "Phát", "play"))
            .addAction(button(android.R.drawable.ic_media_next, "Tới", "next"))
            .addAction(button(android.R.drawable.ic_menu_close_clear_cancel, "Dừng", "stop"))
            .setStyle(Notification.MediaStyle().setMediaSession(session.sessionToken).setShowActionsInCompactView(0, 1, 2))
            .build()
        startForeground(PLAYER_NOTE, note, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK)
    }

    override fun onTaskRemoved(rootIntent: Intent?) = stopSelf()

    override fun onDestroy() {
        unregisterReceiver(unplugged)
        getSystemService(AudioManager::class.java).abandonAudioFocusRequest(focus)
        if (lock.isHeld) lock.release()
        session.release()
        super.onDestroy()
    }
}
