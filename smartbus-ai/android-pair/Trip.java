package org.smartbus.chennai.lite;

import java.io.*;
import java.util.*;
import java.security.*;
import java.security.spec.*;

// Public routes are self-reported. A per-trip key binds later fixes to a selected listing.
final class Trip {
    static final String DIRECTORY = "smartbus/chennai/v4/running";
    final String number, topic;
    final String[] stops;
    final double[] pins;
    final long announced;
    final PublicKey identity;
    private final PrivateKey signer;
    private long lastTime;

    static String clean(String s) {
        return s.trim().replaceAll("\\s+", " ");
    }
    static String label(String value, int limit) {
        String text = clean(value);
        if (text.isEmpty() || text.length()>limit || !text.matches("[\\p{L}\\p{M}\\p{N} .()&/'_-]+"))
            throw new IllegalArgumentException("Invalid name");
        return text;
    }
    static String[] parseStops(String from, String via, String to) {
        String[] names = (from + "," + (via.trim().isEmpty() ? "" : via+",") + to).split(",",-1);
        if (names.length<2 || names.length>16) throw new IllegalArgumentException();
        for (int i=0;i<names.length;i++) names[i]=label(names[i],36);
        if (names[0].equalsIgnoreCase(names[names.length-1])) throw new IllegalArgumentException();
        return names;
    }
    static Trip create(String number, String[] stops, double[] pins) throws GeneralSecurityException {
        KeyPairGenerator km = KeyPairGenerator.getInstance("EC");
        km.initialize(new ECGenParameterSpec("secp256r1"));
        KeyPair pair=km.generateKeyPair();
        return new Trip(number,stops,pins,System.currentTimeMillis(),pair.getPublic(),pair.getPrivate());
    }
    private Trip(String number,String[] stops,double[] pins,long time,PublicKey id,PrivateKey privateKey) throws GeneralSecurityException {
        this.number=label(number,16);
        this.stops=stops.clone();
        if (stops.length<2 || stops.length>16) throw new IllegalArgumentException();
        for (int i=0;i<stops.length;i++) this.stops[i]=label(stops[i],36);
        if(pins.length!=2*stops.length) throw new IllegalArgumentException();
        this.pins=pins.clone();
        for(int i=0;i<pins.length;i+=2) {
            if(!(Math.abs(pins[i])<=85 && Math.abs(pins[i+1])<=180)) throw new IllegalArgumentException();
            if(i>0 && pins[i]==pins[i-2] && pins[i+1]==pins[i-1]) throw new IllegalArgumentException();
        }
        identity=id;
        signer=privateKey;
        announced=time;
        StringBuilder name=new StringBuilder("smartbus/chennai/v4/gps/");
        for (byte v: MessageDigest.getInstance("SHA-256").digest(identity.getEncoded()))
            name.append(String.format(Locale.ROOT,"%02x",v&255));
        topic=name.toString();
    }
    String route() {StringBuilder line=new StringBuilder(stops[0]); for(int i=1;i<stops.length;i++) line.append(" → ").append(stops[i]); return line.toString();}
    String shortId() {return topic.substring(topic.length()-6).toUpperCase(Locale.ROOT);}
    private static String matchKey(String text) {return clean(text).toLowerCase(Locale.ROOT);}
    boolean matches(String bus, String from, String to) {
        if (!matchKey(number).replace(" ","").contains(matchKey(bus).replace(" ",""))) return false;
        String a=matchKey(from), b=matchKey(to);
        for (int i=0;i<stops.length-1;i++) {
            if (!matchKey(stops[i]).contains(a)) continue;
            for (int j=i+1;j<stops.length;j++) if (matchKey(stops[j]).contains(b)) return true;
        }
        return false;
    }
    private byte[] sign(ByteArrayOutputStream data) throws GeneralSecurityException,IOException {
        Signature signature=Signature.getInstance("SHA256withECDSA");
        signature.initSign(signer);
        signature.update(data.toByteArray());
        data.write(signature.sign());
        return data.toByteArray();
    }
    private static boolean check(byte[] raw, DataInputStream in,PublicKey key) throws GeneralSecurityException,IOException {
        Signature signature=Signature.getInstance("SHA256withECDSA");
        signature.initVerify(key);
        int len=raw.length-in.available();
        signature.update(raw,0,len);
        return signature.verify(raw,len,in.available());
    }
    byte[] advertise(long time) throws GeneralSecurityException,IOException {
        ByteArrayOutputStream buf=new ByteArrayOutputStream();
        DataOutputStream out=new DataOutputStream(buf);
        out.writeByte(1); out.writeLong(time);
        byte[] id=identity.getEncoded();
        out.writeShort(id.length); out.write(id);
        out.writeUTF(number); out.writeByte(stops.length);
        for (String stop:stops) out.writeUTF(stop);
        for(double coord:pins) out.writeInt((int)Math.round(coord*1000000));
        return sign(buf);
    }
    static Trip read(byte[] raw, long now) {
        try {
            DataInputStream in=new DataInputStream(new ByteArrayInputStream(raw));
            if (in.readUnsignedByte()!=1) return null;
            long time=in.readLong();
            if (time<now-25000 || time>now+5000 || in.readUnsignedShort()!=91) return null;
            byte[] id=new byte[91];
            in.readFully(id);
            PublicKey key=KeyFactory.getInstance("EC").generatePublic(new X509EncodedKeySpec(id));
            String number=in.readUTF();
            int count=in.readUnsignedByte();
            if(count<2 || count>16) return null;
            String[] stops=new String[count];
            for (int i=0;i<count;i++) stops[i]=in.readUTF();
            double[] pins=new double[count*2];
            for(int i=0;i<pins.length;i++) pins[i]=in.readInt()/1000000.0;
            if(!check(raw,in,key)) return null;
            return new Trip(number,stops,pins,time,key,null);
        } catch (IOException | GeneralSecurityException | RuntimeException invalid) { return null; }
    }
    byte[] encode(long time,double lat,double lon,float speed,float accuracy) throws GeneralSecurityException,IOException {
        ByteArrayOutputStream buf=new ByteArrayOutputStream();
        DataOutputStream out=new DataOutputStream(buf);
        out.writeByte(2); out.writeLong(time); out.writeDouble(lat); out.writeDouble(lon);
        out.writeFloat(speed); out.writeFloat(accuracy);
        return sign(buf);
    }
    static final class Fix {
        final long time;
        final double lat,lon;
        final float speed,accuracy;
        Fix(DataInputStream in) throws IOException {
            time=in.readLong(); lat=in.readDouble(); lon=in.readDouble();
            speed=in.readFloat(); accuracy=in.readFloat();
        }
    }
    Fix decode(byte[] raw,long now) {
        try {
            DataInputStream in=new DataInputStream(new ByteArrayInputStream(raw));
            if(in.readUnsignedByte()!=2) return null;
            Fix fix=new Fix(in);
            if (fix.time<=lastTime || fix.time<now-45000 || fix.time>now+10000 ||
                !(Math.abs(fix.lat)<=90 && Math.abs(fix.lon)<=180 && fix.accuracy>=0 &&
                fix.accuracy<=80 && fix.speed>=-1 && fix.speed<150) || !check(raw,in,identity)) return null;
            lastTime=fix.time;
            return fix;
        } catch (IOException | GeneralSecurityException | RuntimeException invalid) {return null;}
    }
    static final class Alerts {
        private int stage;
        int update(float distance) {
            int next = distance <= 150 ? 2 : distance <= 1000 ? 1 : 0;
            if (next <= stage) return 0;
            stage = next;
            return next;
        }
    }
}
