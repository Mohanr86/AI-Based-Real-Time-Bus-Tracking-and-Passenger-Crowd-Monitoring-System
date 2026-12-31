package org.smartbus.chennai.lite;

import android.Manifest;
import android.app.*;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.location.*;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.text.InputType;
import android.view.*;
import android.widget.*;
import java.util.Locale;

public final class MainActivity extends Activity {
    private static final int NAVY=0xff112e71, BLUE=0xff175bd1, GOLD=0xffffcb49, INK=0xff142e55,
        LIGHT=0xffeff4fb, GREEN=0xff007462, WHITE=Color.WHITE;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private LinearLayout body;
    private TextView state, detail, coordinates;
    private EditText number,from,via,to;
    private LinearLayout results;
    private TextView feedback;
    private String[] query;
    private Discovery scan;
    private static final class Listing {
        final Trip trip;
        final byte[] raw;
        Listing(Trip t,byte[] raw) {this.trip=t;this.raw=raw;}
    }
    private Listing selected;
    private final java.util.Map<String,Listing> listings=new java.util.LinkedHashMap<>();
    private Button map;
    private Journey shown;
    private boolean driver, requesting;

    private int dp(int n) { return Math.round(n*getResources().getDisplayMetrics().density); }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        Journey.channels(this);
        getWindow().setStatusBarColor(NAVY);
        getWindow().setNavigationBarColor(NAVY);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setFitsSystemWindows(true);
        root.setBackgroundColor(NAVY);
        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(LIGHT);
        scroll.setFillViewport(true);
        body = new LinearLayout(this);
        body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(dp(20),dp(18),dp(20),dp(36));
        scroll.addView(body);
        root.addView(scroll,new LinearLayout.LayoutParams(-1,-1));
        setContentView(root);
        home();
    }

    private void add(View v, int gap) {
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1,-2);
        p.topMargin=dp(gap);
        body.addView(v,p);
    }
    private void background(View view, int color) {
        GradientDrawable shape=new GradientDrawable();
        shape.setColor(color);
        shape.setCornerRadius(dp(16));
        view.setBackground(shape);
        view.setPadding(dp(16),dp(14),dp(16),dp(14));
    }
    private TextView text(String s,int size,int color,boolean bold) {
        TextView t=new TextView(this);
        t.setTextSize(size);
        t.setTextColor(color);
        t.setText(s);
        t.setLineSpacing(dp(2),1);
        if (bold) t.setTypeface(Typeface.DEFAULT_BOLD);
        add(t,10);
        return t;
    }
    private Button button(String label,int bg,int ink,View.OnClickListener action) {
        Button b=new Button(this);
        b.setAllCaps(false);
        b.setText(label);
        b.setTextSize(16);
        b.setTextColor(ink);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        background(b,bg);
        b.setOnClickListener(action);
        add(b,14);
        return b;
    }
    private void title(String heading) {
        body.removeAllViews();
        text("SmartBus   /   LIVE TRIP",15,BLUE,true);
        TextView hero=text(heading,26,WHITE,true);
        background(hero,NAVY);
    }
    private EditText field(String hint) {
        EditText input=new EditText(this);
        input.setHint(hint);
        input.setContentDescription(hint);
        input.setSingleLine(true);
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_WORDS);
        input.setTextSize(16);
        input.setTextColor(INK);
        input.setHintTextColor(0xff546985);
        background(input,WHITE);
        add(input,8);
        return input;
    }
    private void home() {
        shown=null;
        requesting=false;
        driver=false;
        title("Where’s my bus?");
        button("Driver   ·   Start a trip",BLUE,WHITE,v->driverSetup());
        text("Bus number or two stops",17,INK,true);
        number=field("Bus number");
        from=field("From stop");
        to=field("To stop");
        button("Find buses",GOLD,INK,v->search());
        button("Swap stops",WHITE,BLUE,v->{
            String value=from.getText().toString();
            from.setText(to.getText()); to.setText(value);
        });
        text("Search participating drivers in service now. Routes are self-reported. Check the bus before boarding.",14,INK,false);
    }
    private void driverSetup() {
        driver=true;
        title("Start a public trip");
        number=field("Bus number");
        from=field("From stop");
        via=field("Via stops, comma separated (optional)");
        to=field("To stop");
        text("Public GPS sharing",17,INK,true);
        text("Anyone can see your route, exact position and speed via EMQX’s public test relay, even when this phone is locked. Share only on duty with permission. Stop at the end of the route. Two-hour limit.",14,INK,false);
        button("Share GPS publicly",GOLD,INK,v->begin());
        button("Back",WHITE,BLUE,v->home());
    }
    private void search() {
        String bus=number.getText().toString().trim(), a=from.getText().toString().trim(), b=to.getText().toString().trim();
        if (bus.isEmpty() && (a.isEmpty() || b.isEmpty())) {
            notice("Enter a bus number or both stops"); return;
        }
        getSystemService(android.view.inputmethod.InputMethodManager.class).hideSoftInputFromWindow(number.getWindowToken(),0);
        query=new String[]{bus,a,b};
        title(bus.isEmpty()?a+" → "+b:"Bus "+bus);
        button("Change search",WHITE,BLUE,v->{closeSearch();home();});
        text("Live buses   ·   Driver-reported",17,INK,true);
        feedback=text("Looking for active trips…",14,GREEN,false);
        results=new LinearLayout(this);
        results.setOrientation(LinearLayout.VERTICAL);
        add(results,8);
        openSearch();
    }
    private void openSearch() {
        if (query==null || scan!=null) return;
        listings.clear();
        results.removeAllViews();
        scan=new Discovery();
        scan.start();
    }
    private void closeSearch() {
        query=null;
        pauseSearch();
    }
    private void pauseSearch() {
        Discovery current=scan;
        scan=null;
        if(current!=null) current.cancel();
    }
    private final class Discovery extends Thread {
        volatile boolean cancelled;
        volatile Relay relay;
        volatile String status="Connecting…";
        void cancel() {
            cancelled=true;
            interrupt();
            Relay current=relay;
            if(current!=null) new Thread(()->{try{current.close();}catch(java.io.IOException ignored){}}).start();
        }
        @Override public void run() {
            while(!cancelled) {
                try(Relay r=new Relay(Trip.DIRECTORY)) {
                    relay=r;
                    if(cancelled) return;
                    r.open(Relay.HOST,8883,true);
                    status="Listening · No matching live buses yet";
                    while(!cancelled) {
                        byte[] data=r.poll();
                        if(data==null) continue;
                        Trip t=Trip.read(data,System.currentTimeMillis());
                        if(t!=null) handler.post(()->{
                            if(scan!=this || query==null || !t.matches(query[0],query[1],query[2])) return;
                            Listing old=listings.get(t.topic);
                            if(old!=null && old.trip.announced>=t.announced) return;
                            if(old==null && listings.size()>=100) return;
                            listings.put(t.topic,new Listing(t,data));
                            if(old==null) showResults();
                        });
                    }
                } catch(java.io.IOException offline) {
                    status="Connection lost · Retrying";
                    try {Thread.sleep(4000);} catch(InterruptedException end){return;}
                }
            }
        }
    }
    private void showResults() {
        results.removeAllViews();
        for(Listing entry:listings.values()) {
            Trip t=entry.trip;
            Button select=new Button(this);
            select.setText(t.number+"   ·   Live   ·   "+t.shortId()+"\n"+t.route()+"\nTrack bus →");
            select.setGravity(Gravity.START);
            select.setAllCaps(false);
            select.setTextColor(INK);
            select.setTextSize(16);
            background(select,WHITE);
            select.setOnClickListener(v->{
                Listing current=listings.get(t.topic);
                if(current==null || System.currentTimeMillis()-current.trip.announced>25000) {
                    notice("Trip no longer live"); return;
                }
                selected=current;
                closeSearch();
                title("Follow "+t.number);
                text(t.route(),18,INK,true);
                text("Vehicle "+t.shortId()+" · Check this label on the driver’s screen if several buses share a number.",14,INK,false);
                text("Stand at your boarding stop. Your first GPS fix pins the alert point on this phone. Receive notifications within 1 km and 150 m, including in the background.",16,INK,false);
                button("Pin my stop & notify me",GOLD,INK,w->begin());
                button("Back to results",WHITE,BLUE,w->search());
            });
            LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);
            p.topMargin=dp(10);
            results.addView(select,p);
        }
    }
    private boolean allowed(String name) {return checkSelfPermission(name)==PackageManager.PERMISSION_GRANTED;}
    private void notice(String msg) {Toast.makeText(this,msg,Toast.LENGTH_LONG).show();}
    private void begin() {
        if (requesting || Journey.active!=null) return;
        Intent i=new Intent(this,Journey.class).putExtra("driver",driver);
        if(driver) {
            try {
                String line=Trip.label(number.getText().toString(),16);
                String[] stops=Trip.parseStops(from.getText().toString(),via.getText().toString(),to.getText().toString());
                i.putExtra("number",line).putExtra("stops",stops);
            } catch(IllegalArgumentException bad) {notice("Enter a bus number and 2–16 valid stops in order");return;}
        } else {
            if (System.currentTimeMillis()-selected.trip.announced>25000) {
                notice("Refresh the trip before following");search();return;
            }
            i.putExtra("listing",selected.raw);
        }
        if (!allowed(Manifest.permission.ACCESS_FINE_LOCATION)) {
            requestPermissions(new String[]{Manifest.permission.ACCESS_COARSE_LOCATION,Manifest.permission.ACCESS_FINE_LOCATION},1);
            return;
        }
        if (Build.VERSION.SDK_INT>=33 && !allowed(Manifest.permission.POST_NOTIFICATIONS)) {
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},2);
            return;
        }
        NotificationManager n=getSystemService(NotificationManager.class);
        if (!n.areNotificationsEnabled() || (!driver && Build.VERSION.SDK_INT>=26 &&
                n.getNotificationChannel(Journey.ALERTS).getImportance()==NotificationManager.IMPORTANCE_NONE)) {
            permissionsHelp();
            return;
        }
        if (!getSystemService(LocationManager.class).isProviderEnabled(LocationManager.GPS_PROVIDER)) {
            notice("Switch on device location, then start again.");
            startActivity(new Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS));
            return;
        }
        requesting=true;

        try {
            if (Build.VERSION.SDK_INT>=26) startForegroundService(i);
            else startService(i);
        } catch (RuntimeException e) {requesting=false;notice("Unable to start. Check permissions and try again.");}
    }
    private void permissionsHelp() {
        new AlertDialog.Builder(this).setTitle("Permissions needed")
            .setMessage("Enable precise location while using the app and allow notifications for SmartBus.")
            .setPositiveButton("Settings",(dialog,which)->startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:"+getPackageName()))))
            .setNegativeButton("Cancel",null).show();
    }
    @Override public void onRequestPermissionsResult(int id,String[] permissions,int[] results) {
        super.onRequestPermissionsResult(id,permissions,results);
        if ((id==1 && allowed(Manifest.permission.ACCESS_FINE_LOCATION)) ||
            (id==2 && allowed(Manifest.permission.POST_NOTIFICATIONS))) begin();
        else permissionsHelp();
    }

    private void tracking(Journey trip) {
        shown=trip;
        title(trip.driver?"Driver  /  On duty":"My boarding stop");
        state=text("",22,GREEN,true);
        background(state,WHITE);
        text(trip.room.number+"   ·   Vehicle "+trip.room.shortId(),18,INK,true);
        text(trip.room.route(),16,INK,false);
        detail=text("",16,INK,false);
        coordinates=text("",14,INK,false);
        if (!trip.driver) {
            map=button("View bus on map",BLUE,WHITE,v->{
                Trip.Fix f=trip.remote;
                if (!trip.fresh(f)) return;
                String point=f.lat+","+f.lon;
                try {startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse("geo:"+point+"?q="+point+"(Bus)")));}
                catch (ActivityNotFoundException e) {notice("No map app installed");}
            });
            text("Alerts once at 1 km and 150 m. Distance is in a straight line. Tap the map button to send this fix to your chosen maps app.",14,INK,false);
        }
        button(trip.driver?"Stop sharing":"Stop following",0xffffe4e4,0xff982532,
            v->stopService(new Intent(this,Journey.class)));
        text("Stay safe. Only operate your phone while stationary.",13,INK,false);
    }
    private final Runnable refresh=new Runnable() {
        public void run() {
            if(scan!=null) {
                if(listings.values().removeIf(v->System.currentTimeMillis()-v.trip.announced>25000)) showResults();
                feedback.setText(listings.isEmpty()?scan.status:listings.size()+" matching · Select a bus below");
            }
            Journey trip=Journey.active;
            if (trip!=shown) {
                if (trip==null) home(); else tracking(trip);
            }
            if (trip!=null) {
                state.setText(trip.status());
                Location local=trip.local;
                Trip.Fix bus=trip.remote;
                boolean fresh=trip.fresh(bus);
                if (!trip.driver) map.setEnabled(fresh);
                String accuracy=local==null?"Finding GPS outdoors…":String.format(Locale.US,"%s · ±%.0f m",trip.driver?"Phone GPS":"Stop pinned",local.getAccuracy());
                detail.setText(trip.link+"  ·  "+accuracy);
                if (trip.driver) coordinates.setText("Your GPS is public while sharing. Stop sharing when off duty.");
                else if (fresh) coordinates.setText(String.format(Locale.US,"%s  ·  %d s ago\nBus GPS   %.5f, %.5f   ±%.0f m",
                    bus.speed<0?"Speed unknown":bus.speed==0?"Stopped":Math.round(bus.speed*3.6)+" km/h",
                    Math.max(0,(System.currentTimeMillis()-bus.time)/1000),bus.lat,bus.lon,bus.accuracy));
                else coordinates.setText("No recent bus position. If the trip ended, stop following and search again.");
            }
            handler.postDelayed(this,1000);
        }
    };
    @Override protected void onResume() {super.onResume();openSearch();handler.post(refresh);}
    @Override protected void onPause() {pauseSearch();handler.removeCallbacks(refresh);super.onPause();}
}
