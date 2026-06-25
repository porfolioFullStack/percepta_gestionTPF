"""
Suscripción MQTT de frames desde la Pi.
Reconexión automática transparente — el dashboard no necesita saber si la red cayó.
"""
import base64
import json
import ssl
import threading
import time

import cv2
import numpy as np
import paho.mqtt.client as mqtt

from config import Config


class MQTTStream:
    def __init__(self, cfg: Config):
        self._cfg            = cfg
        self._lock           = threading.Lock()
        self._frame          = None
        self._fps            = 0.0
        self._cnt            = 0
        self._ts             = time.time()
        self._ok             = False
        self._client         = None
        self.on_barrier_ack  = None   # callback(data: dict)

    # ── API pública ───────────────────────────────────────────────────────────

    def start(self):
        c = mqtt.Client(client_id="percepta-stream-sub", protocol=mqtt.MQTTv311)
        c.username_pw_set(self._cfg.mqtt_user, self._cfg.mqtt_pwd)
        ctx = ssl.create_default_context(cafile=self._cfg.ca_cert)
        ctx.check_hostname = False
        c.tls_set_context(ctx)
        c.reconnect_delay_set(min_delay=1, max_delay=30)
        c.on_connect    = self._on_connect
        c.on_disconnect = self._on_disconnect
        c.on_message    = self._on_message
        c.connect(self._cfg.broker_host, self._cfg.broker_port, keepalive=60)
        c.loop_start()
        self._client = c

    def stop(self):
        if self._client:
            self._client.loop_stop()
            self._client.disconnect()

    def get_frame(self) -> np.ndarray | None:
        with self._lock:
            return self._frame.copy() if self._frame is not None else None

    def publish(self, topic: str, payload: str, qos: int = 1):
        if self._client:
            self._client.publish(topic, payload, qos=qos)

    @property
    def fps(self) -> float:
        with self._lock:
            return self._fps

    @property
    def connected(self) -> bool:
        with self._lock:
            return self._ok

    # ── Callbacks MQTT ────────────────────────────────────────────────────────

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            client.subscribe(self._cfg.frame_topic, qos=0)
            client.subscribe(self._cfg.barrier_ack_topic, qos=1)
            with self._lock:
                self._ok = True

    def _on_disconnect(self, client, userdata, rc):
        with self._lock:
            self._ok = False
        # paho + reconnect_delay_set reconecta automáticamente

    def _on_message(self, client, userdata, msg):
        if msg.topic == self._cfg.barrier_ack_topic:
            try:
                data = json.loads(msg.payload)
                if self.on_barrier_ack:
                    self.on_barrier_ack(data)
            except Exception:
                pass
            return
        frame = _decodificar(msg.payload)
        if frame is None:
            return
        with self._lock:
            self._frame = frame
            self._cnt  += 1
            ahora = time.time()
            if ahora - self._ts >= 1.0:
                self._fps = self._cnt / (ahora - self._ts)
                self._cnt = 0
                self._ts  = ahora


def _decodificar(payload: bytes) -> np.ndarray | None:
    try:
        p   = json.loads(payload.decode("utf-8"))
        if p.get("tipo") != "frame":
            return None
        buf = base64.b64decode(p["datos"]["frame_b64"])
        return cv2.imdecode(np.frombuffer(buf, dtype=np.uint8), cv2.IMREAD_COLOR)
    except Exception:
        return None
