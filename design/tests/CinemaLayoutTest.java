package com.vanimusic.lampa.offline;

public final class CinemaLayoutTest {
    private static void check(boolean ok,String label){if(!ok)throw new AssertionError(label);}
    public static void main(String[] args){
        CinemaLayout compact=CinemaLayout.from(320,640,false);
        check(compact.compact&&!compact.wide&&compact.railWidth==0,"compact phone");
        check(compact.headerActions(320,true,true,true)==0,"no crowded actions");
        check(compact.drawerWidth<=320,"drawer fits");
        CinemaLayout phone=CinemaLayout.from(412,900,false);
        check(!phone.wide&&!phone.compact&&phone.gutter==16,"phone");
        CinemaLayout landscape=CinemaLayout.from(800,360,false);
        check(landscape.wide&&landscape.railWidth==84,"landscape");
        CinemaLayout tv=CinemaLayout.from(960,540,true);
        check(tv.wide&&tv.headerActions(876,true,true,true)==2,"TV actions");
        check(tv.headerActions(360,true,true,true)==0,"narrow content");
        check(CinemaLayout.from(200,100,true).railWidth<=40,"small rail");
        check(CinemaLayout.from(Float.NaN,Float.NaN,false).drawerWidth==0,"invalid dimensions");
        check(tv.headerActions(Float.POSITIVE_INFINITY,true,true,true)==0,"invalid action dimensions");
        check(CinemaLayout.detailArtHeight(390,844,false,true)==335,"balanced portrait artwork");
        check(CinemaLayout.detailArtHeight(390,844,false,true)<=360,"portrait height capped");
        check(CinemaLayout.detailArtHeight(320,568,false,true)<=245,"compact phone fits");
        check(CinemaLayout.detailArtHeight(960,540,true,false)>=400,"large television artwork");
        check(CinemaLayout.detailArtHeight(800,320,true,false)<=282,"short landscape fits");
        check(CinemaLayout.detailArtHeight(Float.NaN,540,true,false)==0,"invalid artwork dimensions");
        check(CinemaLayout.playerCompact(320),"short landscape chrome");
        check(!CinemaLayout.playerCompact(844),"portrait chrome");
        check(!CinemaLayout.playerCenterTransport(240),"very short screen uses lower transport");
        check(CinemaLayout.playerCenterTransport(320),"landscape has central transport");
        check(CinemaLayout.playerControlSize(320,640,false)==44,"narrow phone controls fit");
        check(CinemaLayout.playerControlSize(960,540,true)==60,"TV transport size");
        check(CinemaLayout.playerControlSize(Float.NaN,540,true)==44,"invalid dimension safe");
        System.out.println("23 CinemaLayout scenarios passed");
    }
}
