"""
Dashboard percepta_patentYL — Control de acceso por patente.

Flujo:
  Pi (cam) → MQTT TLS → Edge (este script) → RunPod YOLO11 → OCR → match → barrera GPIO17

Layout 2x2:
  TL: Live stream MQTT (Pi)     TR: Captura original
  BL: Controles / Estado        BR: YOLO11 detecciones + resultado

Controles:
  c       Capturar frame y detectar patente (RunPod + OCR)
  p       Editar patente autorizada (modo texto, Enter confirma, Esc cancela)
  a       Abrir barrera manualmente
  z       Cerrar barrera manualmente
  s       Iniciar/detener stream del Pi
  +/-     Ajustar umbral de confianza
  r       Limpiar captura
  q/ESC   Salir

Uso:
  python dashboard.py [node_id] [cam_id]
  python dashboard.py node-fog-rp1 cam0
"""
import base64
import json
import os
import re
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

import cv2
import numpy as np
import paho.mqtt.client as mqtt

# ── Config ────────────────────────────────────────────────────────────────────
_HERE      = os.path.dirname(os.path.abspath(__file__))
_ENV_LOCAL = os.path.normpath(os.path.join(_HERE, "..", "..", "tpFinal_imp", "env.local"))
if not os.path.exists(_ENV_LOCAL):
    _ENV_LOCAL = os.path.normpath(os.path.join(_HERE, "..", "env.local"))

BROKER_HOST  = "percepta.visionsphere.cloud"
BROKER_PORT  = 8883
CA_CERT      = r"C:\Users\Usuario\.percepta\comm\mqtt\certs\ca.crt"
MQTT_USER    = "percepta"

SOURCE_NODE  = "node-fog-rp1"
CAM_ID       = "cam0"
TOPIC_BARRIER = "percepta/v1/node-fog-rp1/gpio/barrier"

DEFAULT_CONF = 0.15
JPEG_QUALITY = 85

RE_NUEVA = re.compile(r'([A-Z]{2})\s*(\d{3})\s*([A-Z]{2})')
RE_VIEJA = re.compile(r'([A-Z]{3})\s*(\d{3})')

PANEL_W = 640
PANEL_H = 360
DASH_W  = PANEL_W * 2
DASH_H  = PANEL_H * 2
FONT    = cv2.FONT_HERSHEY_SIMPLEX

# SSH Pi para control de stream
PI_SSH_KEY  = r"C:\Users\Usuario\.ssh\id_ed25519_rp1"
PI_HOST     = "ubuntu-2pi"
PI_USER     = "rp1"
CAM_STREAM_CMD = "nohup ~/.local/share/percepta/.venv/bin/python -u /home/rp1/cam_stream.py > /home/rp1/cam_stream.log 2>&1 &"
CAM_STOP_CMD   = "pkill -f cam_stream.py"

# ── EasyOCR — lazy init ───────────────────────────────────────────────────────
_ocr_reader = None
_ocr_lock   = threading.Lock()

def get_ocr():
    global _ocr_reader
    with _ocr_lock:
        if _ocr_reader is None:
            import easyocr
            _ocr_reader = easyocr.Reader(["en"], gpu=False, verbose=False)
    return _ocr_reader

def _preprocesar_crop(bgr: np.ndarray) -> np.ndarray:
    h, w = bgr.shape[:2]
    # Recortar 30% superior (header "ARGENTINA") y 10% inferior
    bgr = bgr[int(h * 0.30): int(h * 0.90), :]
    # Escalar 2x para mejorar OCR
    bgr = cv2.resize(bgr, (w * 2, bgr.shape[0] * 2), interpolation=cv2.INTER_CUBIC)
    # Pasar a escala de grises y umbralizar
    gray  = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    _, th = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return cv2.cvtColor(th, cv2.COLOR_GRAY2BGR)

def ocr_patente(crop_bgr: np.ndarray) -> str:
    try:
        proc    = _preprocesar_crop(crop_bgr)
        results = get_ocr().readtext(
            proc, detail=0, paragraph=False,
            allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 "
        )
        # Limpiar: solo A-Z y dígitos
        texto = re.sub(r'[^A-Z0-9]', '', "".join(results).upper())
        # Formato Mercosur: AA NNN AA
        m = RE_NUEVA.search(texto)
        if m:
            return f"{m.group(1)} {m.group(2)} {m.group(3)}"
        # Formato viejo: AAA NNN
        m = RE_VIEJA.search(texto)
        if m:
            return f"{m.group(1)} {m.group(2)}"
        return texto[:8] if texto else "---"
    except Exception:
        return "---"

def normalizar(texto: str) -> str:
    return re.sub(r'[^A-Z0-9]', '', texto.upper())


# ── Credenciales ──────────────────────────────────────────────────────────────

def _load_env() -> dict:
    env = {}
    for path in [_ENV_LOCAL]:
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, _, v = line.partition("=")
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env

def get_credentials():
    env      = _load_env()
    rp_token = env.get("API_TOKEN_RUNPOD", "")
    mqtt_pwd = env.get("MQTT_PASSWORD", "")
    endpoint = env.get("RUNPOD_PLATE_ENDPOINT_ID", "")
    if not rp_token: raise RuntimeError("API_TOKEN_RUNPOD no encontrado en env.local")
    if not mqtt_pwd: raise RuntimeError("MQTT_PASSWORD no encontrado en env.local")
    if not endpoint: raise RuntimeError("RUNPOD_PLATE_ENDPOINT_ID no encontrado en env.local")
    return rp_token, mqtt_pwd, endpoint


# ── MQTT helpers ──────────────────────────────────────────────────────────────

def construir_mqtt(password, client_id):
    c = mqtt.Client(client_id=client_id, protocol=mqtt.MQTTv311)
    c.username_pw_set(MQTT_USER, password)
    ctx = ssl.create_default_context(cafile=CA_CERT)
    ctx.check_hostname = False
    c.tls_set_context(ctx)
    c.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
    return c

def decodificar_frame(payload_bytes: bytes):
    try:
        p = json.loads(payload_bytes.decode("utf-8"))
        if p.get("tipo") != "frame":
            return None
        buf = base64.b64decode(p["datos"]["frame_b64"])
        return cv2.imdecode(np.frombuffer(buf, dtype=np.uint8), cv2.IMREAD_COLOR)
    except Exception:
        return None

def publicar_barrera(mqttc, accion: str):
    payload = json.dumps({"cmd": accion, "ts": time.time()})
    mqttc.publish(TOPIC_BARRIER, payload, qos=1)


# ── RunPod ────────────────────────────────────────────────────────────────────

def rp_detect(image_bgr, token, endpoint_id, conf=DEFAULT_CONF) -> dict:
    ok, buf = cv2.imencode(".jpg", image_bgr, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
    if not ok:
        return {"status": 0, "latency_ms": 0, "detections": [], "error": "encode fallo"}
    b64  = base64.b64encode(buf.tobytes()).decode("ascii")
    body = json.dumps({"input": {"image_base64": b64, "conf": conf}}).encode("utf-8")
    url  = f"https://api.runpod.ai/v2/{endpoint_id}/runsync"
    req  = urllib.request.Request(url, data=body,
           headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
           method="POST")
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            lat  = int((time.perf_counter() - t0) * 1000)
            data = json.loads(resp.read())
            dets = (data.get("output") or {}).get("detections") or []
            return {"status": resp.status, "latency_ms": lat, "detections": dets, "error": None}
    except urllib.error.HTTPError as e:
        lat = int((time.perf_counter() - t0) * 1000)
        try:    err = e.read().decode("utf-8", errors="replace")
        except: err = str(e)
        return {"status": e.code, "latency_ms": lat, "detections": [], "error": err[:200]}
    except Exception as ex:
        lat = int((time.perf_counter() - t0) * 1000)
        return {"status": 0, "latency_ms": lat, "detections": [], "error": str(ex)[:200]}


# ── Anotación ─────────────────────────────────────────────────────────────────

def annotate(frame, detections) -> np.ndarray:
    out = frame.copy()
    for d in detections:
        x1, y1, x2, y2 = d["bbox_xyxy"]
        x1, y1 = max(0, min(x1, out.shape[1]-1)), max(0, min(y1, out.shape[0]-1))
        x2, y2 = max(0, min(x2, out.shape[1]-1)), max(0, min(y2, out.shape[0]-1))
        if x2 <= x1 or y2 <= y1: continue
        match  = d.get("match")
        color  = (50, 220, 80) if match else (80, 80, 220) if match is False else (50, 220, 80)
        texto  = d.get("texto", "")
        label  = f"{texto}  {d.get('score',0):.2f}" if texto else f"patente {d.get('score',0):.2f}"
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        cv2.putText(out, label, (x1, max(20, y1-6)), FONT, 0.55, color, 2, cv2.LINE_AA)
    return out


# ── SSH Pi — control stream ───────────────────────────────────────────────────

def ssh_pi(cmd: str):
    try:
        subprocess.Popen(
            ["ssh", "-i", PI_SSH_KEY, "-o", "IdentitiesOnly=yes",
             "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=8",
             f"{PI_USER}@{PI_HOST}", cmd],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        return True
    except Exception:
        return False


# ── Worker de inferencia ──────────────────────────────────────────────────────

def run_inference(cap_id, frame_bgr, token, endpoint_id, conf,
                  patente_autorizada, assets_root, ori_path,
                  captured_at, mqttc, shared, lock):
    result = rp_detect(frame_bgr, token, endpoint_id, conf)
    dets   = result["detections"]
    h, w   = frame_bgr.shape[:2]

    textos   = []
    veredicto = None

    for det in dets:
        x1, y1, x2, y2 = det["bbox_xyxy"]
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        if x2 > x1 and y2 > y1:
            crop  = frame_bgr[y1:y2, x1:x2]
            texto = ocr_patente(crop)
        else:
            texto = "---"
        textos.append(texto)
        det["texto"] = texto

        if patente_autorizada:
            match = normalizar(texto) == normalizar(patente_autorizada)
            det["match"] = match
            if match:
                veredicto = "ACCESO PERMITIDO"
                publicar_barrera(mqttc, "open")
            elif veredicto is None:
                veredicto = "ACCESO DENEGADO"
                publicar_barrera(mqttc, "close")

    proc = annotate(frame_bgr, dets)

    # Guardar
    proc_dir  = os.path.join(assets_root, "processed")
    os.makedirs(proc_dir, exist_ok=True)
    proc_path = os.path.join(proc_dir, f"screen_{cap_id:03d}.jpeg")
    cv2.imwrite(proc_path, proc, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])

    try:
        with open(os.path.join(assets_root, "captures.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({
                "capture_id": cap_id, "captured_at": captured_at,
                "n_detecciones": len(dets), "textos": textos,
                "veredicto": veredicto, "rp_status": result["status"],
                "latency_ms": result["latency_ms"]
            }, ensure_ascii=False) + "\n")
    except OSError:
        pass

    if result["status"] == 200:
        scores = [round(d.get("score", 0), 2) for d in dets]
        msg = f"screen_{cap_id:03d} | {len(dets)} patentes | {result['latency_ms']}ms | scores={scores}"
    else:
        msg = f"screen_{cap_id:03d} | HTTP {result['status']} | {(result['error'] or '')[:60]}"

    with lock:
        shared["processed"]       = proc
        shared["worker_status"]   = "idle"
        shared["rp_status"]       = result["status"]
        shared["latency_ms"]      = result["latency_ms"]
        shared["detection_count"] = len(dets)
        shared["patentes_texto"]  = textos
        shared["veredicto"]       = veredicto
        shared["message"]         = msg


# ── Paneles ───────────────────────────────────────────────────────────────────

def _panel_base(title):
    p = np.full((PANEL_H, PANEL_W, 3), 22, dtype=np.uint8)
    cv2.rectangle(p, (0, 0), (PANEL_W-1, 27), (40, 40, 40), -1)
    cv2.putText(p, title, (10, 19), FONT, 0.50, (220, 220, 220), 1, cv2.LINE_AA)
    return p

def fit_panel(image, title) -> np.ndarray:
    p = _panel_base(title)
    if image is not None:
        h, w   = image.shape[:2]
        scale  = min(PANEL_W/w, (PANEL_H-28)/h)
        rw, rh = max(1, int(w*scale)), max(1, int(h*scale))
        r      = cv2.resize(image, (rw, rh), interpolation=cv2.INTER_AREA)
        y      = 28 + (PANEL_H-28-rh)//2
        x      = (PANEL_W-rw)//2
        p[y:y+rh, x:x+rw] = r
    return p

def controls_panel(state) -> np.ndarray:
    p    = _panel_base("Controles / Estado")
    c_g  = (50, 200, 80)
    c_r  = (80, 80, 220)
    c_w  = (210, 210, 210)
    c_y  = (60, 200, 220)

    rp_st   = state["rp_status"]
    c_rp    = c_g if rp_st == 200 else c_r if isinstance(rp_st, int) else c_w
    mqtt_ok    = state.get("mqtt_ok", False)
    c_mqtt     = c_g if mqtt_ok else c_r
    stream_act = state.get("fps_mqtt", 0) > 0.5  # activo si recibe frames

    # Veredicto
    veredicto = state.get("veredicto")
    c_ver     = c_g if veredicto == "ACCESO PERMITIDO" else c_r if veredicto == "ACCESO DENEGADO" else c_w

    # Patente autorizada (con cursor si en modo edición)
    pat_auth = state.get("patente_autorizada", "")
    if state.get("edit_mode"):
        pat_display = f"> {state.get('edit_buffer', '')}|"
        c_pat = c_y
    else:
        pat_display = f"  {pat_auth or '(no configurada)'}"
        c_pat = c_g if pat_auth else c_w

    lineas = [
        (f"MQTT: {'conectado' if mqtt_ok else 'sin señal'}  fps={state.get('fps_mqtt',0):.1f}", c_mqtt),
        (f"stream Pi: {'activo' if stream_act else 'sin frames'}  (s=SSH start/stop)", c_g if stream_act else c_r),
        ("", c_w),
        ("c  detectar  |  p  editar patente  |  r  limpiar", c_w),
        ("a  abrir barrera  |  z  cerrar barrera", c_w),
        ("s  iniciar/detener stream  |  +/-  conf  |  q  salir", c_w),
        ("", c_w),
        (f"conf: {state.get('conf', DEFAULT_CONF):.2f}  |  RunPod: {rp_st}  {state['latency_ms']}ms", c_rp),
        (f"patentes detectadas: {state['detection_count']}", c_rp),
        (f"OCR: {', '.join(state.get('patentes_texto', [])) or '---'}", c_y),
        (f"Patente autorizada:", c_w),
        (pat_display, c_pat),
        ("", c_w),
        (veredicto or state["message"][:60], c_ver if veredicto else c_w),
    ]

    y = 36
    for texto, col in lineas:
        cv2.putText(p, texto, (10, y), FONT, 0.42, col, 1, cv2.LINE_AA)
        y += 22
    return p

def compose(live, original, processed, state) -> np.ndarray:
    tl = fit_panel(live,      f"Live MQTT — {state['topic']}")
    tr = fit_panel(original,  "Captura original")
    bl = controls_panel(state)
    br = fit_panel(processed, "YOLO11 patentes (RunPod)")
    return np.vstack((np.hstack((tl, tr)), np.hstack((bl, br))))


# ── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    node  = sys.argv[1] if len(sys.argv) > 1 else SOURCE_NODE
    cam   = sys.argv[2] if len(sys.argv) > 2 else CAM_ID
    topic = f"percepta/v1/{node}/frame/{cam}"

    try:
        rp_token, mqtt_pwd, endpoint_id = get_credentials()
    except RuntimeError as e:
        print(f"ERROR: {e}")
        return 1

    assets_root = os.path.join(_HERE, "assets_patentYL")
    ori_dir     = os.path.join(assets_root, "original")
    os.makedirs(ori_dir, exist_ok=True)

    nums = [int(f[7:-5]) for f in os.listdir(ori_dir)
            if f.startswith("screen_") and f.endswith(".jpeg") and f[7:-5].isdigit()]
    cap_count = max(nums, default=0)

    # ── MQTT suscriptor ───────────────────────────────────────────────────────
    lock         = threading.Lock()
    ultimo_frame = [None]
    fps_ts       = [time.time()]
    fps_cnt      = [0]
    fps_actual   = [0.0]
    mqtt_ok      = [False]

    def on_connect(client, userdata, flags, rc):
        if rc == 0:
            client.subscribe(topic, qos=0)
            with lock: mqtt_ok[0] = True

    def on_message(client, userdata, msg):
        frame = decodificar_frame(msg.payload)
        if frame is None: return
        with lock:
            ultimo_frame[0] = frame
            fps_cnt[0] += 1
            ahora = time.time()
            if ahora - fps_ts[0] >= 1.0:
                fps_actual[0] = fps_cnt[0] / (ahora - fps_ts[0])
                fps_cnt[0]    = 0
                fps_ts[0]     = ahora

    mqttc = construir_mqtt(mqtt_pwd, "percepta-patentYL-dash")
    mqttc.on_connect = on_connect
    mqttc.on_message = on_message
    mqttc.loop_start()

    # ── Estado ────────────────────────────────────────────────────────────────
    conf_val = [DEFAULT_CONF]

    state = {
        "topic":             topic,
        "cap_count":         cap_count,
        "worker_status":     "idle",
        "rp_status":         "-",
        "latency_ms":        0,
        "detection_count":   0,
        "message":           "Listo. Pi debe estar streaming (s para iniciar).",
        "processed":         None,
        "mqtt_ok":           False,
        "fps_mqtt":          0.0,
        "conf":              DEFAULT_CONF,
        "patente_autorizada": "",
        "patentes_texto":    [],
        "veredicto":         None,
        "edit_mode":         False,
        "edit_buffer":       "",
        "stream_on":         False,
    }
    original = None

    WIN = "percepta_patentYL — Control de acceso"
    cv2.namedWindow(WIN, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WIN, DASH_W, DASH_H)

    try:
        while True:
            with lock:
                live                  = ultimo_frame[0]
                state["mqtt_ok"]      = mqtt_ok[0]
                state["fps_mqtt"]     = fps_actual[0]
                state["cap_count"]    = cap_count
                state["conf"]         = conf_val[0]
                dash = compose(live, original, state.get("processed"), state)

            cv2.imshow(WIN, dash)
            key = cv2.waitKey(33) & 0xFF

            if key == 255:
                continue

            # ── Modo edición de patente autorizada ────────────────────────────
            if state["edit_mode"]:
                if key == 13:   # Enter
                    with lock:
                        state["patente_autorizada"] = state["edit_buffer"].strip().upper()
                        state["edit_mode"]   = False
                        state["veredicto"]   = None
                        state["message"]     = f"Patente autorizada: {state['patente_autorizada']}"
                elif key == 27:  # Esc
                    with lock:
                        state["edit_mode"]  = False
                        state["edit_buffer"] = state["patente_autorizada"]
                elif key == 8:   # Backspace
                    with lock:
                        state["edit_buffer"] = state["edit_buffer"][:-1]
                elif 32 <= key <= 126:
                    with lock:
                        if len(state["edit_buffer"]) < 10:
                            state["edit_buffer"] += chr(key).upper()
                continue

            # ── Teclas normales ───────────────────────────────────────────────
            if key in (27, ord("q")):
                break

            if key == ord("p"):
                with lock:
                    state["edit_mode"]   = True
                    state["edit_buffer"] = state["patente_autorizada"]
                continue

            if key == ord("r"):
                with lock:
                    original = None
                    state["processed"]       = None
                    state["rp_status"]       = "-"
                    state["latency_ms"]      = 0
                    state["detection_count"] = 0
                    state["patentes_texto"]  = []
                    state["veredicto"]       = None
                    state["message"]         = "Dashboard limpiado."
                continue

            if key == ord("a"):
                publicar_barrera(mqttc, "open")
                with lock: state["message"] = "Barrera: ABIERTA (manual)"
                continue

            if key == ord("z"):
                publicar_barrera(mqttc, "close")
                with lock: state["message"] = "Barrera: CERRADA (manual)"
                continue

            if key == ord("s"):
                if not state["stream_on"]:
                    ok = ssh_pi(CAM_STREAM_CMD)
                    with lock:
                        state["stream_on"] = ok
                        state["message"]   = "Stream Pi iniciado." if ok else "Error iniciando stream SSH."
                else:
                    ssh_pi(CAM_STOP_CMD)
                    with lock:
                        state["stream_on"] = False
                        state["message"]   = "Stream Pi detenido."
                continue

            if key in (ord("+"), ord("=")):
                with lock:
                    conf_val[0]  = min(round(conf_val[0] + 0.05, 2), 0.95)
                    state["message"] = f"conf → {conf_val[0]:.2f}"
                continue

            if key == ord("-"):
                with lock:
                    conf_val[0]  = max(round(conf_val[0] - 0.05, 2), 0.05)
                    state["message"] = f"conf → {conf_val[0]:.2f}"
                continue

            if key == ord("c"):
                with lock:
                    if state["worker_status"] != "idle":
                        state["message"] = "Inferencia en curso, espera."
                        continue
                    frame_actual = ultimo_frame[0]
                    if frame_actual is None:
                        state["message"] = "Sin frame MQTT disponible."
                        continue
                    cap_count  += 1
                    captured_at = datetime.now(timezone.utc).isoformat()
                    original    = frame_actual.copy()
                    ori_path    = os.path.join(ori_dir, f"screen_{cap_count:03d}.jpeg")
                    cv2.imwrite(ori_path, original, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
                    pat_auth    = state["patente_autorizada"]
                    state["worker_status"]   = "running"
                    state["rp_status"]       = "pending"
                    state["latency_ms"]      = 0
                    state["detection_count"] = 0
                    state["patentes_texto"]  = []
                    state["veredicto"]       = None
                    state["message"]         = f"Enviando screen_{cap_count:03d} a RunPod..."

                threading.Thread(
                    target=run_inference,
                    args=(cap_count, original, rp_token, endpoint_id, conf_val[0],
                          pat_auth, assets_root, ori_path, captured_at,
                          mqttc, state, lock),
                    daemon=True,
                ).start()

    finally:
        mqttc.loop_stop()
        mqttc.disconnect()
        cv2.destroyAllWindows()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
