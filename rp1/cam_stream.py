import base64, json, ssl, sys, time, signal, os
import cv2
import paho.mqtt.client as mqtt

BROKER   = "percepta.visionsphere.cloud"
PORT     = 8883
CA_CERT  = os.path.join(os.path.dirname(__file__), "certs", "ca.crt")
USER     = "percepta"
TOPIC    = "percepta/v1/node-fog-rp1/frame/cam0"
NODE_ID  = "node-fog-rp1"
FPS      = 5
CAM_IDX  = 0
CALIDAD  = 70

def get_password():
    env = os.path.join(os.path.dirname(__file__), "env.local")
    try:
        with open(env) as f:
            for line in f:
                if line.startswith("MQTT_PASSWORD="):
                    return line.split("=", 1)[1].strip().strip('"')
    except FileNotFoundError:
        pass
    raise RuntimeError("MQTT_PASSWORD no encontrado en env.local")

password = get_password()
client = mqtt.Client(client_id="percepta-stream-pi", protocol=mqtt.MQTTv311)
client.username_pw_set(USER, password)
ctx = ssl.create_default_context(cafile=CA_CERT)
ctx.check_hostname = False
client.tls_set_context(ctx)
client.connect(BROKER, PORT, keepalive=60)
client.loop_start()
print(f"[STREAM] Conectado a {BROKER}:{PORT} -> {TOPIC}", flush=True)

cap = cv2.VideoCapture(CAM_IDX)
if not cap.isOpened():
    print(f"[STREAM] ERROR: no se pudo abrir camara {CAM_IDX}", flush=True)
    sys.exit(1)

intervalo = 1.0 / FPS
corriendo = True

def stop(sig, frame):
    global corriendo
    corriendo = False

signal.signal(signal.SIGINT, stop)
signal.signal(signal.SIGTERM, stop)

n = 0
while corriendo:
    t0 = time.time()
    ret, frame = cap.read()
    if not ret:
        time.sleep(0.1)
        continue
    h, w = frame.shape[:2]
    if w > 640:
        scale = 640 / w
        frame = cv2.resize(frame, (640, int(h * scale)))
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, CALIDAD])
    if not ok:
        continue
    payload = {
        "tipo": "frame",
        "nodo_origen": NODE_ID,
        "timestamp": time.time(),
        "datos": {
            "frame_b64": base64.b64encode(buf.tobytes()).decode("ascii"),
            "fuente": str(CAM_IDX),
            "alto": frame.shape[0],
            "ancho": frame.shape[1],
        },
        "firma": None,
    }
    client.publish(TOPIC, json.dumps(payload), qos=0)
    n += 1
    if n % 25 == 0:
        print(f"[STREAM] {n} frames publicados", flush=True)
    elapsed = time.time() - t0
    resto = intervalo - elapsed
    if resto > 0:
        time.sleep(resto)

cap.release()
client.loop_stop()
client.disconnect()
print(f"[STREAM] Finalizado. {n} frames publicados.", flush=True)
