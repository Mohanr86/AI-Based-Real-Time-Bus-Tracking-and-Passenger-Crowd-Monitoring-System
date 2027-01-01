package org.smartbus.chennai.lite;

import android.app.*;
import android.content.*;
import android.location.*;
import android.os.*;
import java.io.IOException;
import java.util.Locale;

public class Journey extends Service implements LocationListener {
    static Journey active;
    static final String ALERTS = "arrival-v1", TRACK = "tracking-v1";
    static final long LIMIT = 2 * 60 * 60 * 1000L;
    Trip room;
    boolean driver;
    volatile String link = "Connecting…";
    volatile Location local;
    volatile Trip.Fix remote;
    volatile boolean stopped;
    volatile Relay channel;
    private Thread thread;
    private PowerManager.WakeLock wake;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final Trip.Alerts alerts = new Trip.Alerts();
    private final float[] metres = new float[1];
    private volatile long lastPublish;
    private String lastStatus = "";
    private boolean warned;

    static void channels(Context context) {
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationManager n = context.getSystemService(NotificationManager.class);
            n.createNotificationChannel(new NotificationChannel(TRACK,"Active trip",NotificationManager.IMPORTANCE_LOW));
            n.createNotificationChannel(new NotificationChannel(ALERTS,"Bus approaching",NotificationManager.IMPORTANCE_HIGH));
        }
    }

    private Notification make(String title, String message, boolean alert) {
        int flags = PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE;
        PendingIntent open = PendingIntent.getActivity(this,0,new Intent(this,MainActivity.class),flags);
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ?
            new Notification.Builder(this,alert ? ALERTS : TRACK) : new Notification.Builder(this);
        b.setSmallIcon(android.R.drawable.ic_menu_mylocation).setContentTitle(title)
            .setContentText(message).setContentIntent(open).setOngoing(!alert)
            .setVisibility(Notification.VISIBILITY_PRIVATE).setAutoCancel(alert)
            .setOnlyAlertOnce(!alert).setShowWhen(alert);
        if (alert) {
            b.setCategory(Notification.CATEGORY_EVENT);
            if (Build.VERSION.SDK_INT < 26) b.setPriority(Notification.PRIORITY_HIGH).setDefaults(Notification.DEFAULT_ALL);
        } else {
            PendingIntent stop = PendingIntent.getService(this,1,new Intent(this,Journey.class).setAction("STOP"),flags);
            b.addAction(android.R.drawable.ic_delete,"Stop trip",stop);
        }
        return b.build();
    }

    @Override public int onStartCommand(Intent intent, int flags, int id) {
        if (intent == null || "STOP".equals(intent.getAction())) {
            stopSelf();
            return START_NOT_STICKY;
        }
        if (active != null) return START_NOT_STICKY;

        driver = intent.getBooleanExtra("driver",false);
        try {
            room=driver ? Trip.create(intent.getStringExtra("number"),intent.getStringArrayExtra("stops"),intent.getDoubleArrayExtra("pins")) :
                Trip.read(intent.getByteArrayExtra("listing"),System.currentTimeMillis());
            if(driver)room.configure(intent.getStringExtra("code"),intent.getIntExtra("shift",0),intent.getIntExtra("kind",3));
        } catch(Exception invalid) {room=null;}
        if(room==null){stopSelf();return START_NOT_STICKY;}
        channels(this);
        startForeground(10, make("SmartBus", "Starting GPS…", false));
        active = this;
        getSystemService(NotificationManager.class).cancel(11);
        wake = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"SmartBus:Trip");
        wake.acquire(LIMIT);
        main.postDelayed(() -> stopSelf(), LIMIT);
        LocationManager gps = getSystemService(LocationManager.class);
        try {
            gps.requestLocationUpdates(LocationManager.GPS_PROVIDER,3000,0,this);
        } catch (RuntimeException e) { stopSelf(); return START_NOT_STICKY; }
        thread = new Thread(this::runRelay, "trip-transport");
        thread.start();
        main.post(ticker);
        return START_NOT_STICKY;
    }

    @Override public void onLocationChanged(Location point) {
        if (stopped || !point.hasAccuracy() || point.getAccuracy()>80 ||
            SystemClock.elapsedRealtimeNanos()-point.getElapsedRealtimeNanos()>30000000000L) return;
        // Passenger pins the first accurate position. It is never sent.
        if (driver || local == null) local = new Location(point);
    }
    @Override public void onProviderEnabled(String name) {}
    @Override public void onProviderDisabled(String name) { if (driver) local = null; }
    @Override public void onStatusChanged(String name, int status, Bundle extras) {}

    private void runRelay() {
        try {

            int retry = 2;
            while (!stopped) {
                try (Relay relay = new Relay(room.topic)) {
                    channel = relay;
                    if (stopped) return;
                    link = "Connecting…";
                    relay.open(Relay.HOST,8883,!driver);
                    link = "Connected";
                    retry = 2;
                    long previous = 0, listed = 0;
                    while (!stopped) {
                        Location fix = local;
                        if (driver && fix != null && fix.getTime()!=previous &&
                            System.currentTimeMillis()-fix.getTime()<30000 && !stopped) {
                            relay.publish(room.encode(fix.getTime(),fix.getLatitude(),fix.getLongitude(),
                                fix.hasSpeed()?fix.getSpeed():-1,fix.getAccuracy()));
                            previous = fix.getTime();
                            lastPublish = previous;
                        }
                        long now = System.currentTimeMillis();
                        if (driver && fix!=null && now-lastPublish<20000 && now-listed>=5000 && !stopped) {
                            relay.publish(Trip.DIRECTORY, room.advertise(now,fix.getLatitude(),fix.getLongitude()));
                            listed=now;
                        }
                        byte[] packet = relay.poll();
                        if (!driver && packet!=null) {
                            Trip.Fix accepted = room.decode(packet,System.currentTimeMillis());
                            if (accepted!=null) remote=accepted;
                        }
                    }
                } catch (IOException e) {
                    link = "Offline · retrying";
                    if (!stopped) Thread.sleep(retry*1000L);
                    retry = Math.min(30,retry*2);
                }
            }
        } catch (InterruptedException end) {
            Thread.currentThread().interrupt();
        } catch (Exception error) {
            main.post(()->stopSelf());
        }
    }

    boolean fresh(Trip.Fix fix) {
        return fix!=null && System.currentTimeMillis()-fix.time<=45000 && "Connected".equals(link);
    }
    float distance(Trip.Fix fix) {
        Location p = local;
        Location.distanceBetween(p.getLatitude(), p.getLongitude(), fix.lat, fix.lon, metres);
        return metres[0];
    }
    String status() {
        if (!"Connected".equals(link)) return link;
        if (local==null) return "Waiting for GPS · try outdoors";
        if (driver) return System.currentTimeMillis()-lastPublish<45000 ? "GPS sharing active" : "Waiting for fresh GPS";
        Trip.Fix fix = remote;
        if (!fresh(fix)) return fix==null ? "Waiting for driver’s GPS" : "Signal lost · waiting for GPS";
        float d = distance(fix);
        return d>=1000 ? String.format(Locale.US,"%.2f km away",d/1000) : Math.round(d)+" m away";
    }
    private final Runnable ticker = new Runnable() {
        public void run() {
            if (stopped) return;
            NotificationManager n = getSystemService(NotificationManager.class);
            String state = status();
            if (!state.equals(lastStatus)) {
                n.notify(10,make(driver?"SmartBus · Sharing publicly":"SmartBus · Watching bus",state,false));
                lastStatus=state;
            }
            Trip.Fix fix = remote;
            if (!driver && local!=null && fresh(fix)) {
                boolean blocked=fix.blockedUntil>System.currentTimeMillis();
                if(blocked!=warned){
                    n.notify(12,make(room.number,blocked?"Driver reports a route obstruction":"Driver alert cleared",true));
                    warned=blocked;
                }
                float d = distance(fix);
                int event = alerts.update(d);
                if (event!=0) n.notify(11,make(event==1?"Get ready · Bus within 1 km":"Bus nearby · Within 150 m",
                    "About "+Math.round(d)+" m from your boarding point",true));
            }
            main.postDelayed(this,2000);
        }
    };
    @Override public IBinder onBind(Intent i) { return null; }
    @Override public void onDestroy() {
        stopped=true;
        if (active==this) active=null;
        main.removeCallbacksAndMessages(null);
        getSystemService(LocationManager.class).removeUpdates(this);
        if (thread!=null) thread.interrupt();
        Relay r = channel;
        if (r!=null) new Thread(()->{try{r.close();}catch(IOException ignored){}}).start();
        if (wake!=null && wake.isHeld()) wake.release();
        stopForeground(STOP_FOREGROUND_REMOVE);
        super.onDestroy();
    }
}
