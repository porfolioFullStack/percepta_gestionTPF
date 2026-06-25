import os

_HERE = os.path.dirname(os.path.abspath(__file__))

def _find_env() -> str:
    candidates = [
        os.path.normpath(os.path.join(_HERE, "..", "env.local")),
        os.path.normpath(os.path.join(_HERE, "..", "..", "tpFinal_imp", "env.local")),
    ]
    for p in candidates:
        if os.path.exists(p):
            return p
    raise FileNotFoundError("env.local no encontrado en rutas conocidas")

def _parse(path: str) -> dict:
    env = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, _, v = line.partition("=")
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


class Config:
    def __init__(self, node: str = "node-fog-rp1", cam: str = "cam0"):
        env = _parse(_find_env())

        self.rp_token    = env.get("API_TOKEN_RUNPOD", "")
        self.mqtt_pwd    = env.get("MQTT_PASSWORD", "")
        self.endpoint_id = env.get("RUNPOD_PLATE_ENDPOINT_ID", "")

        missing = [k for k, v in [
            ("API_TOKEN_RUNPOD",           self.rp_token),
            ("MQTT_PASSWORD",              self.mqtt_pwd),
            ("RUNPOD_PLATE_ENDPOINT_ID",   self.endpoint_id),
        ] if not v]
        if missing:
            raise RuntimeError(f"Faltan en env.local: {', '.join(missing)}")

        # MQTT broker
        self.broker_host = "percepta.visionsphere.cloud"
        self.broker_port = 8883
        self.ca_cert     = r"C:\Users\Usuario\.percepta\comm\mqtt\certs\ca.crt"
        self.mqtt_user   = "percepta"

        # Nodo y cámara
        self.node = node
        self.cam  = cam

        # Pi SSH
        self.pi_ssh_key = r"C:\Users\Usuario\.ssh\id_ed25519_rp1"
        self.pi_host    = "ubuntu-2pi"
        self.pi_user    = "rp1"

        # RunPod
        self.default_conf = 0.15
        self.jpeg_quality = 85

        # Almacenamiento local
        self.assets_dir = os.path.join(_HERE, "assets_patentYL")

    @property
    def frame_topic(self) -> str:
        return f"percepta/v1/{self.node}/frame/{self.cam}"

    @property
    def barrier_topic(self) -> str:
        return f"percepta/v1/{self.node}/gpio/barrier"

    @property
    def barrier_ack_topic(self) -> str:
        return f"percepta/v1/{self.node}/gpio/barrier/ack"

    @property
    def cmd_topic(self) -> str:
        return f"percepta/v1/{self.node}/cmd"
