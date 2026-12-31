package org.smartbus.chennai.lite;

import java.util.Arrays;

// Local metric projection onto consecutive stop segments, for non-looping urban routes.
final class Progress {
    final double[] pins, along;
    final int[] seconds;
    int passed, near=-1;
    boolean offRoute;
    double speed;
    private double lastLat,lastLon,progress;
    private long lastTime;
    private final double xScale;

    Progress(double[] coords) {
        pins=coords.clone();
        along=new double[pins.length/2];
        xScale=111195*Math.cos(Math.toRadians(pins[0]));
        for (int i=1;i<along.length;i++) {
            along[i]=along[i-1]+distance(pins[i*2],pins[i*2+1],pins[i*2-2],pins[i*2-1]);
        }
        seconds=new int[along.length];
        Arrays.fill(seconds,-1);
    }

    private double distance(double lat,double lon,double a,double b) {
        return Math.hypot((lat-a)*111195,(lon-b)*xScale);
    }

    void update(long time,double lat,double lon,double reportedSpeed) {
        if(time<=lastTime) return;
        double elapsed=(time-lastTime)/1000.0;
        double sample=reportedSpeed;
        if (sample<0 && elapsed>0 && elapsed<30)
            sample=distance(lat,lon,lastLat,lastLon)/elapsed;
        if (elapsed>30 || sample<0 || sample>45 || sample<0.8) speed=0;
        if (sample>=0.8 && sample<=45) speed=speed>0 ? speed*0.65+sample*0.35 : sample;
        lastTime=time; lastLat=lat; lastLon=lon;
        double best=Double.POSITIVE_INFINITY, projected=0;
        for(int i=1;i<along.length;i++) {
            int j=2*i;
            double dx=(pins[j+1]-pins[j-1])*xScale, dy=(pins[j]-pins[j-2])*111195;
            double x=(lon-pins[j-1])*xScale,y=(lat-pins[j-2])*111195;
            double t=Math.min(1,Math.max(0,(x*dx+y*dy)/Math.max(1,dx*dx+dy*dy)));
            double error=Math.hypot(x-t*dx,y-t*dy);
            if(error<best) {
                best=error;
                projected=along[i-1]+t*(along[i]-along[i-1]);
            }
        }
        Arrays.fill(seconds,-1);
        near=-1;
        offRoute=best>400;
        if(offRoute) return;
        progress=Math.max(progress,projected);
        for(int i=0;i<along.length;i++) {
            if(along[i]<progress-55) {passed=i+1;continue;}
            double direct=distance(lat,lon,pins[2*i],pins[2*i+1]);
            if(i==passed && direct<=55) {near=i;seconds[i]=0;}
            else if(speed>0) seconds[i]=(int)Math.ceil(Math.max(direct,best+along[i]-progress)/speed);
        }
    }
}
