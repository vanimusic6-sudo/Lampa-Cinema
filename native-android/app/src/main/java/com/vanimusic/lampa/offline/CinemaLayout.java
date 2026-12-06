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
        return new CinemaLayout(wide,compact,wide?28:compact?12:16,wide?Math.min(84,Math.round(width*.2f)):0,64,68,Math.round(Math.min(wide?320:320,width*.82f)));
    }
    // Give artwork its own space; title/action measurement must never shrink it.
    static int detailArtHeight(float width,float height,boolean wide,boolean portrait){
        if(!Float.isFinite(width)||!Float.isFinite(height)||width<=0||height<=0)return 0;
        float desired=wide?Math.max(360,width*.48f):portrait?width*.86f:width*.76f;
        float ceiling=wide?Math.min(540,height*.88f):portrait?Math.min(360,height*.43f):Math.min(440,height*.52f);
        return Math.max(1,Math.round(Math.min(desired,ceiling)));
    }
    static boolean playerCompact(float height){return !Float.isFinite(height)||height<400;}
    static boolean playerCenterTransport(float height){return Float.isFinite(height)&&height>=280;}
    static int playerControlSize(float width,float height,boolean tv){
        if(!Float.isFinite(width)||!Float.isFinite(height)||width<360||height<280)return 44;
        if(tv&&height>=400&&width>=700)return 60;
        return height>=400&&width>=600?54:48;
    }
    int headerActions(float width,boolean back,boolean menu,boolean notification){
        if(!Float.isFinite(width))return 0;
        int reserved=2*gutter+140+(back?54:0)+(menu?52:0)+(notification?54:0)+54+54;
        return wide?Math.max(0,Math.min(2,(int)(width-reserved)/52)):0;
    }
}
