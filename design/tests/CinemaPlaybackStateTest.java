package com.vanimusic.lampa.offline;

public final class CinemaPlaybackStateTest {
    private static void check(boolean value,String label){if(!value)throw new AssertionError(label);}
    public static void main(String[] args){
        CinemaPlaybackState s=new CinemaPlaybackState();
        s.update(12,100,1,0);check(s.position()==12,"initial snapshot");
        s.drag(60);s.update(13,100,1,100);check(s.position()==60&&s.dragging(),"decoder cannot move active scrub");
        check(s.release(200)==60&&!s.dragging()&&s.awaiting(),"commit seek");
        s.update(14,100,1,300);check(s.position()==60&&s.awaiting(),"old decoder position ignored");
        s.update(60.5,100,1,400);check(s.position()==60.5&&!s.awaiting(),"acknowledgment");
        s.drag(90);s.release(500);s.update(61,100,1,2200);check(s.position()==61&&!s.awaiting(),"failed seek timeout");
        s.drag(1000);check(s.position()==100,"upper bound");s.drag(-1);check(s.position()==0,"lower bound");
        s.drag(40);s.update(3,100,2,2300);check(s.position()==3&&!s.dragging()&&Double.isNaN(s.release(2300)),"episode change cancels drag");
        s.drag(30);s.release(2400);s.update(0,0,2,2401);check(s.position()==0&&!s.awaiting(),"unknown duration cancels seek");
        s.drag(10);check(Double.isNaN(s.release(2500)),"seek disabled without duration");
        s.update(Double.NaN,Double.POSITIVE_INFINITY,3,2501);check(s.position()==0,"invalid numbers");
        s.update(400000,400000,3,2502);check(s.position()==356400,"bounded long duration");
        System.out.println("12 CinemaPlaybackState scenarios passed");
    }
}
