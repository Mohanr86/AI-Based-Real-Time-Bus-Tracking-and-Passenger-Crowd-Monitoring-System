package org.smartbus.chennai.lite;

import java.io.*;
import java.util.*;

public class CatalogTest {
    public static void main(String[] args) throws Exception {
        Chennai c=new Chennai(new FileInputStream("assets/chennai.tsv"),new FileInputStream("assets/paths.tsv"));
        List<Chennai.Route> routes=c.find("21 g","","");
        assert routes.size()==6;
        Chennai.Route first=routes.get(0);
        assert first.ends().equals("Island Ground → Kilambakkam Bus Terminus"):first.ends();
        assert c.find("","high court","Kilambakkam").contains(first);
        assert !c.find("","Kilambakkam","high court").contains(first);
        assert c.find("","Island","").contains(first);
        assert c.find("","Kilambakkam","").contains(first);
        assert c.find("#115","","").contains(first);
        assert c.find("","","").isEmpty();
        assert c.find("invalid","Island","Kilambakkam").isEmpty();
        Set<String> numbers=new HashSet<>();
        int missing=0;
        for(Chennai.Route r:c.routes){
            numbers.add(r.number);
            assert r.stops.length>=2;
            if(!c.paths.containsKey(r.shape))missing++;
        }
        assert numbers.size()==1121;
        for(String encoded:c.paths.values()){
            double[][] path=PolylineDecoder.decode(encoded);
            for(double[] p:path)assert p[0]>11 && p[0]<15 && p[1]>78 && p[1]<82;
            assert Double.isFinite(Chennai.km(path));
        }
        double km=Chennai.km(PolylineDecoder.decode(c.paths.get(first.shape)));
        assert km>25 && km<90:km;
        System.out.println("PASS "+c.routes.size()+" patterns, "+c.paths.size()+" paths, "+missing+" without geometry. 21G km "+km);
    }
}
