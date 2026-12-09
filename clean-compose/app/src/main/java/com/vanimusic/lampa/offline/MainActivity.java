// UI-only adaptation of the 0.4.0 wrapper, 2026-12-09.
package com.vanimusic.lampa.offline;

import androidx.activity.ComponentActivity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.res.AssetManager;
import android.graphics.Bitmap;
import android.graphics.Insets;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.Uri;
import android.os.Bundle;
import android.view.WindowInsets;
import android.webkit.ServiceWorkerClient;
import android.webkit.ServiceWorkerController;
import android.webkit.WebChromeClient;
import android.webkit.WebMessage;
import android.webkit.WebMessagePort;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceError;
import android.util.Log;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.net.URI;
import java.net.URISyntaxException;
import java.net.URLConnection;
import java.util.Collections;
import java.util.Locale;

import org.json.JSONException;
import org.json.JSONObject;

public final class MainActivity extends ComponentActivity {
    private static final String ASSET_HOST = "appassets.androidplatform.net";
    // Keep the origin for existing downloads; use a path outside the old service-worker scope.
    private static final String ASSET_PREFIX = "/lampa-clean/";
    private static final String APP_ORIGIN = "https://" + ASSET_HOST;
    private static final String ENTRY_POINT = APP_ORIGIN + ASSET_PREFIX;
    private WebView browser;
    private CleanMenus cleanMenus;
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

        browser.setWebChromeClient(new WebChromeClient());
        browser.setWebViewClient(new WebViewClient() {
            @Override public void onPageStarted(WebView view, String url, Bitmap favicon) {
                closePlayerPort();
                if (cleanMenus != null) cleanMenus.reset();
            }

            @Override public void onPageFinished(WebView view, String url) {
                if (isAppPage(url) && isAppPage(view.getUrl()) && playerPort == null) {
                    connectPlayerPort(view);
                    if (cleanMenus != null) cleanMenus.pageReady();
                }
            }

            // Record only destination hostname and numeric failure; never URL, headers, query or tokens.
            @Override public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
                reportNetworkFailure(request, "net", error.getErrorCode());
                super.onReceivedError(view, request, error);
            }

            @Override public void onReceivedHttpError(WebView view, WebResourceRequest request, WebResourceResponse response) {
                reportNetworkFailure(request, "http", response.getStatusCode());
                super.onReceivedHttpError(view, request, response);
            }

            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                return loadAsset(assets, request);
            }

            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri uri = request.getUrl();
                if (isAssetOrigin(uri)) return false;
                if (!"https".equals(uri.getScheme())) return true;
                if (!request.isForMainFrame()) return false;

                if (request.hasGesture()) {
                    try {
                        startActivity(new Intent(Intent.ACTION_VIEW, uri).addCategory(Intent.CATEGORY_BROWSABLE));
                    } catch (ActivityNotFoundException ignored) {
                        // Some television builds have no external browser.
                    }
                }
                return true;
            }
        });

        ServiceWorkerController.getInstance().setServiceWorkerClient(new ServiceWorkerClient() {
            @Override public WebResourceResponse shouldInterceptRequest(WebResourceRequest request) {
                return loadAsset(assets, request);
            }
        });

        root.addView(browser, new FrameLayout.LayoutParams(-1, -1));
        setContentView(root);
        cleanMenus = new CleanMenus(this, root, browser);
        browser.requestFocus();
        updateConnectivity();
        browser.loadUrl(ENTRY_POINT);
    }

    @Override
    protected void onStart() {
        super.onStart();
        if (cleanMenus != null) cleanMenus.start();
        if (connectivity != null && !watchingNetwork) {
            connectivity.registerDefaultNetworkCallback(networkCallback);
            watchingNetwork = true;
        }
        updateConnectivity();
    }

    @Override
    protected void onStop() {
        if (cleanMenus != null) cleanMenus.stop();
        if (watchingNetwork) {
            connectivity.unregisterNetworkCallback(networkCallback);
            watchingNetwork = false;
        }
        super.onStop();
    }

    private void updateConnectivity() {
        if (browser == null || connectivity == null) return;

        Network network = connectivity.getActiveNetwork();
        NetworkCapabilities caps = network != null ? connectivity.getNetworkCapabilities(network) : null;
        // Android's validation probe and a catalog provider can have different
        // reachability, especially through VPNs and filtered networks.
        browser.setNetworkAvailable(caps != null && caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
                && !caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_CAPTIVE_PORTAL));
    }

    private long lastNetworkReport;
    private int networkReportCount;
    private void reportNetworkFailure(WebResourceRequest request, String type, int code) {
        if (!isAppPage(browser == null ? null : browser.getUrl())) return;
        String host = request.getUrl().getHost();
        if (host == null || ASSET_HOST.equalsIgnoreCase(host)) return;
        long now = android.os.SystemClock.elapsedRealtime();
        if (now - lastNetworkReport > 30000) { lastNetworkReport = now; networkReportCount = 0; }
        if (networkReportCount++ >= 12) return;
        // Only known provider labels, no private proxy hostnames.
        String provider = host.equalsIgnoreCase("api.themoviedb.org") || host.equalsIgnoreCase("image.tmdb.org")
                ? "TMDB" : "external";
        Log.w("LampaCleanNetwork", provider + " " + type + " " + code);
    }

    private static boolean isAssetOrigin(Uri uri) {
        return "https".equals(uri.getScheme()) && ASSET_HOST.equals(uri.getHost())
                && uri.getPort() == -1 && uri.getUserInfo() == null;
    }

    private static boolean isAppPage(String url) {
        if (url == null) return false;
        Uri uri = Uri.parse(url);
        return isAssetOrigin(uri) && (ASSET_PREFIX.equals(uri.getPath())
                || (ASSET_PREFIX + "index.html").equals(uri.getPath()));
    }

    private void connectPlayerPort(WebView view) {
        WebMessagePort[] channel = view.createWebMessageChannel();
        playerPort = channel[0];
        playerPort.setWebMessageCallback(new WebMessagePort.WebMessageCallback() {
            @Override public void onMessage(WebMessagePort port, WebMessage message) {
                if (port != playerPort || view != browser || !isAppPage(view.getUrl())) return;
                String data = message.getData();
                if (data == null || data.length() > 32768) return;
                try {
                    JSONObject request = new JSONObject(data);
                    int id = request.getInt("id");
                    long now = System.currentTimeMillis();
                    long expires = request.getLong("expires");
                    boolean opened = hasWindowFocus() && expires >= now && expires - now <= 3000
                            && openPlayer(request);
                    port.postMessage(new WebMessage(new JSONObject().put("id", id)
                            .put("opened", opened).toString()));
                } catch (JSONException | IllegalStateException ignored) {
                    // Ignore invalid messages and ports closed by navigation.
                }
            }
        });
        view.postWebMessage(new WebMessage("lampa-offline-player", new WebMessagePort[] {channel[1]}),
                Uri.parse(APP_ORIGIN));
    }

    private void closePlayerPort() {
        if (playerPort == null) return;
        playerPort.close();
        playerPort = null;
    }

    private boolean openPlayer(JSONObject request) {
        String url = request.optString("url");
        if (url.length() > 8192) return false;
        URI parsed;
        try {
            parsed = new URI(url);
        } catch (URISyntaxException ignored) {
            return false;
        }
        String host = parsed.getHost();
        if (!"https".equalsIgnoreCase(parsed.getScheme()) || host == null
                || ASSET_HOST.equalsIgnoreCase(host) || parsed.getRawUserInfo() != null) return false;

        Uri uri = Uri.parse(parsed.toASCIIString()).normalizeScheme();
        Intent intent = new Intent(Intent.ACTION_VIEW);
        if (request.optBoolean("youtube")) {
            if (!"www.youtube.com".equalsIgnoreCase(host) || parsed.getPort() != -1
                    || !"/watch".equals(uri.getPath())) return false;
            String id = uri.getQueryParameter("v");
            if (id == null || !id.matches("[A-Za-z0-9_-]{11}")) return false;
            intent.setData(Uri.parse("https://www.youtube.com/watch?v=" + id))
                    .addCategory(Intent.CATEGORY_BROWSABLE);
        } else {
            intent.setDataAndType(uri, "video/*");
            String title = request.optString("title").replaceAll("[\\p{Cntrl}]", "");
            intent.putExtra(Intent.EXTRA_TITLE, title.substring(0, Math.min(160, title.length())));
            int position = request.optInt("position");
            if (position > 0) intent.putExtra("position", position);
            if (intent.resolveActivity(getPackageManager()) == null) return false;
            intent = Intent.createChooser(intent, null);
        }
        try {
            startActivity(intent);
            return true;
        } catch (ActivityNotFoundException | SecurityException ignored) {
            return false;
        }
    }

    private static WebResourceResponse loadAsset(AssetManager assets, WebResourceRequest request) {
        Uri uri = request.getUrl();
        if (!isAssetOrigin(uri)) return null;

        String path = uri.getPath();
        if (path == null || !path.startsWith(ASSET_PREFIX) || !"GET".equals(request.getMethod())) return notFound();

        String relative = path.substring(ASSET_PREFIX.length());
        if (relative.isEmpty()) relative = "index.html";
        if (!relative.matches("[A-Za-z0-9_./-]+") || relative.startsWith("/") || relative.contains("..")) {
            return notFound();
        }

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
        if (cleanMenus != null) { cleanMenus.destroy(); cleanMenus = null; }
        closePlayerPort();
        if (browser != null) {
            ((FrameLayout) browser.getParent()).removeView(browser);
            browser.destroy();
            browser = null;
        }
        super.onDestroy();
    }
}
