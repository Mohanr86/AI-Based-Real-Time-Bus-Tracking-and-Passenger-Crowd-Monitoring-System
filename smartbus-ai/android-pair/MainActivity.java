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
    private RouteMap routeMap;
    private String routeNumber;
    private String[] names;
    private double[] pins;
    private Progress progress;
    private TextView etaStatus;
    private Button[] stopRows;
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
        screen++;cityBack=null;
        body.removeAllViews();
        if(routeMap!=null){routeMap.release();routeMap=null;}
        body.post(()->((ScrollView)body.getParent()).scrollTo(0,0));
        text("SmartBus   /   CHENNAI",15,BLUE,true);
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
        shown=null;fleet=false;backup=false;kind=3;serviceCode="";via=null;
        requesting=false;
        driver=false;
        title("Where’s my bus?");
        if(MtcWatch.active!=null)button("Live timeline",BLUE,WHITE,v->startActivity(new Intent(this,TimelineActivity.class)));
        text("Bus number, route code or stop",17,INK,true);
        number=field("Bus number");
        from=field("From stop");
        to=field("To stop");
        button("Search Chennai MTC",GOLD,INK,v->citySearch());
        button("Find buses · SmartBus drivers",BLUE,WHITE,v->search());
        button("Swap stops",WHITE,BLUE,v->{
            String value=from.getText().toString();
            from.setText(to.getText()); to.setText(value);
        });
        button("Driver   ·   Start a trip",WHITE,BLUE,v->driverSetup());
        button("Live fleet map · SmartBus",NAVY,WHITE,v->fleetView());
        button("Browse Chennai stops",WHITE,BLUE,v->browseStops());
        text("Enter one stop in From, or both stops for a direct route. MTC route codes begin with #.",14,INK,false);
        text("Choose a route and tap Arrival alert to watch your stop. MTC alerts need internet and live predictions.",14,INK,false);
        TextView source=text("MTC / CUMTA via https://reclaim.city · © OpenStreetMap contributors",14,INK,false);
        android.text.util.Linkify.addLinks(source,android.text.util.Linkify.WEB_URLS);
    }
    private Chennai city;
    private int screen;
    private Runnable cityBack;

    @Override public void onBackPressed(){
        if(cityBack!=null) cityBack.run();
        else super.onBackPressed();
    }

    private void browseStops(){
        int token=screen;
        new Thread(()->{
            java.util.Set<String> all=new java.util.TreeSet<>(String.CASE_INSENSITIVE_ORDER);
            try(java.io.BufferedReader r=new java.io.BufferedReader(new java.io.InputStreamReader(getAssets().open("chennai.tsv"),"UTF-8"))){
                String row;
                while((row=r.readLine())!=null && row.startsWith("S\t"))all.add(row.split("\t")[2]);
            }catch(java.io.IOException e){runOnUiThread(()->notice("Could not read stops"));return;}
            runOnUiThread(()->{
                if(screen!=token || isFinishing() || isDestroyed())return;
                LinearLayout box=new LinearLayout(this);
                box.setOrientation(LinearLayout.VERTICAL);
                EditText filter=new EditText(this);filter.setHint("Search stops");filter.setSingleLine(true);
                box.addView(filter);
                ListView list=new ListView(this);
                ArrayAdapter<String> adapter=new ArrayAdapter<>(this,android.R.layout.simple_list_item_1,new java.util.ArrayList<>(all));
                list.setAdapter(adapter);
                box.addView(list,new LinearLayout.LayoutParams(-1,dp(320)));
                filter.addTextChangedListener(new android.text.TextWatcher(){
                    public void beforeTextChanged(CharSequence s,int a,int b,int c){}
                    public void onTextChanged(CharSequence s,int a,int b,int c){adapter.getFilter().filter(s);}
                    public void afterTextChanged(android.text.Editable s){}
                });
                AlertDialog dialog=new AlertDialog.Builder(this).setTitle("Choose a stop").setView(box)
                    .setNegativeButton("Cancel",null).show();
                list.setOnItemClickListener((a,v,i,id)->{
                    String stop=adapter.getItem(i);dialog.dismiss();
                    new AlertDialog.Builder(this).setTitle(stop).setItems(new String[]{"All routes at this stop","Set From","Set To"},(d,w)->{
                        if(w==2)to.setText(stop);else from.setText(stop);
                        if(w==0){number.setText("");to.setText("");citySearch();}
                    }).show();
                });
            });
        }).start();
    }

    private void citySearch(){
        String bus=number.getText().toString().trim();
        String a=from.getText().toString().trim(), b=to.getText().toString().trim();
        if(Chennai.key(bus).isEmpty() && (Chennai.key(a).isEmpty() && Chennai.key(b).isEmpty())){
            notice("Enter a bus number, route code or stop");return;
        }
        getSystemService(android.view.inputmethod.InputMethodManager.class).hideSoftInputFromWindow(number.getWindowToken(),0);
        title("Chennai MTC");
        int token=screen;
        Runnable change=()->{home();number.setText(bus);from.setText(a);to.setText(b);};
        cityBack=change;
        button("Change search",WHITE,BLUE,v->change.run());
        TextView status=text("Finding routes…",16,INK,false);
        Chennai cached=city;
        new Thread(()->{
            try {
                Chennai data=cached!=null?cached:new Chennai(getAssets().open("chennai.tsv"),getAssets().open("paths.tsv"));
                java.util.List<Chennai.Route> hits=data.find(bus,a,b);
                runOnUiThread(()->{
                    if(isDestroyed() || screen!=token)return;
                    city=data;
                    cityResults(hits,0,change);
                });
            } catch(java.io.IOException e){
                runOnUiThread(()->status.setText("Cannot load the Chennai route list."));
            }
        }).start();
    }

    private void cityResults(java.util.List<Chennai.Route> hits,int offset,Runnable change){
        title("Chennai MTC");
        cityBack=change;
        button("Change search",WHITE,BLUE,v->change.run());
        if(hits.isEmpty()){
            text("No direct route found. Try shorter stop names or swap stops.",16,INK,false);
            return;
        }
        int end=Math.min(offset+12,hits.size());
        text("Routes "+(offset+1)+"–"+end+" of "+hits.size()+" · Choose your direction",15,INK,true);
        Runnable back=()->cityResults(hits,offset,change);
        if(offset>0)button("Previous",WHITE,BLUE,v->cityResults(hits,offset-12,change));
        for(Chennai.Route r:hits.subList(offset,end)){
            int n=r.stops.length;
            button(r.number+"   ·   #"+r.shape.substring(4)+"   ·   "+n+" stops\n"+r.ends()+(n>2?"\nvia "+r.stops[n/2].name:""),
                WHITE,BLUE,v->cityDetail(r,back));
        }
        if(end<hits.size())button("Next routes",GOLD,INK,v->cityResults(hits,end,change));
    }

    private void live(String key,String value,String shape){
        Uri.Builder target=Uri.parse("https://maps.reclaim.city/mapsv2/").buildUpon().appendQueryParameter(key,value);
        if(shape.startsWith("shp_"))target.appendQueryParameter("w",shape.substring(4));
        startActivity(new Intent(this,MtcMapActivity.class).setData(target.build()));
    }

    private void cityDetail(Chennai.Route r,Runnable back){
        title("MTC "+r.number);
        cityBack=back;
        button("Live route map",GOLD,INK,v->live("route",r.number,r.shape));
        button("Choose live bus",BLUE,WHITE,v->pickBus(r));
        button("Arrival alert · Choose stop",WHITE,BLUE,v->chooseAlert(r,null));
        text("Select a reporting bus on the live map. Check its direction and GPS age. Positions may be estimated.",14,INK,false);
        text(r.ends(),18,INK,true);
        int n=r.stops.length;
        String[] labels=new String[n];
        double[] points=new double[n*2];
        for(int i=0;i<n;i++){
            Chennai.Stop s=r.stops[i];
            labels[i]=s.name;points[2*i]=s.lat;points[2*i+1]=s.lon;
        }
        double[][] road=PolylineDecoder.decode(city.paths.getOrDefault(r.shape,""));
        text(n+" stops"+(road.length>1?String.format(Locale.ROOT,"   ·   %.1f km",Chennai.km(road)):""),16,GREEN,true);
        embedMap(labels,points,false);
        routeMap.road(road);
        button("Share route link",WHITE,BLUE,v->Share.city(this,r.number,"route",r.number));
        button("Back to routes",WHITE,BLUE,v->back.run());
        text("Tap a stop for live arrivals",18,INK,true);
        for(int i=0;i<n;i++){
            Chennai.Stop s=r.stops[i];
            button((i+1)+".  "+s.name,WHITE,BLUE,v->live("stop",s.lat+","+s.lon,""));
        }
    }

    private Intent pendingAlert;

    private void pickBus(Chennai.Route route){
        int token=screen;
        AlertDialog loading=new AlertDialog.Builder(this).setMessage("Finding live "+route.number+" buses…")
            .setNegativeButton("Cancel",null).show();
        new Thread(()->{
            try{
                String code=route.shape.substring(4);
                java.util.List<Chennai.Stop> stops=MtcWatch.loadStops(code);
                org.json.JSONObject feed=MtcWatch.fetch();
                long now=System.currentTimeMillis()/1000;
                java.util.List<MtcBus> buses=MtcBus.list(feed,code,now);
                String[] rows=new String[buses.size()];
                for(int i=0;i<rows.length;i++){
                    MtcBus bus=buses.get(i);
                    rows[i]=bus.id+" · "+bus.position(stops)+"\n"+bus.next(stops,now);
                }
                runOnUiThread(()->{
                    if(isDestroyed() || isFinishing() || !loading.isShowing())return;
                    loading.dismiss();
                    if(screen!=token)return;
                    AlertDialog.Builder picker=new AlertDialog.Builder(this).setTitle("Live buses · "+route.number)
                        .setNeutralButton("Refresh",(d,w)->pickBus(route)).setNegativeButton("Close",null);
                    if(rows.length==0)picker.setMessage("No fresh GPS reports for this direction. Try another route variant or refresh later.");
                    else picker.setItems(rows,(d,i)->{
                        String id=buses.get(i).id;
                        MtcBus selected=buses.get(i);
                        int first=Math.max(0,(int)Math.ceil(Timeline.project(stops,selected)-0.08));
                        if(first>=stops.size()){notice("No upcoming stops available");return;}
                        String[] options=new String[stops.size()-first];
                        for(int n=first;n<stops.size();n++){
                            Long eta=selected.times.get(n);
                            options[n-first]=(n+1)+". "+stops.get(n).name+(eta==null?"":"  ·  "+MtcBus.clock(eta).substring(0,5));
                        }
                        new AlertDialog.Builder(this).setTitle("Destination · "+id)
                            .setItems(options,(d2,row)->{
                                int index=first+row;
                                Chennai.Stop s=stops.get(index);
                                new AlertDialog.Builder(this).setTitle("To "+s.name)
                                    .setMessage("Follow "+id+" until the bus reaches this stop. Includes a five-minute alert when predictions are available. Uses mobile data and battery and replaces your current MTC watch.")
                                    .setPositiveButton("Follow bus",(dialog,w)->requestWatch(new Intent(this,MtcWatch.class)
                                        .putExtra("code",code).putExtra("vehicle",id).putExtra("label",route.number+" · "+id)
                                        .putExtra("index",index).putExtra("key",s.key).putExtra("lat",s.lat).putExtra("lon",s.lon)))
                                    .setNegativeButton("Cancel",null).show();
                            }).setNegativeButton("Cancel",null).show();
                    });
                    picker.show();
                });
            }catch(Exception e){
                runOnUiThread(()->{
                    if(!isDestroyed() && loading.isShowing()){
                        loading.dismiss();
                        notice("Live buses unavailable. Check internet and try again.");
                    }
                });
            }
        }).start();
    }

    private void requestWatch(Intent watch){
        pendingAlert=watch;
        if(Build.VERSION.SDK_INT>=33 && !allowed(Manifest.permission.POST_NOTIFICATIONS))
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},3);
        else startAlert();
    }

    private void chooseAlert(Chennai.Route route,String vehicle){
        String[] items=new String[route.stops.length];
        for(int i=0;i<items.length;i++)items[i]=(i+1)+". "+route.stops[i].name;
        new AlertDialog.Builder(this).setTitle("Select your stop · "+route.number)
            .setItems(items,(dialog,index)->{
                Chennai.Stop s=route.stops[index];
                String label=route.number+" · "+(vehicle==null?s.name:vehicle+" · "+s.name);
                new AlertDialog.Builder(this).setTitle(label)
                    .setMessage("Alert me when "+(vehicle==null?"the next bus":vehicle)+" toward "+route.stops[items.length-1].name+
                        " is predicted within 5 minutes. Checks live data for up to 90 minutes, even after closing this screen. Uses mobile data and battery. Replaces any active MTC alert.")
                    .setNegativeButton("Cancel",null)
                    .setPositiveButton("Start alert",(d,w)->{
                        pendingAlert=new Intent(this,MtcWatch.class).putExtra("label",label)
                            .putExtra("code",route.shape.substring(4)).putExtra("index",index)
                            .putExtra("key",s.key).putExtra("lat",s.lat).putExtra("lon",s.lon);
                        requestWatch(pendingAlert.putExtra("vehicle",vehicle));
                    }).show();
            }).setNegativeButton("Cancel",null).show();
    }

    private void startAlert(){
        Intent intent=pendingAlert;
        pendingAlert=null;
        if(intent==null)return;
        NotificationManager manager=getSystemService(NotificationManager.class);
        if(!manager.areNotificationsEnabled() || (Build.VERSION.SDK_INT>=26 &&
            (manager.getNotificationChannel(Journey.ALERTS).getImportance()==NotificationManager.IMPORTANCE_NONE ||
             manager.getNotificationChannel(Journey.TRACK).getImportance()==NotificationManager.IMPORTANCE_NONE))){
            new AlertDialog.Builder(this).setTitle("Allow notifications")
                .setMessage("Enable Active trip and Bus approaching notifications, then select your stop again.")
                .setPositiveButton("Settings",(d,w)->startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,Uri.parse("package:"+getPackageName()))))
                .setNegativeButton("Cancel",null).show();
            return;
        }
        try{
            if(Build.VERSION.SDK_INT>=26)startForegroundService(intent);else startService(intent);
            if(intent.hasExtra("vehicle") && intent.getStringExtra("vehicle")!=null)startActivity(new Intent(this,TimelineActivity.class));
            else notice("Watching "+intent.getStringExtra("label")+" · Stop from notifications");
        }catch(RuntimeException e){notice("Android could not start the alert. Please try again.");}
    }

    private String serviceCode="";
    private int shift,kind=3;
    private TextView cockpitState;
    private boolean fleet;
    private int fleetShift=-1,fleetKind=-1;
    private Spinner options(String[] labels,int index){
        Spinner s=new Spinner(this);
        s.setAdapter(new ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,labels));
        s.setSelection(index);
        return s;
    }
    private void serviceOptions(Button sender){
        LinearLayout box=new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(20),dp(8),dp(20),dp(8));
        EditText code=new EditText(this);
        code.setHint("Route code · defaults to bus number");
        code.setText(serviceCode);
        box.addView(code);
        Spinner shiftPicker=options(Trip.SHIFTS,shift),type=options(java.util.Arrays.copyOf(Trip.TYPES,4),kind);
        box.addView(shiftPicker);box.addView(type);
        new AlertDialog.Builder(this).setTitle("Route, shift and fleet").setView(box)
            .setNegativeButton("Cancel",null).setPositiveButton("Apply",(d,w)->{
                try{
                    String value=code.getText().toString().trim();
                    serviceCode=value.isEmpty()?"":Trip.label(value,16);
                    shift=shiftPicker.getSelectedItemPosition();kind=type.getSelectedItemPosition();
                    sender.setText((value.isEmpty()?"Route code":value)+" · "+Trip.SHIFTS[shift]+" · "+Trip.TYPES[kind]);
                }catch(IllegalArgumentException e){notice("Enter a route code up to 16 letters or digits");}
            }).show();
    }
    private void cockpit(Trip t){
        cockpitState=text("",16,NAVY,true);
        background(cockpitState,WHITE);
        text("Driver cockpit · use only when parked",15,INK,true);
        Spinner stops=options(t.stops,0);
        add(stops,8);
        LinearLayout controls=new LinearLayout(this);
        add(controls,10);
        String[] actions={"Undo","Mark passed","Skip stop"};
        for(int i:new int[]{1,2,0}){
            final int mode=i;
            Button b=new Button(this);
            b.setText(actions[i]);b.setAllCaps(false);
            b.setTextColor(i==2?0xff972728:BLUE);
            b.setOnClickListener(v->{
                int index=stops.getSelectedItemPosition();
                t.mark(index,mode);
                if(mode!=0 && index+1<t.stops.length)stops.setSelection(index+1);
                notice(t.stops[index]+" · "+(mode==0?"Scheduled":mode==1?"Passed":"Skipped"));
            });
            controls.addView(b,new LinearLayout.LayoutParams(0,-2,1));
        }
        CheckBox auto=new CheckBox(this);
        auto.setChecked(true);auto.setText("Auto-clear obstruction after 5 min");auto.setTextColor(INK);
        add(auto,8);
        auto.setOnCheckedChangeListener((v,on)->{
            if(t.blockedUntil>System.currentTimeMillis())t.obstruction(true,on,System.currentTimeMillis());
        });
        button("Report obstruction",GOLD,INK,v->{
            boolean active=t.blockedUntil>System.currentTimeMillis();
            t.obstruction(!active,auto.isChecked(),System.currentTimeMillis());
            notice(active?"All clear":"Obstruction reported");
        }).setTag("obstruction");
        button("Reset stop updates",WHITE,BLUE,v->new AlertDialog.Builder(this)
            .setMessage("Clear all passed stops, skipped stops and obstruction alerts on this trip?")
            .setPositiveButton("Reset",(d,w)->t.reset()).setNegativeButton("Cancel",null).show());
    }
    private void driverStatus(Trip t){
        boolean alert=t.blockedUntil>System.currentTimeMillis();
        Button toggle=body.findViewWithTag("obstruction");
        toggle.setText(alert?"Clear obstruction":"Report obstruction");
        StringBuilder labels=new StringBuilder(alert?"Route obstruction":"Route clear");
        for(int i=0;i<t.stops.length;i++){
            int bit=1<<i;
            if(((t.passed|t.skipped)&bit)!=0)
                labels.append("\n").append(t.stops[i]).append((t.skipped&bit)!=0?" · Skipped":" · Passed");
        }
        cockpitState.setText(labels);
        cockpitState.setTextColor(alert?0xff9f2323:NAVY);
    }

    private void fleetView(){
        fleet=true;
        query=new String[]{"","",""};
        title("Live fleet map");
        cityBack=()->{closeSearch();home();};
        button("Back to search",WHITE,BLUE,v->cityBack.run());
        LinearLayout filters=new LinearLayout(this);
        Spinner shifts=options(new String[]{"All shifts","Morning","Evening"},fleetShift+1);
        Spinner types=options(new String[]{"All fleets","College","School","Company","Public","Passenger backup"},fleetKind+1);
        for(Spinner filter:new Spinner[]{shifts,types}){
            filters.addView(filter,new LinearLayout.LayoutParams(0,dp(52),1));
            filter.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
                public void onItemSelected(AdapterView<?> a,View view,int i,long id){
                    if(!fleet || query==null)return;
                    fleetShift=shifts.getSelectedItemPosition()-1;fleetKind=types.getSelectedItemPosition()-1;
                    showResults();
                }
                public void onNothingSelected(AdapterView<?> a){}
            });
        }
        add(filters,10);
        feedback=text("Connecting to active drivers…",15,GREEN,true);
        embedMap(new String[0],new double[0],false);
        text("Public SmartBus trips · self-reported by drivers. Tap a marker for route details.",14,INK,false);
        results=new LinearLayout(this);results.setOrientation(LinearLayout.VERTICAL);add(results,8);
        openSearch();
    }
    private int fleetCount;
    private boolean visibleTrip(Trip t){
        return !fleet || ((fleetShift<0 || fleetShift==t.shift) && (fleetKind<0 || fleetKind==t.kind)
            && !Double.isNaN(t.liveLat));
    }
    private void drawFleet(){
        org.json.JSONArray dots=new org.json.JSONArray();
        for(Listing item:listings.values()){
            Trip t=item.trip;
            if(!visibleTrip(t))continue;
            dots.put(new org.json.JSONArray().put(t.topic).put(Double.valueOf(t.liveLat)).put(Double.valueOf(t.liveLon))
                .put(t.number).put(t.service()+" · "+t.route()).put(t.blockedUntil>System.currentTimeMillis()));
        }
        fleetCount=dots.length();
        routeMap.fleet(dots);
    }
    private void driverSetup() {
        driver=true;
        if(from==null || via==null){
            shift=java.util.Calendar.getInstance().get(java.util.Calendar.HOUR_OF_DAY)<12?0:1;
        }
        title("Start a public trip");
        number=field("Bus number");
        from=field("From stop");
        via=field("Via stops, comma separated (optional)");
        to=field("To stop");
        button((serviceCode.isEmpty()?"Route code":serviceCode)+" · "+Trip.SHIFTS[shift]+" · "+Trip.TYPES[kind],WHITE,BLUE,v->serviceOptions((Button)v));
        text("Anyone can see your route, exact position and speed via EMQX’s public test relay, even when this phone is locked. Share only on duty with permission. Stop at the end of the route. Two-hour limit.",14,INK,false);
        button("Review stop pins",GOLD,INK,v->review());
        button("Back",WHITE,BLUE,v->home());
    }
    private void embedMap(String[] names,double[] pins,boolean editing){
        routeMap=new RouteMap(this,names,pins,editing);
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,dp(310));
        p.topMargin=dp(10);
        body.addView(routeMap,p);
    }
    private void review(){
        try{
            routeNumber=Trip.label(number.getText().toString(),16);
            String[] raw=(from.getText().toString()+","+(via.getText().toString().trim().isEmpty()?"":via.getText().toString()+",")+to.getText().toString()).split(",",-1);
            if(raw.length<2 || raw.length>16)throw new IllegalArgumentException();
            names=new String[raw.length];
            pins=new double[raw.length*2];
            java.util.Arrays.fill(pins,Double.NaN);
            for(int i=0;i<raw.length;i++){
                String[] parts=raw[i].split("@",-1);
                names[i]=Trip.label(parts[0],36);
                if(parts.length>1){
                    String[] pos=parts[1].split(":");
                    if(pos.length!=2 || parts.length!=2)throw new IllegalArgumentException();
                    pins[2*i]=Double.parseDouble(pos[0]);
                    pins[2*i+1]=Double.parseDouble(pos[1]);
                    if(!(Math.abs(pins[2*i])<=85 && Math.abs(pins[2*i+1])<=180))throw new IllegalArgumentException();
                }
            }
            if(names[0].equalsIgnoreCase(names[names.length-1]))throw new IllegalArgumentException();
        }catch(IllegalArgumentException bad){notice("Check the bus number and 2–16 stops. Use names or Name@latitude:longitude.");return;}
        title("Confirm stop pins");
        getSystemService(android.view.inputmethod.InputMethodManager.class).hideSoftInputFromWindow(body.getWindowToken(),0);
        Spinner picker=new Spinner(this);
        String[] labels=new String[names.length];
        for(int i=0;i<names.length;i++)labels[i]=(i+1)+". "+names[i];
        picker.setAdapter(new ArrayAdapter<>(this,android.R.layout.simple_spinner_dropdown_item,labels));
        add(picker,10);
        embedMap(names,pins,true);
        picker.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
            @Override public void onItemSelected(AdapterView<?> v,View child,int i,long id){routeMap.choose(i);}
            @Override public void onNothingSelected(AdapterView<?> v){}
        });
        button("Find selected stop",WHITE,BLUE,v->{
            int i=picker.getSelectedItemPosition();
            RouteMap target=routeMap;
            String name=names[i];
            v.setEnabled(false);
            new Thread(()->{
                android.location.Address result=null;
                try{
                    java.util.List<android.location.Address> matches=new android.location.Geocoder(this).getFromLocationName(name+", Chennai, India",1);
                    if(matches!=null && !matches.isEmpty())result=matches.get(0);
                }catch(Exception ignored){}
                final android.location.Address address=result;
                runOnUiThread(()->{
                    if(target!=routeMap)return;
                    v.setEnabled(true);
                    if(address==null || !address.hasLatitude() || !address.hasLongitude())notice("No match. Tap the map to pin this stop.");
                    else if(picker.getSelectedItemPosition()==i){
                        target.setPin(i,address.getLatitude(),address.getLongitude());
                        notice("Check the suggested pin. Tap to correct it.");
                    }
                });
            }).start();
        });
        text("Select each stop above. Tap the map to place or correct its pin. Search uses Android’s Chennai geocoder. Confirm all pins before sharing.",14,INK,false);
        button("Share GPS publicly",GOLD,INK,v->routeMap.exportPins(raw->{
            try{
                org.json.JSONArray points=new org.json.JSONArray(raw);
                for(int i=0;i<names.length;i++){
                    if(points.isNull(i)){picker.setSelection(i);notice("Pin "+names[i]+" first");return;}
                    for(int j=0;j<2;j++)pins[i*2+j]=Math.rint(points.getJSONArray(i).getDouble(j)*1000000)/1000000;
                    if(i>0 && pins[i*2]==pins[i*2-2] && pins[i*2+1]==pins[i*2-1]){
                        picker.setSelection(i);notice("Consecutive stops need different pins");return;
                    }
                }
                begin();
            }catch(Exception invalid){notice("Map still loading. Please try again.");}
        }));
        button("Edit stops",WHITE,BLUE,v->{
            String a=from.getText().toString(),b=to.getText().toString(),c=via.getText().toString();
            driverSetup();number.setText(routeNumber);from.setText(a);to.setText(b);via.setText(c);
        });
    }

    private void mapStatus(Journey trip,Trip.Fix fix,boolean fresh) {
        routeMap.update(fix,fresh);
        if(fresh) progress.update(fix.time,fix.lat,fix.lon,fix.speed);
        String status=!fresh?"Waiting for live GPS":progress.offRoute?"Away from the stop line · ETAs paused":
            progress.speed<=0?"Waiting for movement":"Approximate ETA · Recent GPS speed";
        boolean blocked=fresh && fix.blockedUntil>System.currentTimeMillis();
        etaStatus.setText(blocked?"Route obstruction reported · ETAs paused":status);
        etaStatus.setTextColor(blocked?0xff992222:GREEN);
        for(int i=0;i<stopRows.length;i++){
            String timing="—";
            if(fresh && (fix.skipped&(1<<i))!=0)timing="Skipped";
            else if(i<progress.passed || (fresh && (fix.passed&(1<<i))!=0))timing="Passed";
            else if(fresh && i==progress.near)timing="At stop";
            else if(fresh && !blocked && progress.seconds[i]>=0){
                long arrival=fix.time+progress.seconds[i]*1000L;
                long minutes=(arrival-System.currentTimeMillis()+59999)/60000;
                timing=minutes<1?"Due now":new java.text.SimpleDateFormat("h:mm a",Locale.getDefault()).format(new java.util.Date(arrival))+" · "+minutes+" min";
            }
            stopRows[i].setText((i+1)+". "+trip.room.stops[i]+"   ·   "+timing);
            stopRows[i].setTextColor(i<progress.passed?0xff60718a:i==progress.passed?GREEN:INK);
        }
    }
    private void search() {
        String bus=number.getText().toString().trim(), a=from.getText().toString().trim(), b=to.getText().toString().trim();
        if (bus.isEmpty() && (a.isEmpty() && b.isEmpty())) {
            notice("Enter a bus number, route code or stop"); return;
        }
        getSystemService(android.view.inputmethod.InputMethodManager.class).hideSoftInputFromWindow(number.getWindowToken(),0);
        fleet=false;query=new String[]{bus,a,b};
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
        if(fleet)drawFleet();
        scan=new Discovery();
        scan.start();
    }
    private void closeSearch() {
        query=null;fleet=false;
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
                            if(old==null || (fleet && old.trip.blockedUntil!=t.blockedUntil))showResults();
                            else if(fleet)drawFleet();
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
        if(fleet)drawFleet();
        for(Listing entry:listings.values()) {
            Trip t=entry.trip;
            if(!visibleTrip(t))continue;
            Button select=new Button(this);
            select.setText(t.number+"   ·   Live   ·   "+t.shortId()+"\n"+t.service()+"\n"+t.route()+"\nTrack bus →");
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
                boolean wasFleet=fleet;
                selected=current;
                closeSearch();
                title("Follow "+t.number);
                text(t.route(),18,INK,true);
                text("Vehicle "+t.shortId()+" · Check this label on the driver’s screen if several buses share a number.",14,INK,false);
                text("Stand at your boarding stop. Your first GPS fix pins the alert point on this phone. Receive notifications within 1 km and 150 m, including in the background.",16,INK,false);
                button("Pin my stop & notify me",GOLD,INK,w->begin());
                button("Back to results",WHITE,BLUE,w->{if(wasFleet)fleetView();else search();});
                button("Share live link",WHITE,BLUE,w->Share.trip(this,t));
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
            i.putExtra("code",serviceCode.isEmpty()?routeNumber:serviceCode).putExtra("shift",shift).putExtra("kind",kind);
            i.putExtra("number",routeNumber).putExtra("stops",names).putExtra("pins",pins);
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
        if(id==3){startAlert();return;}
        if ((id==1 && allowed(Manifest.permission.ACCESS_FINE_LOCATION)) ||
            (id==2 && allowed(Manifest.permission.POST_NOTIFICATIONS))) begin();
        else permissionsHelp();
    }

    private Trip reuse;
    private boolean backup;
    private void prepareNext(Journey prior,boolean passenger){
        new AlertDialog.Builder(this)
            .setTitle(passenger?"Share from this bus?":"Start a fresh shift?")
            .setMessage(passenger?
                "Only continue if you are on board and authorized. Following stops now. On the next screen you can start a new public passenger trip with its own link. Your exact GPS will be public until you stop sharing.":
                "End this shift and prepare a new trip. The next trip has a new link and clears all stop updates and alerts. You can reverse the route before sharing.")
            .setPositiveButton("End and review",(d,w)->{
                if(Journey.active!=prior)return;
                reuse=prior.room;
                backup=passenger;
                stopService(new Intent(this,Journey.class));
            }).setNegativeButton("Cancel",null).show();
    }

    private void reviewNext(){
        Trip old=reuse;
        reuse=null;shown=null;requesting=false;
        driver=true;
        names=old.stops.clone();pins=old.pins.clone();
        routeNumber=old.number;serviceCode=old.code;
        shift=backup?old.shift:1-old.shift;
        kind=backup?4:old.kind;
        title(backup?"Passenger GPS backup":Trip.SHIFTS[shift]+" shift");
        cityBack=()->home();
        text(routeNumber+" · "+serviceCode+" · "+Trip.TYPES[kind],17,NAVY,true);
        TextView path=text(old.route(),16,INK,true);
        if(!backup)button("Reverse stops",WHITE,BLUE,v->{
            for(int i=0,j=names.length-1;i<j;i++,j--){
                String name=names[i];names[i]=names[j];names[j]=name;
                for(int k=0;k<2;k++){
                    double a=pins[2*i+k];pins[2*i+k]=pins[2*j+k];pins[2*j+k]=a;
                }
            }
            path.setText(android.text.TextUtils.join(" → ",names));
        });
        text("This starts a new public trip. Anyone can see this phone’s precise location and speed on the public relay, even when locked. Stop before leaving the bus.",16,INK,false);
        button("Share my GPS publicly",GOLD,INK,v->begin());
        button("Cancel",WHITE,BLUE,v->home());
    }
    private void tracking(Journey trip) {
        shown=trip;
        title(trip.driver?(trip.room.kind==4?"Passenger GPS · Public":"Driver  /  On duty"):"My boarding stop");
        state=text("",22,GREEN,true);
        background(state,WHITE);
        text(trip.room.number+"   ·   Vehicle "+trip.room.shortId(),18,INK,true);
        text(trip.room.route(),16,INK,false);
        detail=text("",16,INK,false);
        coordinates=text("",14,INK,false);
        if(trip.driver && trip.room.kind!=4)cockpit(trip.room);
        if (!trip.driver) {
            embedMap(trip.room.stops,trip.room.pins,false);
            progress=new Progress(trip.room.pins);
            etaStatus=text("Waiting for live GPS",16,GREEN,true);
            text("Dashed lines join stop pins. Times use direct segments, without traffic or dwell time. Alerts at 1 km and 150 m from your boarding point.",14,INK,false);
            stopRows=new Button[trip.room.stops.length];
            for(int i=0;i<stopRows.length;i++){
                final int index=i;
                stopRows[i]=button(trip.room.stops[i],WHITE,INK,v->{
                    routeMap.run("focusStop("+index+")");
                    ((ScrollView)body.getParent()).smoothScrollTo(0,routeMap.getTop());
                });
                stopRows[i].setGravity(Gravity.START);
            }
        }
        text(trip.room.service(),14,INK,true);
        button("Share live link",BLUE,WHITE,v->Share.trip(this,trip.room));
        if(!trip.driver)button("On board · GPS backup",WHITE,BLUE,v->prepareNext(trip,true));
        else if(trip.room.kind!=4)button("End shift · Prepare "+Trip.SHIFTS[1-trip.room.shift],WHITE,BLUE,v->prepareNext(trip,false));
        button(trip.driver?"Stop sharing":"Stop following",0xffffe4e4,0xff982532,
            v->stopService(new Intent(this,Journey.class)));
        text("Stay safe. Only operate your phone while stationary.",13,INK,false);
    }
    private final Runnable refresh=new Runnable() {
        public void run() {
            if(scan!=null) {
                if(listings.values().removeIf(v->System.currentTimeMillis()-v.trip.announced>25000)) showResults();
                feedback.setText(listings.isEmpty()?scan.status:(fleet?fleetCount:listings.size())+" matching · Select a bus below");
            }
            Journey trip=Journey.active;
            if (trip!=shown) {
                if(trip!=null)tracking(trip);else if(reuse!=null)reviewNext();else home();
            }
            if (trip!=null) {
                state.setText(trip.status());
                Location local=trip.local;
                Trip.Fix bus=trip.remote;
                boolean fresh=trip.fresh(bus);
                if (!trip.driver) mapStatus(trip,bus,fresh);else if(trip.room.kind!=4)driverStatus(trip.room);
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
    @Override protected void onDestroy(){
        if(routeMap!=null){body.removeView(routeMap);routeMap.release();routeMap=null;}
        super.onDestroy();
    }
    @Override protected void onPause() {pauseSearch();handler.removeCallbacks(refresh);super.onPause();}
}
