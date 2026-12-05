package com.vanimusic.lampa.offline;

/** Screen-space policy shared by native navigation and chrome. Dimensions are dp. */
final class CinemaLayout {
    final boolean wide,compact;
    final int gutter,railWidth,headerHeight,bottomHeight,drawerWidth;
    private CinemaLayout(boolean wide,boolean compact,int gutter,int railWidth,int headerHeight,int bottomHeight,int drawerWidth){
        this.wide=wide;this.compact=compact;this.gutter=gutter;this.railWidth=railWidth;this.headerHeight=headerHeight;this.bottomHeight=bottomHeight;this.drawerWidth=drawerWidth;
    }
    static CinemaLayout from(float width,float height,boolean tv){
        width=Float.isFinite(width)?Math.max(0,width):0;
        height=Float.isFinite(height)?Math.max(0,height):0;
        boolean wide=tv||width>=720&&width>height;
        boolean compact=width<360;
        return new CinemaLayout(wide,compact,wide?28:compact?12:16,wide?Math.min(84,Math.round(width*.2f)):0,64,68,Math.round(Math.min(wide?320:340,width*.85f)));
    }
    int headerActions(float width,boolean back,boolean menu,boolean notification){
        if(!Float.isFinite(width))return 0;
        int reserved=2*gutter+140+(back?54:0)+(menu?52:0)+(notification?54:0)+54+54;
        return wide?Math.max(0,Math.min(2,(int)(width-reserved)/52)):0;
    }
}
