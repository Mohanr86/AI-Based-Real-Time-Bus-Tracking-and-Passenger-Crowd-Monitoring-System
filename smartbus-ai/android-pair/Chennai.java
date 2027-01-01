package org.smartbus.chennai.lite;

import java.io.*;
import java.util.*;

final class Chennai {
    static String key(String s) {
        return s.toLowerCase(Locale.ROOT).replaceAll("[\\p{P}\\s]+","");
    }
    static final class Stop {
        final String name, key;
        final double lat, lon;
        Stop(String[] f) {
            name=f[2]; key=key(name);
            lat=Double.parseDouble(f[3]); lon=Double.parseDouble(f[4]);
        }
    }
    static final class Route {
        final String number, key, shape;
        final Stop[] stops;
        Route(String[] f, Map<String,Stop> byId) {
            number=f[1]; key=key(number); shape=f[2];
            String[] ids=f[3].split(",");
            stops=new Stop[ids.length];
            for(int i=0;i<ids.length;i++) stops[i]=Objects.requireNonNull(byId.get(ids[i]));
        }
        String ends() {return stops[0].name+" → "+stops[stops.length-1].name;}
        boolean matches(String a,String b) {
            boolean boarded=a.isEmpty();
            for(Stop s:stops) {
                if(boarded && s.key.contains(b)) return true;
                if(s.key.contains(a)) boarded=true;
            }
            return false;
        }
    }
    final List<Route> routes=new ArrayList<>();
    final Map<String,String> paths=new HashMap<>();
    Chennai(InputStream catalog,InputStream geometry) throws IOException {
        Map<String,Stop> byId=new HashMap<>();
        try(BufferedReader rows=new BufferedReader(new InputStreamReader(catalog,"UTF-8"));
            BufferedReader lines=new BufferedReader(new InputStreamReader(geometry,"UTF-8"))) {
            String line;
            while((line=rows.readLine())!=null) {
                String[] f=line.split("\t");
                if(f[0].equals("S")) byId.put(f[1],new Stop(f));
                else routes.add(new Route(f,byId));
            }
            while((line=lines.readLine())!=null) {
                int i=line.indexOf('\t');
                paths.put(line.substring(0,i),line.substring(i+1));
            }
        }
    }
    List<Route> find(String number,String from,String to) {
        String n=key(number), a=key(from), b=key(to);
        List<Route> hits=new ArrayList<>();
        boolean code=number.trim().startsWith("#");
        if(n.isEmpty() && a.isEmpty() && b.isEmpty())return hits;
        for(Route r:routes)
            if((code?key(r.shape.substring(4)).equals(n):n.isEmpty() || r.key.equals(n)) &&
                (a.isEmpty() || b.isEmpty()?contains(r,a+b):r.matches(a,b))) hits.add(r);
        return hits;
    }
    private boolean contains(Route route,String key){
        for(Stop stop:route.stops)if(stop.key.contains(key))return true;
        return false;
    }
    static double km(double[][] road) {
        double m=0;
        for(int i=1;i<road.length;i++) {
            double[] a=road[i-1],b=road[i];
            m+=DistanceCalculator.distance(a[0],a[1],b[0],b[1]);
        }
        return m/1000;
    }
}
