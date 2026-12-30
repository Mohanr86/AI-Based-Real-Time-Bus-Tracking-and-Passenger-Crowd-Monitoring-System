"""Single-device MQTT bridge. Commit validated packets to disk before QoS 1 acknowledgment."""

import logging
import os
import sqlite3
import threading
import time
import httpx
import paho.mqtt.client as mqtt
from pydantic import ValidationError
from backend.app.schemas import Fix, Delta, DevicePulse, DeviceFault

SENSORS = {"gps": ("gps", Fix), "occupancy": ("passenger-count", Delta)}
STATUS = {"heartbeat": ("heartbeat", DevicePulse), "alerts": ("alerts", DeviceFault)}
log = logging.getLogger("smartbus.bridge")


class Queue:
    def __init__(self, path, bus, kind, device):
        self.path = path
        self.bus = bus
        self.device = device
        self.scope = f"{bus}:{kind}:{device}"
        self.topics = {
            f"smartbus/{bus}/{suffix}": value
            for suffix, value in {kind: SENSORS[kind], **STATUS}.items()
        }
        with self.connect() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS pending (scope TEXT, uid TEXT, endpoint TEXT, body TEXT, ts REAL, PRIMARY KEY(scope,uid))"
            )

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def accept(self, topic, payload, retained=False):
        if retained or len(payload) > 2048 or topic not in self.topics:
            return False
        endpoint, schema = self.topics[topic]
        try:
            packet = schema.model_validate_json(payload)
        except ValidationError:
            return False
        if (
            packet.bus != self.bus
            or getattr(packet, "device", self.device) != self.device
        ):
            return False
        if not -5 <= time.time() - packet.ts <= 90:
            return False
        if isinstance(packet, Delta) and packet.initial is not None:
            return False
        with self.connect() as db:
            db.execute(
                "INSERT OR IGNORE INTO pending VALUES(?,?,?,?,?)",
                (
                    self.scope,
                    str(packet.uid),
                    endpoint,
                    packet.model_dump_json(),
                    packet.ts,
                ),
            )
        return True

    def flush_one(self, client):
        with self.connect() as db:
            db.execute("DELETE FROM pending WHERE ts<?", (time.time() - 90,))
            row = db.execute(
                "SELECT uid,endpoint,body FROM pending WHERE scope=? ORDER BY ts,rowid LIMIT 1",
                (self.scope,),
            ).fetchone()
        if not row:
            return False
        uid, endpoint, body = row
        response = client.post("telemetry/" + endpoint, content=body)
        if response.status_code in (408, 429) or response.status_code >= 500:
            response.raise_for_status()
        if not response.is_success:
            log.warning(
                "Discarded %s packet after HTTP %s", endpoint, response.status_code
            )
        with self.connect() as db:
            db.execute("DELETE FROM pending WHERE scope=? AND uid=?", (self.scope, uid))
        return True


def deliver(queue, client, stop):
    delay = 1
    while not stop.is_set():
        try:
            if not queue.flush_one(client):
                stop.wait(0.5)
            delay = 1
        except (httpx.HTTPError, sqlite3.Error) as exc:
            log.warning("Retrying after %s in %d seconds", type(exc).__name__, delay)
            stop.wait(delay)
            delay = min(30, delay * 2)


def main():
    env = os.environ
    if not env["API"].startswith("https://"):
        raise ValueError("HTTPS required")
    os.umask(0o077)
    q = Queue(
        env.get("QUEUE_DB", "bridge.db"),
        int(env["BUS"]),
        env["KIND"],
        int(env["DEVICE_ID"]),
    )
    c = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id="bridge-" + q.scope,
        clean_session=False,
        manual_ack=True,
    )
    c.tls_set(ca_certs=env["CA_FILE"])
    c.username_pw_set(env["MQTT_USER"], env["MQTT_PASSWORD"])

    def connect(client, userdata, flags, code, properties):
        if code == 0:
            client.subscribe([(topic, 1) for topic in q.topics])

    def message(client, userdata, msg):
        q.accept(msg.topic, msg.payload, msg.retain)
        if msg.qos:
            client.ack(msg.mid, msg.qos)

    c.on_connect = connect
    c.on_message = message
    c.reconnect_delay_set(1, 60)
    c.connect_async(env["BROKER"], 8883)
    stop = threading.Event()
    with httpx.Client(
        base_url=env["API"].rstrip("/") + "/api/v1/",
        headers={
            "Authorization": "Bearer " + env["DEVICE_KEY"],
            "Content-Type": "application/json",
        },
    ) as api:
        sender = threading.Thread(target=deliver, args=(q, api, stop), daemon=True)
        sender.start()
        try:
            c.loop_forever(retry_first_connection=True)
        finally:
            stop.set()
            sender.join()
            c.disconnect()


if __name__ == "__main__":
    main()
