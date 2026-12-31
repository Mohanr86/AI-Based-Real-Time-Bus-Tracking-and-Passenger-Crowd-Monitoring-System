package org.smartbus.chennai.lite;

public class PairTest {
    public static void main(String[] args) throws Exception {
        String code = Trip.generate();
        Trip a = new Trip(code), b = new Trip(code);
        long time = System.currentTimeMillis();
        byte[] data = a.encode(time, 13.01, 80.01, 5, 12);
        assert new Trip(Trip.generate()).decode(data,time) == null;
        assert b.decode(data,time+50000) == null;
        data[15] ^= 1;
        assert b.decode(data,time) == null;
        data[15] ^= 1;
        Trip.Alerts alerts = new Trip.Alerts();
        assert alerts.update(1100)==0 && alerts.update(980)==1 && alerts.update(500)==0;
        assert alerts.update(149)==2 && alerts.update(150)==0 && alerts.update(950)==0;
        try (Relay driver = new Relay(a.topic); Relay passenger = new Relay(b.topic)) {
            String host = args.length==0 ? Relay.HOST : args[0];
            int port = args.length==0 ? 8883 : Integer.parseInt(args[1]);
            passenger.open(host,port,true);
            driver.open(host,port,false);
            for (int i=0;i<12;i++) {
                if (i%3==0) driver.publish(data);
                byte[] message = passenger.poll();
                if (message==null) continue;
                Trip.Fix fix = b.decode(message,System.currentTimeMillis());
                assert fix!=null && fix.lat==13.01 && fix.lon==80.01 && fix.speed==5;
                assert b.decode(message,time)==null;
                System.out.println("PASS encrypted two-client GPS delivery, rejection checks and arrival thresholds");
                return;
            }
            throw new AssertionError("No fix received");
        }
    }
}
