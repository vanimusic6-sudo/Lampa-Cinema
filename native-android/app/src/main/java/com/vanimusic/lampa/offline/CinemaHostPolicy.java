package com.vanimusic.lampa.offline;

import java.net.URI;
import java.net.URISyntaxException;

/** Pure allowlist and expiry rules for the native WebView host. */
final class CinemaHostPolicy {
    static final String ASSET_HOST="appassets.androidplatform.net";
    static final String ASSET_PREFIX="/lampa-clean/";
    static final String APP_ORIGIN="https://"+ASSET_HOST;
    static final String ENTRY_POINT=APP_ORIGIN+ASSET_PREFIX;
    static final long CHOICE_TIMEOUT_MS=60000;
    static URI parse(String url) {
        if(url==null||url.length()>8192)return null;
        try{return new URI(url);}catch(URISyntaxException ignored){return null;}
    }
    static boolean assetOrigin(URI uri) {
        return uri!=null&&"https".equals(uri.getScheme())&&ASSET_HOST.equals(uri.getHost())&&uri.getPort()==-1&&uri.getRawUserInfo()==null;
    }
    static boolean appPage(String url) {
        URI uri=parse(url);
        return assetOrigin(uri)&&(ASSET_PREFIX.equals(uri.getPath())||(ASSET_PREFIX+"index.html").equals(uri.getPath()));
    }
    static String assetPath(String url,String method) {
        URI uri=parse(url);
        if(!assetOrigin(uri)||!"GET".equals(method))return null;
        String path=uri.getPath();
        if(path==null||!path.startsWith(ASSET_PREFIX))return null;
        String relative=path.substring(ASSET_PREFIX.length());
        if(relative.isEmpty())relative="index.html";
        return relative.matches("[A-Za-z0-9_./-]+")&&!relative.startsWith("/")&&!relative.contains("..")?relative:null;
    }
    static URI mediaUri(String url) {
        URI uri=parse(url);
        return uri!=null&&"https".equalsIgnoreCase(uri.getScheme())&&uri.getHost()!=null&&!ASSET_HOST.equalsIgnoreCase(uri.getHost())&&uri.getRawUserInfo()==null?uri:null;
    }
    static boolean fresh(long now,long expires) {
        return now>=0&&expires>=now&&expires-now<=3000;
    }
}
