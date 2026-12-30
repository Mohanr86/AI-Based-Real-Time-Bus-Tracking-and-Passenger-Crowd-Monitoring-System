"""One TLS MQTT account and one scoped API key per vehicle sensor."""

import os, json, ssl
import paho.mqtt.client as mqtt
import httpx

env = os.environ
bus = int(env["BUS"])
kind = env["KIND"]
path = {"gps": "gps", "occupancy": "passenger-count"}[kind]
topic = f"smartbus/{bus}/{kind}"


def connect(client, userdata, flags, code, properties):
    if code == 0:
        client.subscribe(topic, qos=1)


def message(client, userdata, msg):
    if msg.topic != topic or msg.retain or len(msg.payload) > 2048:
        return
    try:
        packet = json.loads(msg.payload)
        if packet["bus"] != bus:
            return
        result = httpx.post(
            env["API"] + "/api/v1/telemetry/" + path,
            json=packet,
            headers={"Authorization": "Bearer " + env["DEVICE_KEY"]},
        )
        print("Delivery", result.status_code, flush=True)
    except (ValueError, KeyError, TypeError, httpx.HTTPError) as e:
        print(type(e).__name__, flush=True)


if __name__ == "__main__":
    if not env["API"].startswith("https://"):
        raise ValueError("HTTPS required")
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    c.tls_set(ca_certs=env["CA_FILE"], cert_reqs=ssl.CERT_REQUIRED)
    c.username_pw_set(env["MQTT_USER"], env["MQTT_PASSWORD"])
    c.on_connect = connect
    c.on_message = message
    c.reconnect_delay_set(1, 60)
    c.connect_async(env["BROKER"], 8883)
    c.loop_forever(retry_first_connection=True)
