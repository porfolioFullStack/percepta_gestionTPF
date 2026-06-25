"""
Controlador general de la Raspberry Pi desde el Edge.

Responsabilidades:
  - Barrera:  abrir / cerrar GPIO17 (pin físico 11) vía MQTT
  - Stream:   iniciar / detener cam_stream.py vía SSH
  - Extensible: cualquier otro GPIO o comando futuro se agrega aquí

El dashboard no conoce topics MQTT ni comandos SSH — solo llama a este módulo.
"""
import json
import subprocess
import time
import uuid

from config import Config
from stream import MQTTStream


class PiController:
    def __init__(self, cfg: Config, stream: MQTTStream):
        self._cfg    = cfg
        self._stream = stream   # usa el publisher del stream para no abrir 2ª conexión

    # ── Barrera GPIO17 ────────────────────────────────────────────────────────

    def abrir_barrera(self) -> str:
        return self._publicar_barrier("open")

    def cerrar_barrera(self) -> str:
        return self._publicar_barrier("close")

    def _publicar_barrier(self, cmd: str) -> str:
        mid = str(uuid.uuid4())
        payload = json.dumps({"cmd": cmd, "id": mid, "ts": time.time()})
        self._stream.publish(self._cfg.barrier_topic, payload, qos=0)
        return mid

    # ── Stream de cámara ──────────────────────────────────────────────────────

    def iniciar_stream(self) -> bool:
        cmd = (
            "nohup ~/.local/share/percepta/.venv/bin/python3 -u "
            "/opt/percepta-patentYL/cam_stream.py "
            "> /tmp/cam_stream.log 2>&1 &"
        )
        return self._ssh(cmd)

    def detener_stream(self) -> bool:
        return self._ssh("pkill -f cam_stream.py")

    def stream_activo(self) -> bool:
        ok, out = self._ssh_output("pgrep -a python3 | grep cam_stream")
        return ok and bool(out.strip())

    # ── GPIO genérico (extensión futura) ─────────────────────────────────────

    def set_gpio(self, pin: int, value: bool):
        """Publica un comando GPIO genérico al listener de la Pi."""
        payload = json.dumps({"pin": pin, "value": value, "ts": time.time()})
        self._stream.publish(self._cfg.cmd_topic, payload, qos=1)

    # ── SSH interno ───────────────────────────────────────────────────────────

    def _ssh_args(self) -> list[str]:
        return [
            "ssh",
            "-i", self._cfg.pi_ssh_key,
            "-o", "IdentitiesOnly=yes",
            "-o", "StrictHostKeyChecking=no",
            "-o", "ConnectTimeout=8",
            f"{self._cfg.pi_user}@{self._cfg.pi_host}",
        ]

    def _ssh(self, cmd: str) -> bool:
        try:
            subprocess.Popen(
                self._ssh_args() + [cmd],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True
        except Exception:
            return False

    def _ssh_output(self, cmd: str) -> tuple[bool, str]:
        try:
            r = subprocess.run(
                self._ssh_args() + [cmd],
                capture_output=True, text=True, timeout=10,
            )
            return True, r.stdout
        except Exception:
            return False, ""
