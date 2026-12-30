"""Exercise Mosquitto TLS and topic ACLs with temporary credentials."""

import subprocess as sp, tempfile, secrets, time, threading
from pathlib import Path
import paho.mqtt.client as mqtt


def run(*args):
    return sp.check_output(args, text=True).strip()


def verify(root, port, password):
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv5)
    client.tls_set(str(root / "server.pem"))
    client.username_pw_set("test", password)
    ack = threading.Event()
    reasons = []

    def published(c, ud, mid, reason, properties):
        reasons.append(reason.is_failure)
        ack.set()

    client.on_publish = published
    for _ in range(40):
        try:
            client.connect("127.0.0.1", port)
            break
        except (ConnectionError, OSError):
            time.sleep(0.25)
    else:
        raise RuntimeError("Broker not ready")
    client.loop_start()
    try:
        for topic in ["1/gps", "1/heartbeat", "1/alerts", "1/occupancy", "2/gps"]:
            ack.clear()
            client.publish(f"smartbus/{topic}", "{}", qos=1)
            assert ack.wait(5)
        assert reasons == [False, False, False, True, True], reasons
    finally:
        client.disconnect()
        client.loop_stop()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp) / "broker"
        root.mkdir()
        root.chmod(0o755)  # Private parent remains 0700 outside the container.
        password = secrets.token_hex(20)
        run(
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "1",
            "-subj",
            "/CN=localhost",
            "-addext",
            "subjectAltName=IP:127.0.0.1",
            "-keyout",
            str(root / "server.key"),
            "-out",
            str(root / "server.pem"),
        )
        (root / "acl").write_text(
            "user test\ntopic write smartbus/1/gps\ntopic write smartbus/1/heartbeat\ntopic write smartbus/1/alerts\n"
        )
        (root / "passwords").write_text("test:" + password + "\n")
        image = "eclipse-mosquitto:2"
        run(
            "docker",
            "run",
            "--rm",
            "-v",
            f"{root}:/run/broker",
            "--entrypoint",
            "mosquitto_passwd",
            image,
            "-U",
            "/run/broker/passwords",
        )
        for path in root.iterdir():
            path.chmod(0o644)
        conf = Path("infrastructure/mosquitto.conf").resolve()
        cid = run(
            "docker",
            "run",
            "-d",
            "-p",
            "127.0.0.1::8883",
            "-v",
            f"{conf}:/mosquitto/config/mosquitto.conf:ro",
            "-v",
            f"{root}:/run/broker:ro",
            image,
        )
        try:
            verify(
                root, int(run("docker", "port", cid, "8883").split(":")[-1]), password
            )
            print("PASS: TLS and per-bus publish ACL")
        except Exception:
            print(run("docker", "logs", cid))
            raise
        finally:
            run("docker", "rm", "-f", cid)
