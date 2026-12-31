package org.smartbus.chennai.lite;

import org.json.*;

public class ArrivalTest {
    static final long NOW=1800000000;
    static JSONArray vehicle(String route,String flags,long age,int stop,int seconds){
        return new JSONArray().put("test").put(route).put(13).put(80).put(0).put(NOW-age)
            .put(flags).put(new JSONArray().put(stop).put(seconds));
    }

    public static void main(String[] args)throws Exception{
        JSONArray rows=new JSONArray()
            .put(vehicle("115","",181,1,220))
            .put(vehicle("115","",0,2,30))
            .put(vehicle("116","",0,1,40))
            .put(vehicle("115","u",0,1,20))
            .put(vehicle("115","p",0,1,60))
            .put(vehicle("115","n",0,1,30))
            .put(vehicle("115","",75,1,70));
        JSONObject feed=new JSONObject().put("fmt",2).put("t",NOW).put("v",rows);
        assert MtcArrival.earliest(feed,"115",1,NOW)==MtcArrival.NONE;
        rows.put(vehicle("115","",30,1,331));
        assert MtcArrival.earliest(feed,"115",1,NOW)>MtcArrival.NEAR;
        rows.put(vehicle("115","",30,1,330));
        assert MtcArrival.earliest(feed,"115",1,NOW)==MtcArrival.NEAR;
        rows.put(vehicle("115","",10,1,10));
        assert MtcArrival.earliest(feed,"115",1,NOW)==0;
        try{
            MtcArrival.earliest(feed,"115",1,NOW+181);
            throw new AssertionError("stale feed accepted");
        }catch(JSONException expected){}
        System.out.println("PASS: ETA threshold, multiple buses, direction, stop, service flags, freshness");
    }
}
