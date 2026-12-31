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
    private EditText entry;
    private Button map;
    private Journey shown;
    private boolean driver, requesting;
    private String code;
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
    private void home() {
        shown=null;
        requesting=false;
        title("Where’s my bus?");
        text("Two phones. One private trip.",19,INK,true);
        text("Start on the driver’s phone, then share the trip code privately with the waiting passenger.",16,INK,false);
        button("Driver   ·   Start a trip",GOLD,INK,v->setup(true));
        button("Passenger   ·   Follow a bus",BLUE,WHITE,v->setup(false));
        text("GPS + internet required",16,GREEN,true);
        text("No account or address needed. Use a different code for each trip. Tracking stops after two hours or when you tap Stop.",14,INK,false);
    }
    private void setup(boolean sharing) {
        driver=sharing;
        title(driver?"Share my bus":"Follow my bus");
        if (driver) {
            code=Trip.generate();
            text("Start while safely parked. Your phone will share its current GPS position and speed until you stop the trip, even with the screen locked.",16,INK,false);
            text("A private code will appear after you start. Anyone with it can read or send locations for this trip.",15,INK,true);
        } else {
            text("Enter the driver’s trip code",17,INK,true);
            entry=new EditText(this);
            entry.setHint("Paste private trip code");
            entry.setSingleLine(true);
            entry.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
            entry.setTextColor(INK);
            entry.setHintTextColor(0xff62718a);
            background(entry,WHITE);
            add(entry,12);
            text("Stand at your boarding stop. Your first GPS fix pins it on this phone only. You’ll receive alerts when the bus is within 1 km and 150 m, even with the app in the background.",15,INK,false);
        }
        text("GPS messages are encrypted before passing through EMQX’s public test broker. The broker sees network metadata. Service may be interrupted.",14,INK,false);
        button(driver?"Start sharing GPS":"Pin my stop & notify me",GOLD,INK,v->begin());
        button("Back",WHITE,BLUE,v->home());
    }
    private boolean allowed(String name) {return checkSelfPermission(name)==PackageManager.PERMISSION_GRANTED;}
    private void notice(String msg) {Toast.makeText(this,msg,Toast.LENGTH_LONG).show();}
    private void begin() {
        if (requesting || Journey.active!=null) return;
        if (!driver) {
            code=Trip.normalize(entry.getText().toString());
            if (!Trip.valid(code)) {entry.setError("Enter the full 24-character trip code");return;}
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
        Intent i=new Intent(this,Journey.class).putExtra("driver",driver).putExtra("code",code);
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
        if (trip.driver) {
            text("PRIVATE TRIP CODE",13,BLUE,true);
            TextView key=text(trip.code.replaceAll("(.{4})(?!$)", "$1 "),18,INK,true);
            key.setTypeface(Typeface.MONOSPACE,Typeface.BOLD);
            key.setTextIsSelectable(true);
            button("Share trip code privately",GOLD,INK,v->{
                Intent send=new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT,trip.code);
                startActivity(Intent.createChooser(send,"Send to your passenger"));
            });
        }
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
                if (trip.driver) coordinates.setText("Only share your code with trusted passengers. Keep mobile data and location on.");
                else if (fresh) coordinates.setText(String.format(Locale.US,"%s  ·  %d s ago\nBus GPS   %.5f, %.5f   ±%.0f m",
                    bus.speed<0?"Speed unknown":bus.speed==0?"Stopped":Math.round(bus.speed*3.6)+" km/h",
                    Math.max(0,(System.currentTimeMillis()-bus.time)/1000),bus.lat,bus.lon,bus.accuracy));
                else coordinates.setText("Check the code and ask the driver to keep sharing. No recent bus position.");
            }
            handler.postDelayed(this,1000);
        }
    };
    @Override protected void onResume() {super.onResume();handler.post(refresh);}
    @Override protected void onPause() {handler.removeCallbacks(refresh);super.onPause();}
}
