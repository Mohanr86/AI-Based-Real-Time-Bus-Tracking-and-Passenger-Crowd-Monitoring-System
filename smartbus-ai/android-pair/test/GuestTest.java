package org.smartbus.chennai.lite;
import java.util.Base64;
public class GuestTest {
    public static void main(String[] args) throws Exception {
        Trip trip=Trip.create("TEST",new String[]{"First","Last"},new double[]{13,80,13.1,80.2});
        System.out.println(Base64.getEncoder().encodeToString(trip.identity.getEncoded()));
        System.out.flush();
        try(Relay channel=new Relay(trip.topic)){
            channel.open(Relay.HOST,8883,false);
            for(int n=0;n<60;n++){
                channel.publish(trip.encode(System.currentTimeMillis(),13.01,80.01,5,10));
                Thread.sleep(1500);
            }
        }
    }
}
