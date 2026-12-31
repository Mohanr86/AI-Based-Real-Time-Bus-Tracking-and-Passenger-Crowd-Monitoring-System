package org.smartbus.chennai.lite;

import org.json.*;

final class MtcArrival {
    static final int NEAR=300;
    static final long NONE=Long.MAX_VALUE;

    // Map format 2 carries pairs of stop index and seconds from the GPS fix.
    static long earliest(JSONObject data,String working,int index,long now) throws JSONException {
        if(data.getInt("fmt")!=2 || !fresh(data.getLong("t"),now))
            throw new JSONException("Outdated live feed");
        JSONArray rows=data.getJSONArray("v");
        long best=NONE;
        for(int i=0;i<rows.length();i++){
            JSONArray v=rows.optJSONArray(i);
            if(v==null || !working.equals(v.optString(1)))continue;
            long fix=v.optLong(5,0);
            String flags=v.optString(6);
            JSONArray pairs=v.optJSONArray(7);
            if(!fresh(fix,now) || pairs==null || flags.contains("n") || flags.contains("p") || flags.contains("u"))continue;
            for(int j=0;j+1<pairs.length();j+=2){
                if(pairs.optInt(j,-1)!=index)continue;
                int delta=pairs.optInt(j+1,-1);
                long seconds=fix+delta-now;
                if(delta>=0 && seconds>=0 && seconds<=5400)best=Math.min(seconds,best);
            }
        }
        return best;
    }

    private static boolean fresh(long time,long now){
        return time>=now-180 && time<=now+30;
    }
}
