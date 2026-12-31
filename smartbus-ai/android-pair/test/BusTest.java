package org.smartbus.chennai.lite;

import org.json.*;
import java.util.*;

public class BusTest {
    static JSONArray row(String id,String code,long time,String flags,int stop,int delta){
        return new JSONArray().put(id).put(code).put(13.07777).put(80.28201).put(0)
            .put(time).put(flags).put(new JSONArray().put(stop).put(delta));
    }
    public static void main(String[] args)throws Exception{
        if(args.length>0){
            JSONObject data=new JSONObject(new String(System.in.readAllBytes(),"UTF-8"));
            long now=System.currentTimeMillis()/1000;
            JSONObject routes=data.getJSONObject("routes");
            int tested=0;
            for(String code:routes.keySet()){
                JSONArray raw=routes.getJSONObject(code).getJSONArray("d").getJSONObject(0).getJSONArray("s");
                List<Chennai.Stop> stops=new ArrayList<>();
                for(int i=0;i<raw.length();i++){
                    JSONArray s=raw.getJSONArray(i);
                    stops.add(new Chennai.Stop(new String[]{"","",s.getString(1),s.get(2).toString(),s.get(3).toString()}));
                }
                for(MtcBus bus:MtcBus.list(data,code,now)){
                    if(bus.next(stops,now).contains("unavailable"))continue;
                    assert !bus.position(stops).isEmpty();
                    Timeline timeline=new Timeline(stops,stops.size()-1);
                    timeline.accept(bus);
                    for(int i=0;i<stops.size();i++)assert !timeline.eta(i,now,true).isEmpty();
                    tested++;
                }
            }
            System.out.println("::notice::Real vehicles with GPS and upcoming stop ETA rendered: "+tested);
            assert tested>0;
            return;
        }
        long now=1800000000;
        JSONArray rows=new JSONArray().put(row("A","115",now,"",0,20))
            .put(row("B","115",now-30,"",1,330)).put(row("C","116",now,"",1,5))
            .put(row("D","115",now-181,"",1,290)).put(row("E","115",now,"p",1,20))
            .put(row("B","115",now-100,"",0,111));
        JSONObject data=new JSONObject().put("v",rows).put("fmt",2).put("t",now);
        List<MtcBus> found=MtcBus.list(data,"115",now);
        assert found.size()==2;
        MtcBus selected=found.get(1);
        assert selected.id.equals("B");
        List<Chennai.Stop> stops=Arrays.asList(new Chennai.Stop(new String[]{"","","Island Ground","13.07777","80.28201"}),
            new Chennai.Stop(new String[]{"","","High Court","13.0848","80.2833"}));
        assert selected.position(stops).equals("0 m from Island Ground");
        assert selected.next(stops,now).contains("High Court");
        assert selected.next(stops,now).endsWith("5 min");
        assert selected.next(stops,now+301).contains("unavailable");
        assert MtcBus.list(data,"115",now+160).size()==1;
        System.out.println("PASS: vehicle identity, direction, GPS, next stop, ETA, stale and missing vehicles");
    }
}
