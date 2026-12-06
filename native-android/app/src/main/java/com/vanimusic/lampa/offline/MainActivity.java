package com.vanimusic.lampa.offline;

import androidx.activity.ComponentActivity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.ComponentName;
import android.content.pm.ResolveInfo;
import android.app.AlertDialog;
import java.util.ArrayList;
import java.util.List;
import android.content.res.AssetManager;
import android.graphics.Bitmap;
import android.graphics.Insets;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.WindowInsets;
import android.webkit.ServiceWorkerClient;
import android.webkit.ServiceWorkerController;
import android.webkit.WebChromeClient;
import android.webkit.WebMessage;
import android.webkit.WebMessagePort;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.net.URI;
import java.net.URLConnection;
import java.util.Collections;
import java.util.Locale;

import org.json.JSONException;
import org.json.JSONObject;

public class MainActivity extends ComponentActivity {
    private static final String APP_ORIGIN=CinemaHostPolicy.APP_ORIGIN;
    private static final String ENTRY_POINT=CinemaHostPolicy.ENTRY_POINT;
    private final Handler ui=new Handler(Looper.getMainLooper());
    private AlertDialog playerDialog;
    private Runnable choiceTimeout;
    private PlayerReply activeReply;
    private PlayerReply nativeSession;
    private static final int NATIVE_PLAYER_REQUEST=2714;
    private WebView browser;
    private WebMessagePort playerPort;
    private ConnectivityManager connectivity;
    private boolean watchingNetwork;

    private final ConnectivityManager.NetworkCallback networkCallback =
            new ConnectivityManager.NetworkCallback() {
                @Override public void onAvailable(Network network) {
                    runOnUiThread(MainActivity.this::updateConnectivity);
                }

                @Override public void onCapabilitiesChanged(Network network, NetworkCapabilities capabilities) {
                    runOnUiThread(MainActivity.this::updateConnectivity);
                }

                @Override public void onLost(Network network) {
                    runOnUiThread(MainActivity.this::updateConnectivity);
                }
            };

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);

        connectivity = getSystemService(ConnectivityManager.class);
        AssetManager assets = getApplicationContext().getAssets();

        FrameLayout root = new FrameLayout(this);
        root.setOnApplyWindowInsetsListener((view, insets) -> {
            if (android.os.Build.VERSION.SDK_INT >= 30) {
                Insets system = insets.getInsetsIgnoringVisibility(
                        WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                Insets avoid = Insets.max(system, insets.getInsets(WindowInsets.Type.ime()));
                view.setPadding(avoid.left, avoid.top, avoid.right, avoid.bottom);
                return WindowInsets.CONSUMED;
            }
            return insets;
        });

        browser = new WebView(this);
        WebSettings settings = browser.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setSupportMultipleWindows(false);
        settings.setJavaScriptCanOpenWindowsAutomatically(false);

        browser.setWebChromeClient(new WebChromeClient());
        browser.setWebViewClient(new WebViewClient() {
            @Override public void onPageStarted(WebView view, String url, Bitmap favicon) {
                closePlayerPort();
            }

            @Override public void onPageFinished(WebView view, String url) {
                if (isAppPage(url) && isAppPage(view.getUrl()) && playerPort == null) {
                    connectPlayerPort(view);
                }
            }

            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                return loadAsset(assets, request);
            }

            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if (isAssetOrigin(uri)) return request.isForMainFrame()&&!isAppPage(uri.toString());
                if (!"https".equals(uri.getScheme())) return true;
                if (!request.isForMainFrame()) return false;

                if (request.hasGesture()) {
                    try {
                        startActivity(new Intent(Intent.ACTION_VIEW, uri).addCategory(Intent.CATEGORY_BROWSABLE));
                    } catch (ActivityNotFoundException | SecurityException ignored) {
                        // Some television builds have no external browser.
                    }
                }
                return true;
            }
        });

        ServiceWorkerController.getInstance().setServiceWorkerClient(new AssetWorker(assets));

        root.addView(browser, new FrameLayout.LayoutParams(-1, -1));
        installContent(root, browser);
        updateConnectivity();
        browser.loadUrl(ENTRY_POINT);
    }

    private static final class AssetWorker extends ServiceWorkerClient {
        private final AssetManager assets;
        AssetWorker(AssetManager assets){this.assets=assets;}
        @Override public WebResourceResponse shouldInterceptRequest(WebResourceRequest request){return loadAsset(assets,request);}
    }

    protected void installContent(FrameLayout root, WebView view) {
        setContentView(root);
        view.requestFocus();
    }

    @Override
    protected void onStart() {
        super.onStart();
        if (connectivity != null && !watchingNetwork) {
            try{connectivity.registerDefaultNetworkCallback(networkCallback);watchingNetwork=true;}catch(SecurityException|IllegalArgumentException ignored){}
        }
        updateConnectivity();
    }

    @Override
    protected void onStop() {
        if (watchingNetwork) {
            try{connectivity.unregisterNetworkCallback(networkCallback);}catch(IllegalArgumentException ignored){}
            watchingNetwork=false;
        }
        if(activeReply!=null)activeReply.finish(false);
        super.onStop();
    }

    private void updateConnectivity() {
        if (browser == null || connectivity == null) return;

        NetworkCapabilities caps;
        try{Network network=connectivity.getActiveNetwork();caps=network!=null?connectivity.getNetworkCapabilities(network):null;}
        catch(SecurityException ignored){return;}
        // Android's validation probe and a catalog provider can have different
        // reachability, especially through VPNs and filtered networks.
        browser.setNetworkAvailable(caps != null && caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
                && !caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_CAPTIVE_PORTAL));
    }

    private static boolean isAssetOrigin(Uri uri){return CinemaHostPolicy.assetOrigin(CinemaHostPolicy.parse(uri.toString()));}
    private static boolean isAppPage(String url){return CinemaHostPolicy.appPage(url);}

    private final class PlayerReply {
        final WebMessagePort port; final WebView owner; final int id;
        boolean finished;
        PlayerReply(WebMessagePort port,WebView owner,int id){this.port=port;this.owner=owner;this.id=id;}
        boolean live(){return !finished&&port==playerPort&&owner==browser&&isAppPage(owner.getUrl())&&!isFinishing()&&!isDestroyed();}
        void send(boolean opened,boolean pending){
            if(!live())return;
            try{port.postMessage(new WebMessage(new JSONObject().put("id",id).put("opened",opened).put("pending",pending).toString()));}catch(JSONException|IllegalStateException ignored){}
        }
        void finish(boolean opened){
            if(finished)return;
            send(opened,false);finished=true;
            if(activeReply==this){activeReply=null;clearChoice();}
        }
    }
    private void clearChoice(){
        if(choiceTimeout!=null){ui.removeCallbacks(choiceTimeout);choiceTimeout=null;}
        AlertDialog dialog=playerDialog;playerDialog=null;
        if(dialog!=null){dialog.setOnDismissListener(null);dialog.dismiss();}
    }
    private void connectPlayerPort(WebView view){
        WebMessagePort[] channel=view.createWebMessageChannel();
        playerPort=channel[0];
        playerPort.setWebMessageCallback(new WebMessagePort.WebMessageCallback(){
            @Override public void onMessage(WebMessagePort port,WebMessage message){
                if(port!=playerPort||view!=browser||!isAppPage(view.getUrl()))return;
                String data=message.getData();if(data==null||data.length()>32768)return;
                try{
                    JSONObject request=new JSONObject(data);
                    int id=request.getInt("id");long expires=request.getLong("expires");
                    PlayerReply reply=new PlayerReply(port,view,id);
                    if(id<=0||!hasWindowFocus()||!CinemaHostPolicy.fresh(System.currentTimeMillis(),expires)){reply.finish(false);return;}
                    if("reset".equals(request.optString("action"))){reply.finish(resetPlayer());return;}
                    if(activeReply!=null||nativeSession!=null){reply.finish(false);return;}
                    activeReply=reply;
                    openPlayer(request,reply);
                }catch(JSONException|IllegalStateException ignored){}
            }
        });
        view.postWebMessage(new WebMessage("lampa-offline-player",new WebMessagePort[]{channel[1]}),Uri.parse(APP_ORIGIN));
    }
    private void closePlayerPort(){
        nativeSession=null;
        if(activeReply!=null){activeReply.finished=true;activeReply=null;}
        clearChoice();
        if(playerPort!=null){try{playerPort.close();}catch(IllegalStateException ignored){}playerPort=null;}
    }

    private boolean resetPlayer() {
        getSharedPreferences("cinema_player", MODE_PRIVATE).edit().remove("component").apply();
        return true;
    }

    private boolean launchVideoPlayer(Intent intent, ComponentName component) {
        try {
            startActivity(new Intent(intent).setComponent(component));
            getSharedPreferences("cinema_player", MODE_PRIVATE).edit().putString("component", component.flattenToString()).apply();
            return true;
        } catch (ActivityNotFoundException | SecurityException ignored) { return false; }
    }

    private void chooseVideoPlayer(Intent intent,PlayerReply reply) {
        List<ResolveInfo> candidates = getPackageManager().queryIntentActivities(intent, android.content.pm.PackageManager.MATCH_DEFAULT_ONLY);
        List<ComponentName> components = new ArrayList<>();
        List<CharSequence> labels = new ArrayList<>();
        for (ResolveInfo candidate : candidates) {
            if (candidate.activityInfo == null || !candidate.activityInfo.exported || getPackageName().equals(candidate.activityInfo.packageName)) continue;
            ComponentName component = new ComponentName(candidate.activityInfo.packageName, candidate.activityInfo.name);
            if (components.contains(component)) continue;
            components.add(component);
            labels.add(candidate.loadLabel(getPackageManager()));
        }
        if(components.isEmpty()){reply.finish(false);return;}
        String saved = getSharedPreferences("cinema_player", MODE_PRIVATE).getString("component", "");
        ComponentName previous = ComponentName.unflattenFromString(saved);
        if(previous!=null&&components.contains(previous)&&launchVideoPlayer(intent,previous)){reply.finish(true);return;}
        resetPlayer();
        if(components.size()==1){reply.finish(launchVideoPlayer(intent,components.get(0)));return;}
        final long deadline=SystemClock.elapsedRealtime()+CinemaHostPolicy.CHOICE_TIMEOUT_MS;
        playerDialog=new AlertDialog.Builder(this).setTitle("Выберите Android-плеер")
                .setItems(labels.toArray(new CharSequence[0]),(dialog,which)->{
                    boolean allowed=reply.live()&&SystemClock.elapsedRealtime()<deadline&&which>=0&&which<components.size();
                    reply.finish(allowed&&launchVideoPlayer(intent,components.get(which)));
                }).setNegativeButton("Отмена",(dialog,which)->reply.finish(false)).setOnCancelListener(dialog->reply.finish(false)).create();
        playerDialog.setOnDismissListener(dialog->reply.finish(false));
        choiceTimeout=()->reply.finish(false);
        ui.postDelayed(choiceTimeout,CinemaHostPolicy.CHOICE_TIMEOUT_MS);
        reply.send(false,true);
        try{playerDialog.show();}catch(RuntimeException ignored){reply.finish(false);}
    }

    private void openPlayer(JSONObject request,PlayerReply reply){
        URI parsed=CinemaHostPolicy.mediaUri(request.optString("url"));
        if(parsed==null){reply.finish(false);return;}
        Uri uri=Uri.parse(parsed.toASCIIString()).normalizeScheme();
        Intent intent=new Intent(Intent.ACTION_VIEW);
        try{
            if("native".equals(request.optString("action"))&&!request.optBoolean("youtube")){
                Intent nativeIntent=new Intent(this,CinemaAndroidPlayerActivity.class);
                nativeIntent.setData(uri);
                String nativeTitle=request.optString("title").replaceAll("[\\p{Cntrl}]","");
                nativeIntent.putExtra("title",nativeTitle.substring(0,Math.min(160,nativeTitle.length())));
                nativeIntent.putExtra("position",Math.max(0,request.optInt("position")));
                nativeSession=reply;
                try{startActivityForResult(nativeIntent,NATIVE_PLAYER_REQUEST);reply.finish(true);}
                catch(RuntimeException e){nativeSession=null;reply.finish(false);}
            }else if(request.optBoolean("youtube")){
                if(!"www.youtube.com".equalsIgnoreCase(parsed.getHost())||parsed.getPort()!=-1||!"/watch".equals(uri.getPath())){reply.finish(false);return;}
                String id=uri.getQueryParameter("v");
                if(id==null||!id.matches("[A-Za-z0-9_-]{11}")){reply.finish(false);return;}
                intent.setData(Uri.parse("https://www.youtube.com/watch?v="+id)).addCategory(Intent.CATEGORY_BROWSABLE);
                startActivity(intent);reply.finish(true);
            }else{
                intent.setDataAndType(uri,"video/*");
                String title=request.optString("title").replaceAll("[\\p{Cntrl}]","");
                intent.putExtra(Intent.EXTRA_TITLE,title.substring(0,Math.min(160,title.length())));
                int position=request.optInt("position");if(position>0)intent.putExtra("position",position);
                chooseVideoPlayer(intent,reply);
            }
        }catch(ActivityNotFoundException|SecurityException|IllegalArgumentException ignored){reply.finish(false);}
    }

    @Override
    protected void onActivityResult(int requestCode,int resultCode,Intent data){
        super.onActivityResult(requestCode,resultCode,data);
        if(requestCode!=NATIVE_PLAYER_REQUEST)return;
        PlayerReply session=nativeSession;nativeSession=null;
        if(session==null||session.port!=playerPort||session.owner!=browser||!isAppPage(browser.getUrl()))return;
        try{
            double position=data==null?0:data.getLongExtra("position",0)/1000.0;
            double duration=data==null?0:data.getLongExtra("duration",0)/1000.0;
            session.port.postMessage(new WebMessage(new JSONObject().put("id",session.id).put("playback",true).put("position",position).put("duration",duration).toString()));
        }catch(JSONException|IllegalStateException ignored){}
    }

    private static WebResourceResponse loadAsset(AssetManager assets, WebResourceRequest request) {
        Uri uri = request.getUrl();
        if (!isAssetOrigin(uri)) return null;

        String relative=CinemaHostPolicy.assetPath(uri.toString(),request.getMethod());
        if(relative==null)return notFound();

        try {
            String mime = mimeType(relative);
            String encoding = mime.startsWith("text/") || mime.contains("javascript") ? "UTF-8" : null;
            return new WebResourceResponse(mime, encoding, 200, "OK",
                    Collections.singletonMap("X-Content-Type-Options", "nosniff"),
                    assets.open("lampa/" + relative));
        } catch (IOException ignored) {
            return notFound();
        }
    }

    private static WebResourceResponse notFound() {
        return new WebResourceResponse("text/plain", "UTF-8", 404, "Not Found",
                Collections.emptyMap(), new ByteArrayInputStream(new byte[0]));
    }

    private static String mimeType(String path) {
        String lower = path.toLowerCase(Locale.ROOT);
        if (lower.endsWith(".js")) return "text/javascript";
        if (lower.endsWith(".css")) return "text/css";
        if (lower.endsWith(".wasm")) return "application/wasm";
        if (lower.endsWith(".webmanifest")) return "application/manifest+json";
        if (lower.endsWith(".json")) return "application/json";
        if (lower.endsWith(".svg")) return "image/svg+xml";
        if (lower.endsWith(".webp")) return "image/webp";
        if (lower.endsWith(".woff2")) return "font/woff2";
        if (lower.endsWith(".ttf")) return "font/ttf";
        String mime = URLConnection.guessContentTypeFromName(lower);
        return mime != null ? mime : "application/octet-stream";
    }

    @Override
    public void onBackPressed() {
        if(activeReply!=null){activeReply.finish(false);return;}
        if (browser == null) {
            super.onBackPressed();
            return;
        }

        browser.evaluateJavascript("(function(){var l=window.Lampa;"
                + "if(!window.appready||!l)return false;"
                + "var a=l.Activity.active(),c=l.Controller.enabled().name;"
                + "if(a&&a.component==='main'&&c==='content')return false;"
                + "l.Controller.back();return true;})()", handled -> {
            if (!"true".equals(handled) && !isFinishing()) super.onBackPressed();
        });
    }

    @Override
    protected void onDestroy() {
        closePlayerPort();
        ui.removeCallbacksAndMessages(null);
        if (browser != null) {
            if(browser.getParent() instanceof android.view.ViewGroup)((android.view.ViewGroup)browser.getParent()).removeView(browser);
            browser.destroy();
            browser = null;
        }
        super.onDestroy();
    }
}
