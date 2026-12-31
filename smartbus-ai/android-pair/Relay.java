package org.smartbus.chennai.lite;

import java.io.*;
import java.net.*;
import java.util.UUID;
import javax.net.ssl.*;

// MQTT 3.1.1 clean sessions, non-retained QoS 0 packets, one exact topic.
final class Relay implements Closeable {
    static final String HOST = "broker.emqx.io";
    private final String topic;
    private final Socket transport = new Socket();
    private DataInputStream in;
    private DataOutputStream out;
    private long lastWrite, lastRead;

    Relay(String topic) { this.topic = topic; }

    void open(String host, int port, boolean subscribe) throws IOException {
        transport.connect(new InetSocketAddress(host, port), 9000);
        transport.setSoTimeout(12000);
        SSLSocketFactory factory = (SSLSocketFactory) SSLSocketFactory.getDefault();
        SSLSocket socket = (SSLSocket) factory.createSocket(transport, host, port, true);
        SSLParameters params = socket.getSSLParameters();
        params.setEndpointIdentificationAlgorithm("HTTPS");
        socket.setSSLParameters(params);
        socket.startHandshake();
        in = new DataInputStream(new BufferedInputStream(socket.getInputStream()));
        out = new DataOutputStream(socket.getOutputStream());
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        DataOutputStream data = new DataOutputStream(buffer);
        data.writeUTF("MQTT");
        data.writeByte(4);
        data.writeByte(2);
        data.writeShort(40);
        data.writeUTF("sb" + UUID.randomUUID().toString().replace("-", "").substring(0,20));
        send(0x10, buffer.toByteArray());
        if (in.readInt() != 0x20020000) throw new IOException("Connect refused");
        if (subscribe) {
            buffer.reset();
            data.writeShort(1);
            data.writeUTF(topic);
            data.writeByte(0);
            send(0x82, buffer.toByteArray());
            if (in.readInt() != 0x90030001 || in.readUnsignedByte() != 0)
                throw new IOException("Subscribe refused");
        }
        lastRead = System.nanoTime();
        socket.setSoTimeout(1000);
    }

    private void send(int type, byte[] data) throws IOException {
        out.write(type);
        int size = data.length;
        while (size >= 128) {
            out.write(128 | (size & 127));
            size >>>= 7;
        }
        out.write(size);
        out.write(data);
        out.flush();
    }

    void publish(byte[] payload) throws IOException { publish(topic,payload); }

    void publish(String destination, byte[] payload) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        DataOutputStream data = new DataOutputStream(buffer);
        data.writeUTF(destination);
        data.write(payload);
        send(0x30, buffer.toByteArray());
    }

    byte[] poll() throws IOException {
        long now = System.nanoTime();
        if (now - lastRead > 45000000000L) throw new IOException("Heartbeat lost");
        if (lastWrite == 0 || now - lastWrite > 18000000000L) {
            send(0xc0, new byte[0]);
            lastWrite = now;
        }
        int type;
        try { type = in.readUnsignedByte(); }
        catch (SocketTimeoutException idle) { return null; }
        int length = in.readUnsignedByte();
        if (length >= 128) length = (length & 127) + 128 * in.readUnsignedByte();
        if (length > 2048) throw new IOException("Oversized packet");
        byte[] packet = new byte[length];
        in.readFully(packet);
        lastRead = System.nanoTime();
        if (type != 0x30) return null;
        DataInputStream body = new DataInputStream(new ByteArrayInputStream(packet));
        if (!topic.equals(body.readUTF()) || body.available() == 0) return null;
        byte[] result = new byte[body.available()];
        body.readFully(result);
        return result;
    }

    public void close() throws IOException { transport.close(); }
}
