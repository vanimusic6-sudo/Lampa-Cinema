package com.vanimusic.lampa.offline;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.FrameLayout;
import android.widget.MediaController;
import android.widget.ProgressBar;
import android.widget.VideoView;
import android.widget.TextView;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import java.net.URI;

/** Android framework playback, in Cinema's own task. No external intent, service or new dependency. */
public final class CinemaAndroidPlayerActivity extends Activity {
    private VideoView video;
    private ProgressBar loading;
    private MediaController controls;
    private Uri source;
    private long position,duration;
    private boolean ready,closing,started,resumePlaying=true,failed;
    private AlertDialog errorDialog;

    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        URI checked=CinemaHostPolicy.mediaUri(getIntent().getDataString());
        if(checked==null){finish();return;}
        source=Uri.parse(checked.toASCIIString());
        position=state==null?Math.max(0,getIntent().getIntExtra("position",0)):state.getLong("position");
        duration=state==null?0:state.getLong("duration");
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        FrameLayout frame=new FrameLayout(this);frame.setBackgroundColor(Color.BLACK);
        video=new VideoView(this);
        FrameLayout.LayoutParams videoParams=new FrameLayout.LayoutParams(-1,-1,Gravity.CENTER);
        frame.addView(video,videoParams);
        loading=new ProgressBar(this);
        int size=(int)(44*getResources().getDisplayMetrics().density);
        frame.addView(loading,new FrameLayout.LayoutParams(size,size,Gravity.CENTER));
        TextView back=new TextView(this);back.setText("‹  Назад");back.setTextColor(Color.WHITE);back.setTextSize(18);
        int pad=(int)(16*getResources().getDisplayMetrics().density);
        back.setPadding(pad,pad,pad,pad);back.setBackgroundColor(0x99000000);back.setFocusable(true);
        back.setContentDescription("Закрыть плеер");back.setOnClickListener(v->finish());
        frame.addView(back,new FrameLayout.LayoutParams(-2,-2,Gravity.TOP|Gravity.START));
        controls=new MediaController(this);
        controls.setAnchorView(video);video.setMediaController(controls);
        setContentView(frame);
        WindowCompat.setDecorFitsSystemWindows(getWindow(),false);
        androidx.core.view.WindowInsetsControllerCompat bars=WindowCompat.getInsetsController(getWindow(),frame);
        bars.setSystemBarsBehavior(androidx.core.view.WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
        bars.hide(WindowInsetsCompat.Type.systemBars());
        video.setOnPreparedListener(player->{
            if(closing||!started)return;
            ready=true;failed=false;loading.setVisibility(View.GONE);
            duration=Math.max(0,video.getDuration());
            if(position>0&&(duration<=0||position<duration))video.seekTo((int)Math.min(position,Integer.MAX_VALUE));
            if(resumePlaying)video.start();
            video.requestFocus();controls.show(2500);
        });
        video.setOnCompletionListener(player->{position=duration;ready=false;finish();});
        video.setOnErrorListener((player,what,extra)->{
            if(closing||!started)return true;
            capture();ready=false;failed=true;loading.setVisibility(View.GONE);controls.hide();
            if(errorDialog==null){
                errorDialog=new AlertDialog.Builder(this).setTitle("Видео не воспроизводится")
                    .setMessage("Android-плеер не смог открыть поток или декодировать видео.")
                    .setPositiveButton("Повторить",(d,w)->{errorDialog=null;resumePlaying=true;prepare();})
                    .setNegativeButton("Назад",(d,w)->finish()).setOnCancelListener(d->finish()).create();
                errorDialog.show();
            }
            return true;
        });
    }

    private void prepare(){
        if(source==null||video==null||closing||!started)return;
        ready=false;failed=false;loading.setVisibility(View.VISIBLE);
        video.setVideoURI(source);
    }

    private void capture(){
        if(!ready||video==null)return;
        int current=video.getCurrentPosition(),total=video.getDuration();
        if(current>=0)position=current;
        if(total>0)duration=total;
    }

    @Override protected void onStart(){super.onStart();started=true;if(!failed)prepare();}
    @Override protected void onPause(){
        if(video!=null&&ready&&!closing){capture();resumePlaying=video.isPlaying();video.pause();}
        super.onPause();
    }
    @Override protected void onStop(){
        started=false;if(video!=null){capture();ready=false;controls.hide();video.stopPlayback();}
        super.onStop();
    }
    @Override protected void onSaveInstanceState(Bundle out){
        capture();out.putLong("position",position);out.putLong("duration",duration);super.onSaveInstanceState(out);
    }
    @Override public boolean dispatchKeyEvent(KeyEvent event){
        if(event.getKeyCode()==KeyEvent.KEYCODE_BACK){if(event.getAction()==KeyEvent.ACTION_UP)finish();return true;}
        return super.dispatchKeyEvent(event);
    }
    @Override public void onBackPressed(){finish();}
    @Override public void finish(){
        if(!closing){
            capture();closing=true;
            if(video!=null){ready=false;video.stopPlayback();}
            if(controls!=null)controls.hide();
            setResult(RESULT_OK,new Intent().putExtra("position",position).putExtra("duration",duration));
        }
        super.finish();
    }
    @Override protected void onDestroy(){
        if(errorDialog!=null){errorDialog.dismiss();errorDialog=null;}
        if(video!=null){ready=false;video.stopPlayback();}
        super.onDestroy();
    }
}
