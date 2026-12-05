package com.vanimusic.lampa.offline;

/** Screen-space policy shared by native navigation and chrome. Dimensions are dp. */
final class CinemaLayout {
    final boolean wide,compact;
    final int gutter,railWidth,headerHeight,bottomHeight,drawerWidth;
    private CinemaLayout(boolean wide,boolean compact,int gutter,int railWidth,int headerHeight,int bottomHeight,int drawerWidth){
        this.wide=wide;this.compact=compact;this.gutter=gutter;this.railWidth=railWidth;this.headerHeight=headerHeight;this.bottomHeight=bottomHeight;this.drawerWidth=drawerWidth;
    }
    static CinemaLayout from(float width,float height,boolean tv){
        boolean wide=tv||width>=720&&width>height;
        boolean compact=width<360;
        return new CinemaLayout(wide,compact,wide?28:compact?12:16,wide?84:0,64,64,Math.round(Math.min(wide?320:340,width*.85f)));
    }
    int headerActions(float width,boolean back,boolean menu,boolean notification){
        int reserved=2*gutter+140+(back?48:0)+(menu?48:0)+(notification?48:0)+48;
        return wide?Math.max(0,Math.min(2,(int)(width-reserved)/52)):0;
    }
}
