package org.smartbus.chennai.lite;

import java.util.List;

// One selected working. Only fresh reports from the chosen bus advance the timeline.
final class Timeline {
    final List<Chennai.Stop> stops;
    final int destination;
    MtcBus bus;
    double position=-1;
    boolean reached;

    Timeline(List<Chennai.Stop> stops,int destination){
        this.stops=stops;
        this.destination=destination;
    }

    static double metres(MtcBus b,Chennai.Stop s){
        return DistanceCalculator.distance(b.lat,b.lon,s.lat,s.lon);
    }

    // Project onto adjacent stop segments. Use the next prediction to break ties on loops.
    static double project(List<Chennai.Stop> stops,MtcBus b){
        int next=stops.size();
        for(int i:b.times.keySet())next=Math.min(i,next);
        double best=Double.MAX_VALUE,result=0;
        for(int i=1;i<stops.size();i++){
            Chennai.Stop a=stops.get(i-1),z=stops.get(i);
            double x=(z.lon-a.lon)*108000,y=(z.lat-a.lat)*111000;
            double u=(b.lon-a.lon)*108000,v=(b.lat-a.lat)*111000;
            double t=Math.max(0,Math.min(1,(u*x+v*y)/Math.max(1,x*x+y*y)));
            double distance=Math.hypot(u-t*x,v-t*y);
            if(next<stops.size() && i!=next)distance+=Math.min(120,20*Math.abs(i-next));
            if(distance<best){best=distance;result=i-1+t;}
        }
        return best>1200?-1:result;
    }

    void accept(MtcBus report){
        if(reached || (bus!=null && (report.fix<=bus.fix || !bus.id.equals(report.id))))return;
        double current=project(stops,report);
        double distance=metres(report,stops.get(destination));
        Long eta=report.times.get(destination);
        boolean imminent=eta==null || eta-report.fix<=90;
        boolean crossed=bus!=null && position>=destination-1 && position<destination &&
            current>=destination && current<=destination+1 && report.fix-bus.fix<=180 &&
            (distance<400 || metres(bus,stops.get(destination))<400);
        reached=imminent && (distance<=85 && Math.abs(current-destination)<0.6 || crossed);
        position=reached?destination:current;
        bus=report;
    }

    String eta(int i,long now,boolean fresh){
        if(reached && i==destination)return "Arrived";
        if(!fresh || bus==null)return "—";
        Long time=bus.times.get(i);
        if(time!=null && time>=now)return MtcBus.clock(time).substring(0,5);
        if(position>i+0.12)return "Passed";
        if(Math.abs(position-i)<0.09 && metres(bus,stops.get(i))<85)return "Here";
        // Only interpolate between two published predictions.
        int a=i-1,b=i+1;
        while(a>=0 && !bus.times.containsKey(a))a--;
        while(b<stops.size() && !bus.times.containsKey(b))b++;
        if(a<0 || b>=stops.size())return "—";
        long start=bus.times.get(a),end=bus.times.get(b);
        if(end<=start)return "—";
        long estimate=start+(end-start)*(i-a)/(b-a);
        return estimate>=now?"≈"+MtcBus.clock(estimate).substring(0,5):"—";
    }
}
