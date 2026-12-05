package com.vanimusic.lampa.offline;

/** Playback presentation state, independent of Android and the decoder. */
final class CinemaPlaybackState {
    private double duration;
    private double position;
    private boolean dragging;

    double position(){return position;}
    double duration(){return duration;}
    boolean dragging(){return dragging;}
    void update(double reported,double length){
        duration=Double.isFinite(length)?Math.max(0,length):0;
        if(!dragging)position=clamp(reported);
    }
    void drag(double value){if(duration>0){dragging=true;position=clamp(value);}}
    double release(){dragging=false;return position;}
    private double clamp(double value){return Double.isFinite(value)?Math.max(0,Math.min(duration,value)):0;}
}
