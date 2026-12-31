package org.smartbus.chennai.lite;

public class PairTest {
    public static void main(String[] args) throws Exception {
        Trip a=Trip.create("TEST 42",Trip.parseStops("First","Junction, Park","Last"));
        long time=System.currentTimeMillis();
        byte[] listing=a.advertise(time);
        assert Trip.read(listing,time+30000)==null;
        assert Trip.read(listing,time).matches("test42","","");
        assert Trip.read(listing,time).matches("","junction","LAST");
        assert !a.matches("","Park","Junction") && !a.matches("21","","");
        assert !a.matches("","First","First");
        byte[] data=a.encode(time,13.01,80.01,5,12);
        assert Trip.create(a.number,a.stops).decode(data,time)==null;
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
