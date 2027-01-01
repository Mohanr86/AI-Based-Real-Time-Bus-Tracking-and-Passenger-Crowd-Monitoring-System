package org.smartbus.chennai.lite;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.util.Base64;

final class Share {
    static final String VIEWER="https://rawcdn.githack.com/Mohanr86/AI-Based-Real-Time-Bus-Tracking-and-Passenger-Crowd-Monitoring-System/2cca43e9dd6682fe163d5034c5d2ddccf95272e9/index.html";
    static void trip(Activity a,Trip t){
        String key=Base64.encodeToString(t.identity.getEncoded(),Base64.NO_WRAP);
        send(a,t.number+" · "+t.route(),VIEWER+"#bus="+Uri.encode(t.number)+"&key="+Uri.encode(key));
    }
    static void city(Activity a,String name,String key,String value){
        send(a,name,Uri.parse("https://maps.reclaim.city/mapsv2/").buildUpon().appendQueryParameter(key,value).build().toString());
    }
    private static void send(Activity a,String name,String url){
        Intent send=new Intent(Intent.ACTION_SEND).setType("text/plain")
            .putExtra(Intent.EXTRA_TEXT,"Follow "+name+" on the live map\n"+url);
        a.startActivity(Intent.createChooser(send,"Share live bus"));
    }
}
