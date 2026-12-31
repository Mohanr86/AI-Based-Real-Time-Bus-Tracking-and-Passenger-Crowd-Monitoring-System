package org.smartbus.chennai.lite;

import java.util.*;
import org.json.*;

public class TimelineTest {
    static MtcBus report(long time,double lat,int remaining)throws Exception{
        JSONArray predictions=new JSONArray();
        if(remaining>600)predictions.put(1).put(240);
        predictions.put(3).put(remaining);
        JSONArray row=new JSONArray().put("B").put("115").put(lat).put(80).put(0)
            .put(time).put("").put(predictions);
        JSONObject data=new JSONObject().put("fmt",2).put("t",time).put("v",new JSONArray().put(row));
        return MtcBus.list(data,"115",time).get(0);
    }
    public static void main(String[] args)throws Exception{
        List<Chennai.Stop> stops=new ArrayList<>();
        for(int i=0;i<4;i++)stops.add(new Chennai.Stop(new String[]{"","","Stop "+i,""+(13+i*.01),"80"}));
        Timeline t=new Timeline(stops,3);
        long start=1800000000;
        t.accept(report(start,13,6000));
        assert !t.reached && t.position==0;
        assert t.eta(2,start,true).startsWith("≈");
        assert t.eta(3,start,true).equals(MtcBus.clock(start+6000).substring(0,5));
        assert t.eta(3,start,false).equals("—");
        for(int seconds=30;seconds<=5700;seconds+=30){
            double previous=t.position;
            t.accept(report(start+seconds,13+0.03*seconds/6000,6000-seconds));
            assert !t.reached && t.position>previous;
        }
        assert t.eta(1,start+5700,true).equals("Passed");
        t.accept(report(start+5690,13.03,0));
        assert !t.reached;
        t.accept(report(start+6000,13.03,0));
        assert t.reached && t.eta(3,start+6000,true).equals("Arrived");
        Timeline skipped=new Timeline(stops,2);
        skipped.accept(report(start,13.018,600));
        skipped.accept(report(start+30,13.022,570));
        assert skipped.reached;
        System.out.println("PASS: 100 simulated minutes, marker movement, prediction gaps, stale reports, destination and crossing");
    }
}
