"""
Cliente RunPod Serverless para detección de patentes con YOLO11.
Responsabilidad única: encodear imagen, llamar al endpoint, devolver detecciones.
"""
import base64
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

import cv2
import numpy as np

from config import Config


@dataclass
class Deteccion:
    label:    str
    score:    float
    bbox:     tuple   # (x1, y1, x2, y2) enteros
    texto:    str = ""   # OCR, se rellena luego
    match:    bool | None = None


@dataclass
class ResultadoInferencia:
    ok:          bool
    status:      int | str
    latency_ms:  int
    detecciones: list[Deteccion] = field(default_factory=list)
    error:       str = ""


class RunPodClient:
    def __init__(self, cfg: Config):
        self._token    = cfg.rp_token
        self._endpoint = cfg.endpoint_id
        self._quality  = cfg.jpeg_quality

    def detectar(self, image_bgr: np.ndarray, conf: float) -> ResultadoInferencia:
        ok, buf = cv2.imencode(".jpg", image_bgr,
                               [cv2.IMWRITE_JPEG_QUALITY, self._quality])
        if not ok:
            return ResultadoInferencia(ok=False, status=0, latency_ms=0,
                                       error="error al encodear imagen")

        b64  = base64.b64encode(buf.tobytes()).decode("ascii")
        body = json.dumps({"input": {"image_base64": b64, "conf": conf}}).encode()
        url  = f"https://api.runpod.ai/v2/{self._endpoint}/runsync"
        req  = urllib.request.Request(
            url, data=body,
            headers={"Authorization": f"Bearer {self._token}",
                     "Content-Type": "application/json"},
            method="POST",
        )
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                lat  = int((time.perf_counter() - t0) * 1000)
                data = json.loads(resp.read())
                raw  = (data.get("output") or {}).get("detections") or []
                dets = [_parsear(d, image_bgr.shape) for d in raw]
                return ResultadoInferencia(ok=True, status=resp.status,
                                           latency_ms=lat, detecciones=dets)
        except urllib.error.HTTPError as e:
            lat = int((time.perf_counter() - t0) * 1000)
            try:    err = e.read().decode("utf-8", errors="replace")[:200]
            except: err = str(e)
            return ResultadoInferencia(ok=False, status=e.code,
                                       latency_ms=lat, error=err)
        except Exception as ex:
            lat = int((time.perf_counter() - t0) * 1000)
            return ResultadoInferencia(ok=False, status=0,
                                       latency_ms=lat, error=str(ex)[:200])


def _parsear(raw: dict, shape: tuple) -> Deteccion:
    h, w = shape[:2]
    x1, y1, x2, y2 = raw.get("bbox_xyxy", [0, 0, 0, 0])
    bbox = (
        max(0, min(int(x1), w - 1)),
        max(0, min(int(y1), h - 1)),
        max(0, min(int(x2), w - 1)),
        max(0, min(int(y2), h - 1)),
    )
    return Deteccion(
        label=raw.get("label", "patente"),
        score=float(raw.get("score", 0)),
        bbox=bbox,
    )
