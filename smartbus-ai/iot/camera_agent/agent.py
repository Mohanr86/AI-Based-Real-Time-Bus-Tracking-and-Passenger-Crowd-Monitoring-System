"""YOLOX raw COCO head, local inference only. Run one instance per door."""

import os, hashlib, time, uuid
from pathlib import Path
import numpy as np
import cv2
import onnxruntime as ort
import supervision as sv
import httpx


class Gate:
    def __init__(self, line=0.5, reverse=False):
        self.line = line
        self.reverse = reverse
        self.tracks = {}

    def update(self, people, frame):
        incoming = outgoing = 0
        self.tracks = {k: v for k, v in self.tracks.items() if frame - v[1] < 60}
        for key, y in people:
            if abs(y - self.line) < 0.035:
                continue
            side = y > self.line
            old = self.tracks.get(key)
            if old and old[0] != side:
                if side != self.reverse:
                    incoming += 1
                else:
                    outgoing += 1
            self.tracks[key] = (side, frame)
        return incoming, outgoing


def detect(net, frame, size):
    h, w = frame.shape[:2]
    scale = min(size / h, size / w)
    canvas = np.full((size, size, 3), 114, np.uint8)
    canvas[: int(h * scale), : int(w * scale)] = cv2.resize(
        frame, (int(w * scale), int(h * scale))
    )
    blob = canvas.transpose(2, 0, 1)[None].astype(np.float32)
    out = net.run(None, {net.get_inputs()[0].name: blob})[0][0]
    grids = []
    strides = []
    for stride in (8, 16, 32):
        n = size // stride
        grids.extend(np.indices((n, n))[::-1].reshape(2, -1).T)
        strides.extend([stride] * n * n)
    assert out.shape == (len(grids), 85), "Use raw YOLOX COCO output"
    scores = out[:, 4] * out[:, 5]
    keep = (scores > 0.12) & (np.argmax(out[:, 5:], axis=1) == 0)
    if not keep.any():
        return sv.Detections.empty()
    steps = np.array(strides)[keep, None] / scale
    centers = (out[keep, :2] + np.array(grids)[keep]) * steps
    half = np.exp(out[keep, 2:4]) * steps / 2
    return sv.Detections(
        xyxy=np.hstack((centers - half, centers + half)),
        confidence=scores[keep],
        class_id=np.zeros(sum(keep), dtype=int),
    ).with_nms(threshold=0.5)


def run():
    weights = Path(os.environ["ONNX"])
    if hashlib.sha256(weights.read_bytes()).hexdigest() != os.environ["MODEL_SHA256"]:
        raise ValueError("Weight checksum mismatch")
    providers = ["CPUExecutionProvider"]
    if os.getenv("GPU") == "1":
        providers.insert(0, "CUDAExecutionProvider")
    net = ort.InferenceSession(str(weights), providers=providers)
    camera = os.getenv("CAMERA", "0")
    tracker = sv.ByteTrack(track_activation_threshold=0.4)
    gate = Gate(float(os.getenv("LINE", ".5")), os.getenv("REVERSE") == "1")
    api = os.environ["API"]
    if not api.startswith(("https://", "http://127.0.0.1:")):
        raise ValueError("Use HTTPS")
    frames = 0
    last = 0
    cap = cv2.VideoCapture(int(camera) if camera.isdigit() else camera)
    with httpx.Client(
        headers={"Authorization": "Bearer " + os.environ["DEVICE_KEY"]}
    ) as client:
        while True:
            ok, image = cap.read()
            if not ok:
                cap.release()
                if os.getenv("DEVICE_ID"):
                    client.post(
                        api + "/api/v1/telemetry/alerts",
                        json=dict(
                            bus=int(os.environ["BUS"]),
                            device=int(os.environ["DEVICE_ID"]),
                            uid=str(uuid.uuid4()),
                            ts=time.time(),
                            code="camera_disconnected",
                        ),
                    ).raise_for_status()
                raise RuntimeError("Camera offline. Check and recalibrate.")
            frames += 1
            h, w = image.shape[:2]
            tracks = tracker.update_with_detections(
                detect(net, image, int(os.getenv("SIZE", "416")))
            )
            counts = gate.update(
                zip(
                    tracks.tracker_id, (tracks.xyxy[:, 1] + tracks.xyxy[:, 3]) / (2 * h)
                ),
                frames,
            )
            if any(counts) or time.time() - last > 20:
                last = time.time()
                payload = dict(
                    bus=int(os.environ["BUS"]),
                    ts=last,
                    uid=str(uuid.uuid4()),
                    boarded=counts[0],
                    alighted=counts[1],
                    confidence=float(tracks.confidence.mean()) if len(tracks) else None,
                )
                client.post(
                    api + "/api/v1/telemetry/passenger-count", json=payload
                ).raise_for_status()
            if os.getenv("DIAGNOSTIC") == "1":
                for box, key in zip(tracks.xyxy.astype(int), tracks.tracker_id):
                    cv2.rectangle(image, tuple(box[:2]), tuple(box[2:]), (0, 255, 0), 2)
                    cv2.putText(image, str(key), tuple(box[:2]), 0, 0.7, (0, 255, 0))
                cv2.line(
                    image,
                    (0, int(h * gate.line)),
                    (w, int(h * gate.line)),
                    (255, 0, 0),
                    2,
                )
                cv2.imshow("Authorized local diagnostic", image)
                if cv2.waitKey(1) == 27:
                    break


if __name__ == "__main__":
    run()
