package org.smartbus.chennai.lite;

import android.app.Activity;
import android.content.Intent;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.view.*;
import android.widget.*;

public final class TimelineActivity extends Activity {
    private static final int NAVY=0xff102f65,BLUE=0xff175bd1,GREEN=0xff007761,GOLD=0xffffcb49;
    private TextView title,summary,bus;
    private TextView[] times;
    private ScrollView scroll;
    private LinearLayout root;
    private Timeline data;
    private RouteMap routeMap;
    private long shownFix=-1;
    private boolean shownFresh;
    private double last=-1;
    private int row;
    private boolean seen;

    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private TextView text(String s,int size,int color){
        TextView t=new TextView(this);
        t.setText(s);t.setTextSize(size);t.setTextColor(color);
        t.setGravity(Gravity.CENTER_VERTICAL);
        t.setPadding(dp(12),dp(6),dp(12),dp(6));
        return t;
    }
    private void action(LinearLayout bar,String name,View.OnClickListener click){
        Button b=new Button(this);
        b.setText(name);b.setAllCaps(false);b.setTextSize(13);b.setPadding(0,0,0,0);b.setOnClickListener(click);
        bar.addView(b,new LinearLayout.LayoutParams(0,-2,1));
    }
    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        row=dp(82);
        root=new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setFitsSystemWindows(true);
        root.setBackgroundColor(NAVY);
        setContentView(root);
        title=text("Live timeline",21,Color.WHITE);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        root.addView(title);
        summary=text("Connecting…",15,Color.WHITE);
        root.addView(summary);
        LinearLayout bar=new LinearLayout(this);
        root.addView(bar);
        action(bar,"Find bus",v->{
            center();
            if(routeMap!=null)routeMap.run("document.getElementById('follow').click()");
        });
        action(bar,"Live map",v->{
            MtcWatch watch=MtcWatch.active;
            if(watch!=null)startActivity(new Intent(this,MtcMapActivity.class).setData(
                Uri.parse("https://maps.reclaim.city/mapsv2/").buildUpon().appendQueryParameter("bus",watch.vehicle).build()));
        });
        action(bar,"Share",v->{MtcWatch w=MtcWatch.active;if(w!=null)Share.city(this,w.label,"bus",w.vehicle);});
        action(bar,"Stop",v->{stopService(new Intent(this,MtcWatch.class));finish();});
        TextView key=text("Stops in order   ·   ETA in IST   ·   ≈ estimated   ·   — unavailable",12,NAVY);
        key.setBackgroundColor(0xffe5edff);
        root.addView(key);
        scroll=new ScrollView(this);
        scroll.setBackgroundColor(Color.WHITE);
        root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
    }

    private void populate(Timeline t){
        data=t;last=-1;
        if(routeMap!=null){root.removeView(routeMap);routeMap.release();}
        String[] names=new String[t.stops.size()];
        double[] pins=new double[names.length*2];
        for(int i=0;i<names.length;i++){
            Chennai.Stop stop=t.stops.get(i);
            names[i]=stop.name;
            pins[2*i]=stop.lat;
            pins[2*i+1]=stop.lon;
        }
        shownFix=-1;
        routeMap=new RouteMap(this,names,pins,false);
        root.addView(routeMap,3,new LinearLayout.LayoutParams(-1,0,0.75f));
        scroll.removeAllViews();
        FrameLayout stack=new FrameLayout(this);
        scroll.addView(stack);
        LinearLayout list=new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        stack.addView(list);
        times=new TextView[t.stops.size()];
        for(int i=0;i<times.length;i++){
            LinearLayout line=new LinearLayout(this);
            boolean dest=i==t.destination;
            line.setBackgroundColor(dest?0xfffff3cf:i%2==0?Color.WHITE:0xfff4f7fc);
            list.addView(line,-1,row);
            TextView name=text((dest?"DESTINATION   ·   ":"")+(i+1)+"\n"+t.stops.get(i).name,15,NAVY);
            name.setPadding(dp(56),0,0,0);
            name.setTypeface(Typeface.DEFAULT_BOLD);
            line.addView(name,new LinearLayout.LayoutParams(0,-1,1));
            times[i]=text("",15,GREEN);
            times[i].setGravity(Gravity.CENTER);
            line.addView(times[i],dp(92),-1);
        }
        View rail=new View(this){
            protected void onDraw(Canvas c){
                Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);
                float x=getWidth()/2f;
                p.setColor(0xffb1c6ee);p.setStrokeWidth(dp(4));
                c.drawLine(x,row/2f,x,getHeight()-row/2f,p);
                for(int i=0;i<times.length;i++){
                    p.setColor(i==data.destination?GREEN:BLUE);
                    c.drawCircle(x,row*(i+.5f),dp(7),p);
                    p.setColor(Color.WHITE);
                    c.drawCircle(x,row*(i+.5f),dp(3),p);
                }
            }
        };
        stack.addView(rail,dp(52),row*times.length);
        bus=text("🚌",21,NAVY);
        bus.setPadding(0,0,0,0);bus.setGravity(Gravity.CENTER);
        GradientDrawable circle=new GradientDrawable();
        circle.setShape(GradientDrawable.OVAL);circle.setColor(GOLD);
        bus.setBackground(circle);bus.setVisibility(View.INVISIBLE);
        FrameLayout.LayoutParams pin=new FrameLayout.LayoutParams(dp(42),dp(42));
        pin.leftMargin=dp(5);pin.topMargin=(row-dp(42))/2;
        stack.addView(bus,pin);
    }

    private void center(){
        if(last>=0)scroll.smoothScrollTo(0,Math.max(0,(int)(last*row)-scroll.getHeight()/3));
    }

    private void render(Timeline t,boolean fresh){
        long now=System.currentTimeMillis()/1000;
        if(data!=t)populate(t);
        if(t.bus!=null && (shownFix!=t.bus.fix || fresh!=shownFresh)){
            shownFix=t.bus.fix;
            shownFresh=fresh;
            routeMap.track(t.bus,t.destination,fresh);
        }
        for(int i=0;i<times.length;i++){
            String eta=t.eta(i,now,fresh);
            if(!eta.contentEquals(times[i].getText()))times[i].setText(eta);
        }
        if(!fresh || t.position<0){bus.setVisibility(View.INVISIBLE);return;}
        bus.setVisibility(View.VISIBLE);
        if(last==t.position)return;
        boolean follow=last<0 || Math.abs(last*row-scroll.getScrollY()-scroll.getHeight()/2f)<scroll.getHeight()/2f;
        bus.animate().cancel();
        if(last<0)bus.setTranslationY((float)t.position*row);
        else bus.animate().translationY((float)t.position*row).setDuration(1500).start();
        last=t.position;
        bus.setContentDescription("Bus at stop position "+Math.round(last+1));
        if(follow)scroll.post(this::center);
    }

    private final Runnable refresh=new Runnable(){
        public void run(){
            MtcWatch w=MtcWatch.active;
            if(w!=null){
                seen=true;
                title.setText("Live timeline · "+w.label);
                Timeline t=w.timeline;
                boolean live=w.fresh && t!=null && t.bus!=null && MtcArrival.fresh(t.bus.fix,System.currentTimeMillis()/1000);
                summary.setText(w.fresh && !live?"Waiting for fresh GPS":w.status.replaceAll("(?m)^[-0-9.]+, [-0-9.]+\\n?", ""));
                if(t!=null)render(t,live);
            }else if(seen || data!=null){
                boolean arrived=data!=null && data.reached;
                summary.setText(arrived?"Destination reached · "+data.stops.get(data.destination).name:"Tracking ended");
                if(data!=null)render(data,arrived);
                return;
            }else summary.setText("Waiting for tracking service…");
            root.postDelayed(this,1000);
        }
    };
    @Override protected void onDestroy(){
        if(routeMap!=null){root.removeView(routeMap);routeMap.release();}
        super.onDestroy();
    }
    @Override protected void onResume(){super.onResume();root.post(refresh);}
    @Override protected void onPause(){root.removeCallbacks(refresh);super.onPause();}
}
