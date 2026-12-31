package org.smartbus.chennai.lite;

import android.app.*;
import android.content.*;
import android.os.*;
import android.util.JsonReader;
import java.io.*;
import java.net.*;
import java.util.concurrent.*;
import org.json.*;

public final class MtcWatch extends Service {
    private static final int STATUS=731, ALERT=732;
    private static final long LIMIT=90*60*1000L;
    private final Handler main=new Handler(Looper.getMainLooper());
    private final ScheduledExecutorService worker=Executors.newSingleThreadScheduledExecutor();
    private ScheduledFuture<?> job;
    private PowerManager.WakeLock wake;
    private String label;
    private int generation;
    private long deadline;
    private NotificationManager manager;

    private Notification message(String title,String text,boolean alert){
        int flags=PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT;
        Notification.Builder b=Build.VERSION.SDK_INT>=26?
            new Notification.Builder(this,alert?Journey.ALERTS:Journey.TRACK):new Notification.Builder(this);
        b.setSmallIcon(android.R.drawable.ic_dialog_map).setContentTitle(title).setContentText(text)
            .setStyle(new Notification.BigTextStyle().bigText(text)).setOngoing(!alert).setOnlyAlertOnce(!alert)
            .setAutoCancel(alert).setVisibility(Notification.VISIBILITY_PRIVATE)
            .setContentIntent(PendingIntent.getActivity(this,731,new Intent(this,MainActivity.class),flags));
        if(!alert)b.addAction(android.R.drawable.ic_delete,"Stop alert",PendingIntent.getService(
            this,731,new Intent(this,MtcWatch.class).setAction("STOP"),flags));
        else if(Build.VERSION.SDK_INT<26)b.setPriority(Notification.PRIORITY_HIGH).setDefaults(Notification.DEFAULT_ALL);
        return b.build();
    }

    @Override public int onStartCommand(Intent intent,int flags,int id){
        if(intent==null || "STOP".equals(intent.getAction())){
            end();
            return START_NOT_STICKY;
        }
        Journey.channels(this);
        manager=getSystemService(NotificationManager.class);
        label=intent.getStringExtra("label");
        deadline=SystemClock.elapsedRealtime()+LIMIT;
        try {
            startForeground(STATUS,message(label,"Checking live arrivals…",false));
        } catch(RuntimeException unavailable){
            manager.notify(ALERT,message("MTC alert unavailable","Android could not start background tracking.",true));
            end();
            return START_NOT_STICKY;
        }
        if(job!=null)job.cancel(true);
        main.removeCallbacksAndMessages(null);
        if(wake==null)wake=getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"SmartBus:MtcWatch");
        if(wake.isHeld())wake.release();
        wake.acquire(LIMIT);
        int token=++generation;
        main.postDelayed(()->finishWatch("Watch expired","No arrival confirmed within 90 minutes."),LIMIT);
        job=worker.scheduleWithFixedDelay(new Runnable(){
            int index=-1;
            public void run(){
                try{
                    String code=intent.getStringExtra("code");
                    if(index<0)index=resolve(code,intent);
                    if(index<0){
                        post(token,()->finishWatch("Stop unavailable","Recheck your MTC route and direction."));
                        return;
                    }
                    JSONObject data=fetch();
                    long seconds=MtcArrival.earliest(data,code,index,System.currentTimeMillis()/1000);
                    post(token,()->update(seconds));
                }catch(Exception unavailable){
                    post(token,()->manager.notify(STATUS,message(label,"Live data unavailable · retrying",false)));
                }
            }
        },0,30,TimeUnit.SECONDS);
        return START_NOT_STICKY;
    }

    private void post(int token,Runnable action){
        main.post(()->{if(token==generation && SystemClock.elapsedRealtime()<deadline)action.run();});
    }

    private void update(long seconds){
        String estimate=seconds<60?"Due now":"About "+((seconds+59)/60)+" min away";
        if(seconds<=MtcArrival.NEAR){
            finishWatch("MTC bus nearby",estimate+" · Check the live map.");
        }else{
            String text=seconds==MtcArrival.NONE?"Waiting for a live prediction":estimate;
            manager.notify(STATUS,message(label,text+" · Reclaim Chennai",false));
        }
    }

    private void finishWatch(String title,String text){
        manager.notify(ALERT,message(title,label+" · "+text,true));
        end();
    }

    private static Reader open(String path) throws IOException {
        HttpURLConnection c=(HttpURLConnection)new URL("https://maps.reclaim.city/mapsv2/"+path).openConnection();
        c.setConnectTimeout(12000);
        c.setReadTimeout(20000);
        c.setInstanceFollowRedirects(false);
        c.setRequestProperty("User-Agent","SmartBusLive/5.1 (org.smartbus.chennai.lite)");
        if(c.getResponseCode()!=200){c.disconnect();throw new IOException("Map unavailable");}
        return new BufferedReader(new InputStreamReader(c.getInputStream(),"UTF-8"));
    }

    // Resolve against the provider's current stop order, which can change after APK release.
    private static int resolve(String code,Intent selection) throws Exception {
        try(JsonReader r=new JsonReader(open("data/route_stops.json"))){
            r.beginObject();
            while(r.hasNext()){
                if(!code.equals(r.nextName())){r.skipValue();continue;}
                r.beginObject();
                while(r.hasNext()){
                    if(!"d".equals(r.nextName())){r.skipValue();continue;}
                    r.beginArray();
                    if(!r.hasNext())return -1;
                    r.beginObject();
                    while(r.hasNext()){
                        if(!"s".equals(r.nextName())){r.skipValue();continue;}
                        r.beginArray();
                        int match=-1;
                        for(int i=0;r.hasNext();i++){
                            r.beginArray();
                            r.skipValue();
                            String name=r.nextString();
                            double lat=r.nextDouble(), lon=r.nextDouble();
                            while(r.hasNext())r.skipValue();
                            r.endArray();
                            if(Chennai.key(name).equals(selection.getStringExtra("key")) &&
                                DistanceCalculator.distance(lat,lon,selection.getDoubleExtra("lat",0),
                                    selection.getDoubleExtra("lon",0))<70){
                                if(i==selection.getIntExtra("index",-1))return i;
                                match=i;
                            }
                        }
                        return match;
                    }
                    return -1;
                }
                return -1;
            }
            return -1;
        }
    }

    private static JSONObject fetch() throws Exception {
        try(Reader r=open("live/vehicles.json?t="+System.currentTimeMillis()/10000)){
            StringBuilder data=new StringBuilder();
            char[] buf=new char[8192];
            for(int count;(count=r.read(buf))!=-1;){
                if(data.length()>6000000)throw new IOException("Unexpected feed size");
                data.append(buf,0,count);
            }
            return new JSONObject(data.toString());
        }
    }

    private void end(){
        generation++;
        if(job!=null)job.cancel(true);
        main.removeCallbacksAndMessages(null);
        stopForeground(STOP_FOREGROUND_REMOVE);
        stopSelf();
    }
    @Override public void onTimeout(int id,int type){end();}
    @Override public void onDestroy(){
        generation++;
        main.removeCallbacksAndMessages(null);
        worker.shutdownNow();
        if(wake!=null && wake.isHeld())wake.release();
        super.onDestroy();
    }
    @Override public IBinder onBind(Intent intent){return null;}
}
