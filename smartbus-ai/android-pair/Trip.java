package org.smartbus.chennai.lite;

import java.nio.ByteBuffer;
import java.security.*;
import java.util.Locale;
import javax.crypto.*;
import javax.crypto.spec.*;

final class Trip {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final String ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789";
    private final SecretKeySpec key;
    final String topic;
    private long lastTime = 0;

    static String generate() {
        StringBuilder code = new StringBuilder();
        for (int i = 0; i < 24; i++) code.append(ALPHABET.charAt(RANDOM.nextInt(32)));
        return code.toString();
    }

    static String normalize(String code) {
        return code.replaceAll("[-\\s]", "").toUpperCase(Locale.ROOT);
    }

    static boolean valid(String code) {
        return code.matches("[" + ALPHABET + "]{24}");
    }

    Trip(String code) throws GeneralSecurityException {
        if (!valid(code)) throw new IllegalArgumentException();
        MessageDigest hash = MessageDigest.getInstance("SHA-256");
        key = new SecretKeySpec(hash.digest(("gps-v1:" + code).getBytes(java.nio.charset.StandardCharsets.US_ASCII)), 0, 16, "AES");
        StringBuilder name = new StringBuilder("smartbus/pair/v1/");
        for (byte v : hash.digest(("room-v1:" + code).getBytes(java.nio.charset.StandardCharsets.US_ASCII)))
            name.append(String.format(Locale.ROOT, "%02x", v & 255));
        topic = name.toString();
    }

    byte[] encode(long time, double lat, double lon, float speed, float accuracy) throws GeneralSecurityException {
        byte[] body = ByteBuffer.allocate(32).putLong(time).putDouble(lat).putDouble(lon)
            .putFloat(speed).putFloat(accuracy).array();
        byte[] iv = new byte[12];
        RANDOM.nextBytes(iv);
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key, new GCMParameterSpec(128, iv));
        return ByteBuffer.allocate(60).put(iv).put(cipher.doFinal(body)).array();
    }

    static final class Fix {
        final long time;
        final double lat, lon;
        final float speed, accuracy;
        Fix(ByteBuffer buf) {
            time = buf.getLong();
            lat = buf.getDouble();
            lon = buf.getDouble();
            speed = buf.getFloat();
            accuracy = buf.getFloat();
        }
    }

    Fix decode(byte[] data, long now) {
        if (data.length != 60) return null;
        try {
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.DECRYPT_MODE, key, new GCMParameterSpec(128, data, 0, 12));
            Fix fix = new Fix(ByteBuffer.wrap(cipher.doFinal(data, 12, 48)));
            if (fix.time <= lastTime || fix.time < now - 45000 || fix.time > now + 10000 ||
                !(Math.abs(fix.lat) <= 90 && Math.abs(fix.lon) <= 180 &&
                  fix.accuracy >= 0 && fix.accuracy <= 80 && fix.speed >= -1 && fix.speed < 150)) return null;
            lastTime = fix.time;
            return fix;
        } catch (GeneralSecurityException invalid) { return null; }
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
