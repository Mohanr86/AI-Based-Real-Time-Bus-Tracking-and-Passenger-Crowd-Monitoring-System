package org.smartbus.chennai.lite;

import android.app.Activity;
import android.content.*;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.*;
import android.widget.*;

// Keep the hosted live map isolated from the trusted local Leaflet view.
public final class MtcMapActivity extends Activity {
    private WebView map;
    private Uri url;

    private static boolean allowed(Uri u) {
        return "https".equals(u.getScheme()) && "maps.reclaim.city".equals(u.getAuthority());
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        url=getIntent().getData();
        if(url==null || !allowed(url)){finish();return;}
        LinearLayout root=new LinearLayout(this);
        root.setFitsSystemWindows(true);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(0xff112e71);
        LinearLayout bar=new LinearLayout(this);
        root.addView(bar);
        for(String label:new String[]{"‹ Back","Reload","Browser"}) {
            Button b=new Button(this);
            b.setText(label);
            b.setAllCaps(false);
            bar.addView(b,new LinearLayout.LayoutParams(0,-2,1));
            b.setOnClickListener(v->{
                if(label.equals("‹ Back")) finish();
                else if(label.equals("Reload")) map.loadUrl(url.toString());
                else try {startActivity(new Intent(Intent.ACTION_VIEW,url));}
                catch(ActivityNotFoundException e){Toast.makeText(this,"Browser unavailable",Toast.LENGTH_SHORT).show();}
            });
        }
        map=new WebView(this);
        WebSettings settings=map.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setGeolocationEnabled(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        map.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){
                return r.isForMainFrame() && !allowed(r.getUrl());
            }
        });
        root.addView(map,new LinearLayout.LayoutParams(-1,0,1));
        setContentView(root);
        map.loadUrl(url.toString());
    }
    @Override protected void onPause(){if(map!=null)map.onPause();super.onPause();}
    @Override protected void onResume(){super.onResume();if(map!=null)map.onResume();}
    @Override protected void onDestroy(){
        if(map!=null){
            ((LinearLayout)map.getParent()).removeView(map);
            map.destroy();
        }
        super.onDestroy();
    }
}
