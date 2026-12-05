package com.vanimusic.lampa.offline;

/** Owns scrubbing and the brief interval between sending seek and decoder acknowledgment. */
final class CinemaPlaybackState {
    private static final long SEEK_TIMEOUT_MS=1600;
    private double duration, position;
    private int revision=Integer.MIN_VALUE;
    private boolean dragging, awaiting;
    private long deadline;

    double position(){return position;}
    boolean dragging(){return dragging;}
    boolean awaiting(){return awaiting;}
    void update(double reported,double length,int revision,long now){
        double nextDuration=Double.isFinite(length)?Math.max(0,Math.min(356400,length)):0;
        if(this.revision!=revision||nextDuration==0||Math.abs(duration-nextDuration)>2.0){
            dragging=false;awaiting=false;
        }
        this.revision=revision;
        duration=nextDuration;
        double actual=clamp(reported);
        if(dragging){position=clamp(position);return;}
        if(awaiting&&now<deadline&&Math.abs(actual-position)>1.5){position=clamp(position);return;}
        awaiting=false;
        position=actual;
    }
    void drag(double value){if(duration>0&&Double.isFinite(value)){awaiting=false;dragging=true;position=clamp(value);}}
    double release(long now){
        if(!dragging||duration<=0){dragging=false;return Double.NaN;}
        dragging=false;awaiting=true;deadline=now+SEEK_TIMEOUT_MS;return position;
    }
    private double clamp(double value){return Double.isFinite(value)?Math.max(0,Math.min(duration,value)):0;}
}
