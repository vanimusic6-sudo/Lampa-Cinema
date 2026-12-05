package com.vanimusic.lampa.offline;
public final class CinemaHostPolicyTest {
    private static void check(boolean value,String label){if(!value)throw new AssertionError(label);}
    public static void main(String[] args){
        String base=CinemaHostPolicy.ENTRY_POINT;
        check(CinemaHostPolicy.appPage(base),"entry");
        check(CinemaHostPolicy.appPage(base+"index.html#home"),"app hash");
        check(!CinemaHostPolicy.appPage(base+"app.min.js"),"script is not a page");
        check(!CinemaHostPolicy.appPage("https://appassets.androidplatform.net.evil.test/lampa-clean/"),"host spoof");
        check(!CinemaHostPolicy.appPage("https://evil@appassets.androidplatform.net/lampa-clean/"),"userinfo");
        check("index.html".equals(CinemaHostPolicy.assetPath(base,"GET")),"asset root");
        check(CinemaHostPolicy.assetPath(base+"%2e%2e/secret","GET")==null,"encoded traversal");
        check(CinemaHostPolicy.assetPath(base+"app.min.js","POST")==null,"method");
        check(CinemaHostPolicy.mediaUri("https://media.example/video.mp4")!=null,"HTTPS video");
        check(CinemaHostPolicy.mediaUri("https://user:pass@media.example/video.mp4")==null,"credentials");
        check(CinemaHostPolicy.mediaUri(base)==null,"local asset");
        check(CinemaHostPolicy.mediaUri("file:///data/private.mp4")==null,"file");
        check(CinemaHostPolicy.fresh(1000,3999)&&!CinemaHostPolicy.fresh(1000,4001)&&!CinemaHostPolicy.fresh(1000,999),"expiry");
        System.out.println("13 CinemaHostPolicy scenarios passed");
    }
}
