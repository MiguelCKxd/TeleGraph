package org.tgas.nativeui

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import java.lang.ref.WeakReference

/** 5.1: what the notification's buttons control: the chat's voice message or song. */
internal interface TGAudioControls {
    fun play()
    fun pause()
    fun stop()
}

/** 5.1: a voice message or a song goes on after leaving the app, as Telegram. This foreground service of the
 *  `mediaPlayback` type keeps the process alive only while one plays, and a minute after it is paused (so it can
 *  be resumed from the notification or the headphones); it ends with it. Its notification is the media
 *  notification bound to the player's session, with its play/pause button on every Android version.
 *  Declared by tools/android/audio_service.py; if it is not (the watch, the preview), playback just stops on leaving. */
class TGAudioService : Service() {
    companion object {
        internal const val NOTICE = 0x7E1A
        internal const val CHANNEL = "tg_audio_playback"
        private const val PLAY = "org.tgas.audio.PLAY"
        private const val PAUSE = "org.tgas.audio.PAUSE"
        private const val STOP = "org.tgas.audio.STOP"
        /** Paused this long, it stops being a foreground service; the notification stays to resume. */
        private const val IDLE_MS = 60_000L

        private val main = Handler(Looper.getMainLooper())
        private var notice: Notification? = null
        private var controls: WeakReference<TGAudioControls>? = null
        private var running: TGAudioService? = null
        private var app: Context? = null
        private val idle = Runnable { running?.leave(remove = false) }

        /** A pending intent for one of the notification's buttons. */
        internal fun action(context: Context, play: Boolean): PendingIntent = intent(context, if (play) PLAY else PAUSE)

        internal fun dismissed(context: Context): PendingIntent = intent(context, STOP)

        private fun intent(context: Context, action: String): PendingIntent {
            val target = Intent(context, TGAudioService::class.java).setAction(action)
            val flags = PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
            return if (Build.VERSION.SDK_INT >= 26 && action != STOP)
                PendingIntent.getForegroundService(context, action.hashCode(), target, flags)
            else PendingIntent.getService(context, action.hashCode(), target, flags)
        }

        /** Playing: the service runs in the foreground with [notification]. Main thread. */
        internal fun playing(context: Context, notification: Notification, player: TGAudioControls) {
            main.removeCallbacks(idle)
            remember(context, notification, player)
            val service = running
            if (service != null) service.promote()
            else runCatching {
                // Android 12+ refuses it from the background (a headset button long after leaving): it then plays
                // without the service, as before 5.1.
                val start = Intent(context.applicationContext, TGAudioService::class.java)
                if (Build.VERSION.SDK_INT >= 26) context.applicationContext.startForegroundService(start)
                else context.applicationContext.startService(start)
            }
        }

        /** Paused: the notification shows ▶ and the service lets go a minute later, or at once when it [over]
         *  (the notification stays to play it again). Main thread. */
        internal fun paused(context: Context, notification: Notification, player: TGAudioControls, over: Boolean) {
            remember(context, notification, player)
            running?.promote()
            main.removeCallbacks(idle)
            if (over) idle.run() else main.postDelayed(idle, IDLE_MS)
        }

        /** Ended or closed: no service, no notification. Main thread. */
        internal fun ended(context: Context, player: TGAudioControls) {
            if (controls?.get() !== player) return
            main.removeCallbacks(idle)
            controls = null
            notice = null
            running?.leave(remove = true)
            (context.getSystemService(Context.NOTIFICATION_SERVICE) as? NotificationManager)?.cancel(NOTICE)
        }

        private fun remember(context: Context, notification: Notification, player: TGAudioControls) {
            app = context.applicationContext
            notice = notification
            controls = WeakReference(player)
        }

        internal fun channel(context: Context, name: String) {
            if (Build.VERSION.SDK_INT < 26) return
            val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as? NotificationManager ?: return
            if (manager.getNotificationChannel(CHANNEL) == null) {
                manager.createNotificationChannel(NotificationChannel(CHANNEL, name, NotificationManager.IMPORTANCE_LOW)
                    .apply { setShowBadge(false) })
            }
        }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        if (intent?.action == STOP) {
            // The notification swiped away (only possible while paused): the player closes and nothing stays.
            controls?.get()?.stop()
            // 5.1: with its player already gone, nothing ended the service, which stayed with its notification.
            if (running === this) leave(remove = true) else if (running == null) stopSelf(startId)
            return START_NOT_STICKY
        }
        running = this
        // A start for the foreground must show a notification within seconds, even one that is about to go.
        if (!promote()) {
            val context = app ?: applicationContext
            channel(context, "TeleGraph")
            val placeholder = (if (Build.VERSION.SDK_INT >= 26) Notification.Builder(this, CHANNEL) else
                @Suppress("DEPRECATION") Notification.Builder(this))
                .setSmallIcon(android.R.drawable.ic_media_play).build()
            runCatching { foreground(placeholder) }
            leave(remove = true)
            return START_NOT_STICKY
        }
        val player = controls?.get()
        when (intent?.action) {
            PLAY -> player?.play()
            PAUSE -> player?.pause()
        }
        // A button for a player that is gone (the app was closed): nothing to keep alive.
        if (intent?.action != null && player == null) leave(remove = true)
        return START_NOT_STICKY
    }

    /** In the foreground with the current notification; false when there is none. */
    private fun promote(): Boolean {
        val current = notice ?: return false
        return runCatching { foreground(current) }.isSuccess
    }

    private fun foreground(notification: Notification) {
        if (Build.VERSION.SDK_INT >= 29) startForeground(NOTICE, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK)
        else startForeground(NOTICE, notification)
    }

    /** Out of the foreground and stopped; the notification goes too, or stays to resume from it. */
    private fun leave(remove: Boolean) {
        if (Build.VERSION.SDK_INT >= 24) stopForeground(if (remove) STOP_FOREGROUND_REMOVE else STOP_FOREGROUND_DETACH)
        else @Suppress("DEPRECATION") stopForeground(remove)
        if (running === this) running = null
        stopSelf()
    }

    override fun onDestroy() {
        if (running === this) running = null
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
