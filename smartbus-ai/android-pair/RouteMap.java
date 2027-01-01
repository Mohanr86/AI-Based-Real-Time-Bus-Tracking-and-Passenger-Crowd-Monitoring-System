package org.smartbus.chennai.lite;

import android.content.*;
import android.webkit.*;
import android.view.MotionEvent;
import java.io.*;
import org.json.*;

final class RouteMap extends WebView {
    private static final String ROOT="https://map.smartbus.invalid/";
    private boolean ready;
    private String pending;
    private int selected;
    private boolean closed;

    RouteMap(Context context,String[] names,double[] pins,boolean edit) {
        super(context);
        getSettings().setAllowFileAccess(false);
        getSettings().setAllowContentAccess(false);
        getSettings().setJavaScriptEnabled(true);
        getSettings().setUserAgentString(getSettings().getUserAgentString()+" SmartBusLive/6.0 (org.smartbus.chennai.lite)");
        JSONArray labels=new JSONArray(), points=new JSONArray();
        for(int i=0;i<names.length;i++) {
            labels.put(names[i]);
            if(Double.isNaN(pins[2*i])) points.put(JSONObject.NULL);
            else points.put(new JSONArray().put(Double.valueOf(pins[i*2])).put(Double.valueOf(pins[i*2+1])));
        }
        setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){return true;}
            @Override public WebResourceResponse shouldInterceptRequest(WebView view,WebResourceRequest request) {
                String url=request.getUrl().toString();
                if(url.startsWith("https://tile.openstreetmap.org/"))return null;
                if(url.startsWith(ROOT)){
                    String file=url.substring(ROOT.length());
                    String mime=file.equals("leaflet.js")?"application/javascript":file.equals("leaflet.css")?"text/css":file.equals("map.html")?"text/html":null;
                    if(mime!=null)try{
                        return new WebResourceResponse(mime,"UTF-8",getResources().getAssets().open(file));
                    }catch(IOException ignored){}
                }
                return new WebResourceResponse("text/plain","UTF-8",null);
            }
            @Override public void onPageFinished(WebView v,String url) {
                if(closed || !url.equals(ROOT+"map.html"))return;
                ready=true;
                run("init("+labels+","+points+","+edit+")");
                if(edit)choose(selected);
                if(pending!=null)run(pending);
            }
        });
        loadUrl(ROOT+"map.html");
    }

    @Override public boolean onTouchEvent(MotionEvent event) {
        if(getParent()!=null)getParent().requestDisallowInterceptTouchEvent(event.getActionMasked()!=MotionEvent.ACTION_UP && event.getActionMasked()!=MotionEvent.ACTION_CANCEL);
        return super.onTouchEvent(event);
    }

    void run(String script){if(ready && !closed)evaluateJavascript(script,null);}
    void choose(int i){selected=i;run("choose("+i+")");}
    void setPin(int i,double lat,double lon){run("pin("+i+","+lat+","+lon+");map.setView(["+lat+","+lon+"],16)");}
    void exportPins(ValueCallback<String> callback){
        if(!ready || closed) callback.onReceiveValue("null");
        else evaluateJavascript("coords",callback);
    }
    void fleet(JSONArray rows){pending="fleet("+rows+")";run(pending);}
    void road(double[][] points){
        pending="showRoad("+java.util.Arrays.deepToString(points)+")";
        run(pending);
    }
    void update(Trip.Fix fix,boolean fresh){
        pending=fresh?"move("+fix.time+","+fix.lat+","+fix.lon+",false)":"move(0,0,0,true)";
        run(pending);
    }
    void track(MtcBus bus,int destination,boolean fresh){
        pending=fresh?"trackMtc("+bus.fix*1000+","+bus.lat+","+bus.lon+","+destination+")":"move(0,0,0,true)";
        run(pending);
    }
    void release(){closed=true;stopLoading();destroy();}
}
