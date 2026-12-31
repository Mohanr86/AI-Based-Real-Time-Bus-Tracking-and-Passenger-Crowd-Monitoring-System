package org.smartbus.chennai.lite;

import java.util.*;
import org.json.*;

final class MtcBus {
    final String id;
    final double lat,lon;
    final long fix;
    final Map<Integer,Long> times=new HashMap<>();

    private MtcBus(JSONArray row,long now){
        id=row.optString(0,"").trim();
        lat=row.optDouble(2);
        lon=row.optDouble(3);
        fix=row.optLong(5,0);
        JSONArray pairs=row.optJSONArray(7);
        if(pairs==null)return;
        for(int j=0;j+1<pairs.length();j+=2){
            int index=pairs.optInt(j,-1),delta=pairs.optInt(j+1,-1);
            long eta=fix+delta;
            if(index>=0 && delta>=0 && eta>=now && eta<=now+86400)times.put(index,eta);
        }
    }

    static List<MtcBus> list(JSONObject data,String code,long now)throws JSONException{
        if(data.getInt("fmt")!=2 || !MtcArrival.fresh(data.getLong("t"),now))
            throw new JSONException("Stale map");
        Map<String,MtcBus> buses=new TreeMap<>();
        JSONArray rows=data.getJSONArray("v");
        for(int i=0;i<rows.length();i++){
            JSONArray row=rows.optJSONArray(i);
            if(row==null || !code.equals(row.optString(1)) || !MtcArrival.fresh(row.optLong(5,0),now))continue;
            String flags=row.optString(6);
            if(flags.contains("u")||flags.contains("p")||flags.contains("n"))continue;
            MtcBus bus=new MtcBus(row,now);
            if(bus.id.isEmpty() || !(bus.lat>11 && bus.lat<15 && bus.lon>78 && bus.lon<82))continue;
            MtcBus prior=buses.get(bus.id);
            if(prior==null || bus.fix>prior.fix)buses.put(bus.id,bus);
        }
        return new ArrayList<>(buses.values());
    }

    static String clock(long time){
        java.text.SimpleDateFormat f=new java.text.SimpleDateFormat("HH:mm:ss",Locale.ENGLISH);
        f.setTimeZone(TimeZone.getTimeZone("Asia/Kolkata"));
        return f.format(new Date(time*1000));
    }

    String position(List<Chennai.Stop> stops){
        double distance=Double.MAX_VALUE;
        String name="";
        for(Chennai.Stop stop:stops){
            double metres=DistanceCalculator.distance(lat,lon,stop.lat,stop.lon);
            if(metres<distance){distance=metres;name=stop.name;}
        }
        return distance<1000?Math.round(distance)+" m from "+name:
            String.format(Locale.ROOT,"%.4f, %.4f",lat,lon);
    }

    String next(List<Chennai.Stop> stops,long now){
        long best=Long.MAX_VALUE;
        int index=-1;
        for(int i=0;i<stops.size();i++){
            Long eta=times.get(i);
            if(eta!=null && eta>=now && eta<best){best=eta;index=i;}
        }
        if(index<0)return "Next stop and ETA unavailable";
        long minutes=(best-now+59)/60;
        return "Next · "+stops.get(index).name+" · "+clock(best).substring(0,5)+
            (minutes==0?" · due now":" · "+minutes+" min");
    }
}
