"""Accelerated, synthetic GPS on route 21G, only in the disposable recording build."""
from pathlib import Path
import json

path=Path("/tmp/pair-client/MtcWatch.java")
source=path.read_text()
rows=[l.strip().split("\t") for l in Path("android-pair/assets/chennai.tsv").read_text().splitlines()]
stops={r[1]:[r[1],r[2],float(r[3]),float(r[4])] for r in rows if r[0]=="S"}
route=[stops[i] for i in next(r[3] for r in rows if r[2]=="shp_115").split(",")]
data=json.dumps({"115":{"d":[{"s":route}]}},separators=(",",":"))
mock='''
    private static int polls;
    private static Reader open(String path) throws Exception {
        String route=ROUTE_DATA;
        if(path.startsWith("data/"))return new StringReader(route);
        JSONArray stops=new JSONObject(route).getJSONObject("115").getJSONArray("d").getJSONObject(0).getJSONArray("s");
        long now=System.currentTimeMillis()/1000;
        int index=Math.max(0,Math.min(5,polls++-1));
        JSONArray pos=stops.getJSONArray(index), times=new JSONArray();
        for(int i=index+1;i<stops.length();i++)times.put(i).put((i-index)*75);
        JSONArray vehicle=new JSONArray().put("T222").put("115").put(pos.getDouble(2)).put(pos.getDouble(3)).put(0).put(now).put("").put(times);
        JSONArray other=new JSONArray().put("A111").put("115").put(13.07277).put(80.28558).put(0).put(now).put("").put(new JSONArray().put(7).put(90));
        return new StringReader(new JSONObject().put("fmt",2).put("t",now).put("v",new JSONArray().put(other).put(vehicle)).toString());
    }
'''.replace("ROUTE_DATA",json.dumps(data))
path.write_text((source[:source.index("    private static Reader open(")]+mock+source[source.index("    // Resolve"):]).replace("},0,30,TimeUnit.SECONDS);","},0,5,TimeUnit.SECONDS);"))
