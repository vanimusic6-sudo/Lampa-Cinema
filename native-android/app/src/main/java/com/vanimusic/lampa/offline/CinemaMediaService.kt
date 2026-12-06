package com.vanimusic.lampa.offline

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.media.MediaMetadata
import android.media.session.MediaSession
import android.media.session.PlaybackState
import android.os.Build
import android.os.IBinder
import android.os.SystemClock
import java.lang.ref.WeakReference

/** Publishes the real WebView playback state. No second player, stream URL or credentials in IPC. */
class CinemaMediaService : Service() {
    private lateinit var session:MediaSession
    private var last:Screen?=null
    private var lastUpdate=0L
    companion object {
        private const val CHANNEL="cinema_playback"
        private const val ID=3021
        private var owner=WeakReference<CinemaActivity>(null)
        private var snapshot:Screen?=null
        private var running:CinemaMediaService?=null

        internal fun begin(activity:CinemaActivity,s:Screen):Boolean {
            owner=WeakReference(activity);snapshot=s
            return try {
                val intent=Intent(activity,CinemaMediaService::class.java)
                if(Build.VERSION.SDK_INT>=26)activity.startForegroundService(intent) else activity.startService(intent)
                true
            } catch(e:RuntimeException){owner.clear();snapshot=null;false}
        }
        internal fun update(activity:CinemaActivity,s:Screen){
            if(owner.get()!==activity)return
            snapshot=s;running?.publish(s)
        }
        internal fun end(activity:CinemaActivity){
            if(owner.get()!==activity)return
            owner.clear();snapshot=null
            activity.stopService(Intent(activity,CinemaMediaService::class.java))
        }
    }
    override fun onBind(intent:Intent?):IBinder?=null
    override fun onCreate(){
        super.onCreate()
        running=this
        if(Build.VERSION.SDK_INT>=26)getSystemService(NotificationManager::class.java)?.createNotificationChannel(NotificationChannel(CHANNEL,"Воспроизведение",NotificationManager.IMPORTANCE_LOW))
        session=MediaSession(this,"Lampa Cinema")
        session.setCallback(object:MediaSession.Callback(){
            override fun onPlay(){dispatch("media_play")}
            override fun onPause(){dispatch("media_pause")}
            override fun onStop(){dispatch("close_player");stopSelf()}
            override fun onSkipToNext(){if(snapshot?.offlineNext==true)dispatch("player_next")}
            override fun onSkipToPrevious(){if(snapshot?.offlinePrevious==true)dispatch("player_previous")}
            override fun onSeekTo(pos:Long){val d=snapshot?.duration?:0.0;if(pos>=0&&pos/1000.0<=d)dispatch("seek",(pos/1000.0).toString())}
            override fun onFastForward(){dispatch("skipforward")}
            override fun onRewind(){dispatch("skipback")}
        })
        session.isActive=true
    }
    private fun dispatch(name:String,value:String=""){owner.get()?.mediaCommand(name,value)}
    private fun action(name:String,code:Int):PendingIntent=PendingIntent.getService(this,code,Intent(this,CinemaMediaService::class.java).setAction(name),PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
    private fun openApp():PendingIntent=PendingIntent.getActivity(this,1,Intent(this,CinemaActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP or Intent.FLAG_ACTIVITY_SINGLE_TOP),PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
    private fun notification(s:Screen):Notification {
        val builder=if(Build.VERSION.SDK_INT>=26)Notification.Builder(this,CHANNEL) else Notification.Builder(this)
        val toggle=if(s.paused)"media_play" else "media_pause"
        return builder.setSmallIcon(android.R.drawable.ic_media_play)
            .setContentTitle(s.title.ifBlank{"Lampa Cinema"}.take(300)).setContentText("Capsule Online")
            .setContentIntent(openApp()).setVisibility(Notification.VISIBILITY_PUBLIC)
            .setOnlyAlertOnce(true).setOngoing(!s.paused)
            .addAction(Notification.Action.Builder(android.R.drawable.ic_media_rew,"Назад 10 секунд",action("skipback",2)).build())
            .addAction(Notification.Action.Builder(if(s.paused)android.R.drawable.ic_media_play else android.R.drawable.ic_media_pause,if(s.paused)"Продолжить" else "Пауза",action(toggle,3)).build())
            .addAction(Notification.Action.Builder(android.R.drawable.ic_media_ff,"Вперёд 10 секунд",action("skipforward",4)).build())
            .addAction(Notification.Action.Builder(android.R.drawable.ic_menu_close_clear_cancel,"Закрыть",action("close_player",5)).build())
            .setStyle(Notification.MediaStyle().setMediaSession(session.sessionToken).setShowActionsInCompactView(0,1,2)).build()
    }
    override fun onStartCommand(intent:Intent?,flags:Int,startId:Int):Int {
        val s=snapshot
        if(s==null||owner.get()==null){
            // A foreground start can race with closing the film. Satisfy the start deadline, then remove it.
            if(intent?.action==null){
                val builder=if(Build.VERSION.SDK_INT>=26)Notification.Builder(this,CHANNEL) else Notification.Builder(this)
                startForeground(ID,builder.setSmallIcon(android.R.drawable.ic_media_play).setContentTitle("Lampa Cinema").build())
            }
            stopSelf();return START_NOT_STICKY
        }
        session.setSessionActivity(openApp())
        try{startForeground(ID,notification(s))}catch(e:RuntimeException){owner.get()?.mediaServiceFailed();stopSelf();return START_NOT_STICKY}
        publish(s,true)
        when(intent?.action){
            "media_play"->dispatch("media_play")
            "media_pause"->dispatch("media_pause")
            "skipback"->dispatch("skipback")
            "skipforward"->dispatch("skipforward")
            "close_player"->{dispatch("close_player");stopSelf()}
        }
        return START_NOT_STICKY
    }
    private fun publish(s:Screen,force:Boolean=false){
        if(!::session.isInitialized)return
        val old=last
        val changed=old==null||old.title!=s.title||old.paused!=s.paused||old.loading!=s.loading||old.offlineNext!=s.offlineNext||old.offlinePrevious!=s.offlinePrevious
        val now=SystemClock.elapsedRealtime()
        if(!force&&!changed&&now-lastUpdate<1000)return
        last=s;lastUpdate=now
        if(force||old?.title!=s.title||old?.duration!=s.duration)session.setMetadata(MediaMetadata.Builder().putString(MediaMetadata.METADATA_KEY_TITLE,s.title.ifBlank{"Lampa Cinema"}.take(300)).putLong(MediaMetadata.METADATA_KEY_DURATION,(s.duration.coerceAtLeast(0.0)*1000).toLong()).build())
        var actions=PlaybackState.ACTION_PLAY or PlaybackState.ACTION_PAUSE or PlaybackState.ACTION_PLAY_PAUSE or PlaybackState.ACTION_STOP or PlaybackState.ACTION_SEEK_TO or PlaybackState.ACTION_REWIND or PlaybackState.ACTION_FAST_FORWARD
        if(s.offlineNext)actions=actions or PlaybackState.ACTION_SKIP_TO_NEXT
        if(s.offlinePrevious)actions=actions or PlaybackState.ACTION_SKIP_TO_PREVIOUS
        val state=if(s.paused)PlaybackState.STATE_PAUSED else if(s.loading)PlaybackState.STATE_BUFFERING else PlaybackState.STATE_PLAYING
        session.setPlaybackState(PlaybackState.Builder().setActions(actions).setState(state,(s.position.coerceAtLeast(0.0)*1000).toLong(),if(state==PlaybackState.STATE_PLAYING)s.playbackSpeed.toFloat() else 0f,now).build())
        if(force||changed)getSystemService(NotificationManager::class.java)?.notify(ID,notification(s))
    }
    override fun onTaskRemoved(rootIntent:Intent?){dispatch("close_player");stopSelf();super.onTaskRemoved(rootIntent)}
    override fun onDestroy(){
        if(running===this)running=null
        if(::session.isInitialized){session.isActive=false;session.release()}
        stopForeground(STOP_FOREGROUND_REMOVE)
        super.onDestroy()
    }
}
