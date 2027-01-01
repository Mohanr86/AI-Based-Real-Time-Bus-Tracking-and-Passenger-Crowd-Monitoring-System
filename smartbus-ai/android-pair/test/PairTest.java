package org.smartbus.chennai.lite;

public class PairTest {
    public static void main(String[] args) throws Exception {
        Trip a=Trip.create("TEST 42",Trip.parseStops("First","Junction, Park","Last"),new double[]{13,80,13.01,80,13.02,80,13.03,80});
        long time=System.currentTimeMillis();
        Progress p=new Progress(a.pins);
        p.update(time,13,80,10);
        assert p.near==0 && p.seconds[1]==112 && p.seconds[3]==334;
        p.update(time+3000,13.011,80,10);
        assert p.passed==2 && p.seconds[2]==101;
        p.update(time+6000,13.012,80,0);
        assert p.seconds[2]==-1;
        p.update(time+9000,13.013,80.1,8);
        assert p.offRoute && p.seconds[3]==-1;
        a.configure("SOUTH 4",1,0);
        a.mark(0,1);
        a.mark(1,2);
        a.obstruction(true,true,time);
        byte[] listing=a.advertise(time,13,80);
        Trip decoded=Trip.read(listing,time);
        assert decoded.matches("south4","","") && decoded.matches("","Last","");
        assert decoded.shift==1 && decoded.kind==0 && decoded.liveLat==13 && decoded.liveLon==80;
        assert decoded.passed==1 && decoded.skipped==2 && decoded.blockedUntil==time+300000;
        Trip.Fix update=decoded.decode(a.encode(time,13,80,2,5),time);
        assert update.skipped==2 && update.passed==1 && update.blockedUntil==time+300000;
        a.reset();
        assert a.skipped==0 && a.passed==0 && a.blockedUntil==0;
        assert java.util.Arrays.equals(a.pins,Trip.read(listing,time).pins);
        listing[listing.length-78]^=1;
        assert Trip.read(listing,time)==null;
        listing[listing.length-78]^=1;
        assert Trip.read(listing,time+30000)==null;
        assert Trip.read(listing,time).matches("test42","","");
        assert Trip.read(listing,time).matches("","junction","LAST");
        assert !a.matches("","Park","Junction") && !a.matches("21","","");
        assert !a.matches("","First","First");
        byte[] data=a.encode(time,13.01,80.01,5,12);
        assert Trip.create(a.number,a.stops,a.pins).decode(data,time)==null;
        assert a.decode(data,time+50000)==null;
        data[15]^=1;
        assert a.decode(data,time)==null;
        data[15]^=1;
        Trip.Alerts alerts=new Trip.Alerts();
        assert alerts.update(1100)==0 && alerts.update(980)==1 && alerts.update(500)==0;
        assert alerts.update(149)==2 && alerts.update(150)==0;
        if (args.length>0) return;
        String directory="smartbus/integration/"+java.util.UUID.randomUUID();
        try (Relay driver=new Relay(a.topic);Relay search=new Relay(directory)) {
            search.open(Relay.HOST,8883,true);
            driver.open(Relay.HOST,8883,false);
            Trip found=null;
            for(int i=0;i<10 && found==null;i++){
                driver.publish(directory,listing);
                byte[] raw=search.poll();
                if(raw!=null) found=Trip.read(raw,System.currentTimeMillis());
            }
            assert found!=null && found.matches("42","First","Last");
            try(Relay passenger=new Relay(found.topic)) {
                passenger.open(Relay.HOST,8883,true);
                for(int i=0;i<10;i++){
                    driver.publish(data);
                    byte[] raw=passenger.poll();
                    if(raw==null) continue;
                    Trip.Fix fix=found.decode(raw,System.currentTimeMillis());
                    assert fix!=null && fix.lat==13.01 && fix.lon==80.01 && fix.speed==5;
                    assert found.decode(raw,time)==null;
                    System.out.println("PASS: discovery, direction, signed location and alerts");
                    return;
                }
            }
            throw new AssertionError("No GPS");
        }
    }
}
