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
    static final String[] SHIFTS={"Morning","Evening"};
    static final String[] TYPES={"College","School","Company","Public","Passenger backup"};
    String code;
    int shift,kind=3;
    volatile int passed,skipped;
    volatile long blockedUntil;
    double liveLat=Double.NaN,liveLon=Double.NaN;

    void configure(String code,int shift,int kind){
        if(shift<0 || shift>=SHIFTS.length || kind<0 || kind>=TYPES.length)throw new IllegalArgumentException();
        this.code=label(code,16);
        this.shift=shift;
        this.kind=kind;
    }
    String service(){return code+" · "+TYPES[kind]+" · "+SHIFTS[shift];}
    synchronized void mark(int stop,int state){
        if(stop<0 || stop>=stops.length || state<0 || state>2)throw new IllegalArgumentException();
        int flag=1<<stop;
        passed=(passed&~flag)|(state==1?flag:0);
        skipped=(skipped&~flag)|(state==2?flag:0);
    }
    synchronized void reset(){passed=skipped=0;blockedUntil=0;}
    synchronized void obstruction(boolean on,boolean auto,long now){
        blockedUntil=on?(auto?now+300000:Long.MAX_VALUE):0;
    }
    private static void validate(int passed,int skipped,long until,int count){
        if((passed&skipped)!=0 || ((passed|skipped)>>>count)!=0 || until<0)throw new IllegalArgumentException();
    }
    private void writeStatus(DataOutputStream out)throws IOException{
        out.writeShort(passed);out.writeShort(skipped);out.writeLong(blockedUntil);
    }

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
        this.number=label(number,16);code=this.number;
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
        String q=matchKey(bus).replace(" ","");
        if (!matchKey(number).replace(" ","").contains(q) && !matchKey(code).replace(" ","").contains(q)) return false;
        String a=matchKey(from), b=matchKey(to);
        if(a.isEmpty() || b.isEmpty()){
            for(String stop:stops)if(matchKey(stop).contains(a+b))return true;
            return false;
        }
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
        return advertise(time,Double.NaN,Double.NaN);
    }
    synchronized byte[] advertise(long time,double lat,double lon) throws GeneralSecurityException,IOException {
        ByteArrayOutputStream buf=new ByteArrayOutputStream();
        DataOutputStream out=new DataOutputStream(buf);
        out.writeByte(3); out.writeLong(time);
        byte[] id=identity.getEncoded();
        out.writeShort(id.length); out.write(id);
        out.writeUTF(number); out.writeByte(stops.length);
        for (String stop:stops) out.writeUTF(stop);
        for(double coord:pins) out.writeInt((int)Math.round(coord*1000000));
        out.writeUTF(code);out.writeByte(shift);out.writeByte(kind);
        out.writeDouble(lat);out.writeDouble(lon);writeStatus(out);
        return sign(buf);
    }
    static Trip read(byte[] raw, long now) {
        try {
            DataInputStream in=new DataInputStream(new ByteArrayInputStream(raw));
            int version=in.readUnsignedByte();if(version!=1 && version!=3)return null;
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
            Trip t=new Trip(number,stops,pins,time,key,null);
            if(version==3){
                t.configure(in.readUTF(),in.readUnsignedByte(),in.readUnsignedByte());
                t.liveLat=in.readDouble();t.liveLon=in.readDouble();
                if(!(Double.isNaN(t.liveLat)&&Double.isNaN(t.liveLon)) &&
                    !(Math.abs(t.liveLat)<=90 && Math.abs(t.liveLon)<=180))return null;
                t.passed=in.readUnsignedShort();t.skipped=in.readUnsignedShort();t.blockedUntil=in.readLong();
                validate(t.passed,t.skipped,t.blockedUntil,count);
            }
            return check(raw,in,key)?t:null;
        } catch (IOException | GeneralSecurityException | RuntimeException invalid) { return null; }
    }
    synchronized byte[] encode(long time,double lat,double lon,float speed,float accuracy) throws GeneralSecurityException,IOException {
        ByteArrayOutputStream buf=new ByteArrayOutputStream();
        DataOutputStream out=new DataOutputStream(buf);
        out.writeByte(4); out.writeLong(time); out.writeDouble(lat); out.writeDouble(lon);
        out.writeFloat(speed); out.writeFloat(accuracy);writeStatus(out);
        return sign(buf);
    }
    static final class Fix {
        final long time;
        final double lat,lon;
        final float speed,accuracy;
        int passed,skipped;long blockedUntil;
        Fix(DataInputStream in) throws IOException {
            time=in.readLong(); lat=in.readDouble(); lon=in.readDouble();
            speed=in.readFloat(); accuracy=in.readFloat();
        }
    }
    Fix decode(byte[] raw,long now) {
        try {
            DataInputStream in=new DataInputStream(new ByteArrayInputStream(raw));
            int version=in.readUnsignedByte();if(version!=2 && version!=4)return null;
            Fix fix=new Fix(in);
            if(version==4){
                fix.passed=in.readUnsignedShort();fix.skipped=in.readUnsignedShort();fix.blockedUntil=in.readLong();
                validate(fix.passed,fix.skipped,fix.blockedUntil,stops.length);
            }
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
