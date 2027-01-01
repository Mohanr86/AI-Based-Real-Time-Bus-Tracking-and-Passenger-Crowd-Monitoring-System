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
    static MtcWatch active;
    String label,vehicle;
    Timeline timeline;
    String status;
    boolean fresh;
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
        if(vehicle!=null){
            android.net.Uri uri=android.net.Uri.parse("https://maps.reclaim.city/mapsv2/").buildUpon()
                .appendQueryParameter("bus",vehicle).build();
            PendingIntent map=PendingIntent.getActivity(this,732,new Intent(this,MtcMapActivity.class).setData(uri),flags);
            if(!alert){
                b.setContentIntent(PendingIntent.getActivity(this,733,new Intent(this,TimelineActivity.class),flags));
                b.addAction(android.R.drawable.ic_dialog_map,"Live map",map);
            }else b.setContentIntent(map);
        }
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
        vehicle=intent.getStringExtra("vehicle");
        active=vehicle==null?null:this;
        timeline=null;
        fresh=false;
        status="Loading route…";
        deadline=vehicle==null?SystemClock.elapsedRealtime()+LIMIT:Long.MAX_VALUE;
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
        if(vehicle==null)wake.acquire(LIMIT);else wake.acquire();
        int token=++generation;
        final String target=vehicle;
        if(target==null)main.postDelayed(()->finishWatch("Watch expired","90-minute tracking period ended."),LIMIT);
        job=worker.scheduleWithFixedDelay(new Runnable(){
            int index=-1;
            java.util.List<Chennai.Stop> stops;
            boolean alerted;
            long lastFix;
            public void run(){
                try{
                    String code=intent.getStringExtra("code");
                    if(stops==null){
                        stops=loadStops(code);
                        index=resolve(stops,intent);
                        if(target!=null && index>=0)post(token,()->timeline=new Timeline(stops,index));
                    }
                    if(index<0){
                        post(token,()->finishWatch("Stop unavailable","Recheck your MTC route and direction."));
                        return;
                    }
                    if(target!=null){
                        JSONObject feed=fetch();
                        long now=System.currentTimeMillis()/1000;
                        for(MtcBus bus:MtcBus.list(feed,code,now)){
                            if(!target.equals(bus.id) || bus.fix<lastFix)continue;
                            lastFix=bus.fix;
                            Long arrival=bus.times.get(index);
                            String details=bus.next(stops,now)+"\n"+bus.position(stops)+" · GPS "+MtcBus.clock(bus.fix)+
                                String.format(java.util.Locale.ROOT,"\n%.5f, %.5f",bus.lat,bus.lon);
                            if(index>=0)details+="\n"+stops.get(index).name+" · "+
                                (arrival==null?"ETA unavailable":MtcBus.clock(arrival).substring(0,5));
                            String body=details;
                            boolean ring=!alerted && arrival!=null && arrival-now<=MtcArrival.NEAR;
                            alerted|=ring;
                            post(token,()->{
                                timeline.accept(bus);
                                fresh=true;
                                status=body;
                                if(timeline.reached){
                                    finishWatch("Destination reached","The bus reached "+stops.get(index).name);
                                    return;
                                }
                                manager.notify(STATUS,message(label,body,false));
                                if(ring)manager.notify(ALERT,message("MTC bus nearby",label+" · Within 5 min of "+stops.get(index).name,true));
                            });
                            return;
                        }
                        post(token,()->unavailable("No fresh GPS for this bus on this route · retrying"));
                        return;
                    }
                    JSONObject data=fetch();
                    long seconds=MtcArrival.earliest(data,code,index,System.currentTimeMillis()/1000);
                    post(token,()->update(seconds));
                }catch(Exception unavailable){
                    post(token,()->unavailable("Live data unavailable · retrying"));
                }
            }
        },0,30,TimeUnit.SECONDS);
        return START_NOT_STICKY;
    }

    private void unavailable(String text){
        fresh=false;
        status=text;
        manager.notify(STATUS,message(label,text,false));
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
        c.setRequestProperty("User-Agent","SmartBusLive/5.4 (org.smartbus.chennai.lite)");
        if(c.getResponseCode()!=200){c.disconnect();throw new IOException("Map unavailable");}
        return new BufferedReader(new InputStreamReader(c.getInputStream(),"UTF-8"));
    }

    // Resolve against the provider's current stop order, which can change after APK release.
    private static int resolve(java.util.List<Chennai.Stop> stops,Intent selection){
        int match=-1;
        for(int i=0;i<stops.size();i++){
            Chennai.Stop stop=stops.get(i);
            if(stop.key.equals(selection.getStringExtra("key")) &&
                DistanceCalculator.distance(stop.lat,stop.lon,selection.getDoubleExtra("lat",0),
                    selection.getDoubleExtra("lon",0))<70){
                if(i==selection.getIntExtra("index",-1))return i;
                match=i;
            }
        }
        return match;
    }

    static java.util.List<Chennai.Stop> loadStops(String code) throws Exception {
        java.util.List<Chennai.Stop> stops=new java.util.ArrayList<>();
        try(JsonReader r=new JsonReader(open("data/route_stops.json"))){
            r.beginObject();
            while(r.hasNext()){
                if(!code.equals(r.nextName())){r.skipValue();continue;}
                r.beginObject();
                while(r.hasNext()){
                    if(!"d".equals(r.nextName())){r.skipValue();continue;}
                    r.beginArray();
                    if(!r.hasNext())return stops;
                    r.beginObject();
                    while(r.hasNext()){
                        if(!"s".equals(r.nextName())){r.skipValue();continue;}
                        r.beginArray();
                        for(int i=0;r.hasNext();i++){
                            r.beginArray();
                            r.skipValue();
                            String name=r.nextString();
                            double lat=r.nextDouble(), lon=r.nextDouble();
                            while(r.hasNext())r.skipValue();
                            r.endArray();
                            stops.add(new Chennai.Stop(new String[]{"","",name,Double.toString(lat),Double.toString(lon)}));
                        }
                        return stops;
                    }
                    return stops;
                }
                return stops;
            }
            return stops;
        }
    }

    static JSONObject fetch() throws Exception {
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
        if(active==this)active=null;
        generation++;
        if(job!=null)job.cancel(true);
        main.removeCallbacksAndMessages(null);
        stopForeground(STOP_FOREGROUND_REMOVE);
        stopSelf();
    }
    @Override public void onTimeout(int id,int type){finishWatch("Tracking paused","Android background time limit reached. Open SmartBus to resume.");}
    @Override public void onDestroy(){
        if(active==this)active=null;
        generation++;
        main.removeCallbacksAndMessages(null);
        worker.shutdownNow();
        if(wake!=null && wake.isHeld())wake.release();
        super.onDestroy();
    }
    @Override public IBinder onBind(Intent intent){return null;}
}
