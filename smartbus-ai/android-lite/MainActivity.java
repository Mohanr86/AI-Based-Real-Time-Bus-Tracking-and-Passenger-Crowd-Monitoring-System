package org.smartbus.chennai.lite;

import android.app.Activity;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.view.ViewGroup;
import android.webkit.*;
import android.widget.*;
import java.io.*;


public final class MainActivity extends Activity {
    private WebView page;
    private GeolocationPermissions.Callback pending;
    private String requester;
    private static final String FINE = android.Manifest.permission.ACCESS_FINE_LOCATION;
    private static final String COARSE = android.Manifest.permission.ACCESS_COARSE_LOCATION;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setFitsSystemWindows(true);
        layout.setBackgroundColor(Color.WHITE);
        setContentView(layout);
        open(layout, Operator.ORIGIN);
    }

    private void open(LinearLayout layout, String origin) {
        page = new WebView(this);
        layout.addView(page, new LinearLayout.LayoutParams(-1, -1));
        WebSettings settings = page.getSettings();
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        page.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return !request.getUrl().toString().startsWith(origin + "/");
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                Uri u = request.getUrl();
                if (!u.toString().startsWith(origin + "/")) return null;
                String path = u.getPath();
                if (path.matches("/(api|ws)/.*")) return null;
                String file = path.matches("/assets/[a-zA-Z0-9_.-]+") ? path.substring(1) : "index.html";
                if ("/quick.html".equals(path) || "/quick.js".equals(path)) file = path.substring(1);
                String mime = file.endsWith(".js") ? "application/javascript" :
                    file.endsWith(".css") ? "text/css" : "text/html";
                try {
                    return new WebResourceResponse(mime, "UTF-8", getAssets().open(file));
                } catch (IOException missing) {
                    return new WebResourceResponse("text/plain", "UTF-8", null);
                }
            }
        });
        page.setWebChromeClient(new WebChromeClient() {
            @Override public void onGeolocationPermissionsShowPrompt(String site, GeolocationPermissions.Callback callback) {
                if (!(site.equals(origin) || site.equals(origin + "/")) || pending != null) {
                    callback.invoke(site, false, false);
                } else if (locationAllowed()) {
                    callback.invoke(site, true, false);
                } else {
                    pending = callback;
                    requester = site;
                    requestPermissions(new String[]{COARSE, FINE}, 1);
                }
            }
        });
        page.loadUrl(origin + "/quick.html");
    }

    private boolean locationAllowed() {
        return checkSelfPermission(COARSE) == PackageManager.PERMISSION_GRANTED ||
            checkSelfPermission(FINE) == PackageManager.PERMISSION_GRANTED;
    }

    @Override public void onRequestPermissionsResult(int code, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(code, permissions, results);
        if (code == 1 && pending != null) {
            pending.invoke(requester, locationAllowed(), false);
            pending = null;
        }
    }

    @Override protected void onDestroy() {
        if (page != null) {
            ((ViewGroup) page.getParent()).removeView(page);
            page.destroy();
        }
        super.onDestroy();
    }
}
