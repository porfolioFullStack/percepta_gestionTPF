import json, ssl, time, os
import paho.mqtt.client as mqtt
from servo import Servo

BROKER    = "percepta.visionsphere.cloud"
PORT      = 8883
CA_CERT   = os.path.join(os.path.dirname(__file__), "certs", "ca.crt")
TOPIC_CMD = "percepta/v1/node-fog-rp1/gpio/barrier"

def get_password():
    env = os.path.join(os.path.dirname(__file__), "env.local")
    with open(env) as f:
        for line in f:
            if line.startswith("MQTT_PASSWORD="):
                return line.split("=", 1)[1].strip()
    raise RuntimeError("MQTT_PASSWORD no encontrado en env.local")

servo = Servo()
print("Servo OK")

def on_connect(client, userdata, flags, rc):
    if rc == 0:
        client.subscribe(TOPIC_CMD, qos=0)
        print("Suscrito")

def on_message(client, userdata, msg):
    try:
        cmd = json.loads(msg.payload).get("cmd", "")
        if cmd == "open":
            servo.open()
            print("Servo: ABIERTO")
        elif cmd == "close":
            servo.close()
            print("Servo: CERRADO")
    except Exception as e:
        print(f"Error: {e}")

pwd = get_password()
c = mqtt.Client(client_id="percepta-barrier-listener", protocol=mqtt.MQTTv311)
c.username_pw_set("percepta", pwd)
ctx = ssl.create_default_context(cafile=CA_CERT)
ctx.check_hostname = False
c.tls_set_context(ctx)
c.reconnect_delay_set(min_delay=2, max_delay=30)
c.on_connect = on_connect
c.on_message = on_message
c.connect(BROKER, PORT, keepalive=60)
c.loop_start()
print("Listener iniciado")

while True:
    time.sleep(60)
