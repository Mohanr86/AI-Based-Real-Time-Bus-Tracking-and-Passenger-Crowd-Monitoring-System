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
import java.net.URI;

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
        open(layout, getPreferences(0).getString("origin", "https://smartbus.invalid"));
    }

    private void configure(LinearLayout layout) {
        layout.removeAllViews();
        if (page != null) {
            page.destroy();
            page = null;
        }
        int pad = (int)(20 * getResources().getDisplayMetrics().density);
        layout.setPadding(pad, pad, pad, pad);
        TextView title = new TextView(this);
        title.setText("SmartBus Lite");
        title.setTextSize(28);
        title.setTextColor(0xff007466);
        layout.addView(title);
        TextView intro = new TextView(this);
        intro.setText("\nEnter the trusted HTTPS server address supplied by your transit operator. GPS sharing requires the app to stay open.\n");
        layout.addView(intro);
        EditText address = new EditText(this);
        address.setHint("https://bus.example.org");
        address.setSingleLine();
        address.setInputType(17);
        address.setText(getPreferences(0).getString("origin", ""));
        layout.addView(address);
        Button connect = new Button(this);
        connect.setText("Open SmartBus");
        layout.addView(connect);
        Button demo = new Button(this);
        demo.setText("Explore offline demo");
        layout.addView(demo);
        demo.setOnClickListener(v -> {
            getPreferences(0).edit().remove("origin").apply();
            layout.removeAllViews();
            layout.setPadding(0,0,0,0);
            open(layout, "https://smartbus.invalid");
        });
        connect.setOnClickListener(v -> {
            try {
                URI uri = URI.create(address.getText().toString().trim());
                if (!"https".equals(uri.getScheme()) || uri.getHost() == null ||
                    uri.getUserInfo() != null || uri.getQuery() != null || uri.getFragment() != null ||
                    !uri.getPath().matches("/?") || uri.getPort() > 65535 || uri.getPort() == 0)
                    throw new IllegalArgumentException();
                String origin = "https://" + uri.getHost().toLowerCase(java.util.Locale.ROOT)
                    + (uri.getPort() < 0 || uri.getPort() == 443 ? "" : ":" + uri.getPort());
                getPreferences(0).edit().putString("origin", origin).apply();
                layout.removeAllViews();
                layout.setPadding(0, 0, 0, 0);
                open(layout, origin);
            } catch (IllegalArgumentException e) {
                address.setError("Enter only the HTTPS origin without a path or credentials.");
            }
        });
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
                if (request.isForMainFrame() && request.getUrl().toString().equals(origin + "/connect")) {
                    view.post(() -> configure(layout));
                    return true;
                }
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
