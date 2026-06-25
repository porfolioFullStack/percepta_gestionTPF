import os
import sys
import json
import threading
import time
from datetime import datetime, timezone

import cv2
import numpy as np

from config     import Config
from stream     import MQTTStream
from inferencia import RunPodClient
from ocr        import detectar_patente_multi, normalizar, es_match
from puerto_pi  import PiController
from ui         import componer, anotar

WIN              = "percepta_patentYL — Control de acceso"
BARRIER_DURATION = 20
MODE_AUTO        = "auto"
MODE_MANUAL      = "manual"

_barrier_timer: threading.Timer | None = None


def _cancelar_timer():
    global _barrier_timer
    if _barrier_timer and _barrier_timer.is_alive():
        _barrier_timer.cancel()
    _barrier_timer = None


def _timeout_cerrar_y_auto(pi, state, lock):
    global _barrier_timer
    _barrier_timer = None
    pi.cerrar_barrera()
    with lock:
        state["barrier_open"]     = False
        state["mode"]             = MODE_AUTO
        state["barrier_close_at"] = 0
        state["message"]          = "Barrera cerrada. Modo AUTO."


def _timeout_solo_auto(state, lock):
    global _barrier_timer
    _barrier_timer = None
    with lock:
        state["mode"]             = MODE_AUTO
        state["barrier_close_at"] = 0
        state["message"]          = "Modo AUTO."


def _abrir_con_timer(pi, state, lock, mode: str):
    global _barrier_timer
    _cancelar_timer()
    pi.abrir_barrera()
    close_at = time.time() + BARRIER_DURATION
    with lock:
        state["barrier_open"]     = True
        state["mode"]             = mode
        state["barrier_close_at"] = close_at
    _barrier_timer = threading.Timer(
        BARRIER_DURATION, _timeout_cerrar_y_auto, args=(pi, state, lock)
    )
    _barrier_timer.daemon = True
    _barrier_timer.start()


def _cerrar_con_timer(pi, state, lock):
    global _barrier_timer
    _cancelar_timer()
    pi.cerrar_barrera()
    close_at = time.time() + BARRIER_DURATION
    with lock:
        state["barrier_open"]     = False
        state["mode"]             = MODE_MANUAL
        state["barrier_close_at"] = close_at
    _barrier_timer = threading.Timer(
        BARRIER_DURATION, _timeout_solo_auto, args=(state, lock)
    )
    _barrier_timer.daemon = True
    _barrier_timer.start()


# ── Worker de inferencia ──────────────────────────────────────────────────────

def _worker(cap_id, frame, rp, pi, conf, pat_auth, assets, shared, lock, stream):
    resultado = rp.detectar(frame, conf)

    if resultado.ok:
        for det in resultado.detecciones:
            x1, y1, x2, y2 = det.bbox
            if x2 > x1 and y2 > y1:
                det.texto = detectar_patente_multi([frame[y1:y2, x1:x2]])
            if pat_auth:
                det.match = es_match(det.texto, pat_auth)
                if det.match:
                    with lock:
                        modo_actual = shared.get("mode", MODE_AUTO)
                    if modo_actual == MODE_AUTO:
                        _abrir_con_timer(pi, shared, lock, MODE_AUTO)

        veredicto = None
        if pat_auth:
            if any(d.match for d in resultado.detecciones):
                veredicto = "ACCESO PERMITIDO"
            elif resultado.detecciones:
                veredicto = "ACCESO DENEGADO"

        processed = anotar(frame, resultado.detecciones)
        _guardar(cap_id, frame, processed, resultado, veredicto, assets)
        msg = (f"screen_{cap_id:03d} | {len(resultado.detecciones)} patentes "
               f"| {resultado.latency_ms}ms")
    else:
        processed = frame.copy()
        veredicto = None
        msg       = f"RunPod error {resultado.status}: {resultado.error[:60]}"

    with lock:
        shared["busy"]        = False
        shared["processed"]   = processed
        shared["rp_status"]   = resultado.status
        shared["latency_ms"]  = resultado.latency_ms
        shared["detecciones"] = resultado.detecciones
        shared["veredicto"]   = veredicto
        shared["message"]     = msg


def _guardar(cap_id, original, processed, resultado, veredicto, assets):
    ori_dir  = os.path.join(assets, "original")
    proc_dir = os.path.join(assets, "processed")
    os.makedirs(ori_dir,  exist_ok=True)
    os.makedirs(proc_dir, exist_ok=True)
    cv2.imwrite(os.path.join(ori_dir,  f"screen_{cap_id:03d}.jpeg"), original)
    cv2.imwrite(os.path.join(proc_dir, f"screen_{cap_id:03d}.jpeg"), processed)
    try:
        with open(os.path.join(assets, "captures.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps({
                "id": cap_id,
                "ts": datetime.now(timezone.utc).isoformat(),
                "n":  len(resultado.detecciones),
                "textos": [d.texto for d in resultado.detecciones],
                "veredicto": veredicto,
                "rp_status": resultado.status,
                "latency_ms": resultado.latency_ms,
            }, ensure_ascii=False) + "\n")
    except OSError:
        pass


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    node = sys.argv[1] if len(sys.argv) > 1 else "node-fog-rp1"
    cam  = sys.argv[2] if len(sys.argv) > 2 else "cam0"

    try:
        cfg = Config(node=node, cam=cam)
    except (FileNotFoundError, RuntimeError) as e:
        print(f"ERROR config: {e}")
        return 1

    stream = MQTTStream(cfg)
    rp     = RunPodClient(cfg)
    pi     = PiController(cfg, stream)

    stream.start()

    assets  = cfg.assets_dir
    os.makedirs(assets, exist_ok=True)
    ori_dir = os.path.join(assets, "original")
    nums    = ([int(f[7:-5]) for f in os.listdir(ori_dir)
                if f.startswith("screen_") and f.endswith(".jpeg") and f[7:-5].isdigit()]
               if os.path.isdir(ori_dir) else [])
    cap_cnt = max(nums, default=0)

    lock  = threading.Lock()
    state = {
        "topic":              cfg.frame_topic,
        "connected":          False,
        "fps":                0.0,
        "original":           None,
        "processed":          None,
        "busy":               False,
        "rp_status":          "-",
        "latency_ms":         0,
        "detecciones":        [],
        "veredicto":          None,
        "message":            "Iniciando — cerrando barrera...",
        "conf":               cfg.default_conf,
        "patente_autorizada": "",
        "edit_mode":          False,
        "edit_buffer":        "",
        "barrier_open":       True,
        "mode":               MODE_AUTO,
        "barrier_close_at":   0,
    }

    # Al arrancar: físicamente estaba abierta → cerrar y quedar en AUTO
    def _init():
        time.sleep(2)
        _timeout_cerrar_y_auto(pi, state, lock)

    threading.Thread(target=_init, daemon=True).start()

    cv2.namedWindow(WIN, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WIN, 1280, 720)

    try:
        while True:
            with lock:
                state["connected"] = stream.connected
                state["fps"]       = stream.fps

            live = stream.get_frame()
            dash = componer(live, state["original"], state["processed"], state)
            cv2.imshow(WIN, dash)
            key = cv2.waitKey(33) & 0xFF

            if key == 255:
                continue

            if state["edit_mode"]:
                if key == 13:
                    with lock:
                        state["patente_autorizada"] = state["edit_buffer"].strip().upper()
                        state["edit_mode"]   = False
                        state["veredicto"]   = None
                        state["message"]     = f"Patente: {state['patente_autorizada']}"
                elif key == 27:
                    with lock:
                        state["edit_mode"]   = False
                        state["edit_buffer"] = state["patente_autorizada"]
                elif key == 8:
                    with lock:
                        state["edit_buffer"] = state["edit_buffer"][:-1]
                elif 32 <= key <= 126:
                    with lock:
                        if len(state["edit_buffer"]) < 10:
                            state["edit_buffer"] += chr(key).upper()
                continue

            if key in (27, ord("q")):
                break

            elif key == ord("p"):
                with lock:
                    state["edit_mode"]   = True
                    state["edit_buffer"] = state["patente_autorizada"]

            elif key == ord("r"):
                with lock:
                    state.update(original=None, processed=None, rp_status="-",
                                 latency_ms=0, detecciones=[], veredicto=None,
                                 message="Limpiado.")

            elif key == ord("a"):
                _abrir_con_timer(pi, state, lock, MODE_MANUAL)
                with lock:
                    state["message"] = f"MANUAL: abierta — cierra en {BARRIER_DURATION}s → AUTO"

            elif key == ord("z"):
                _cerrar_con_timer(pi, state, lock)
                with lock:
                    state["message"] = f"MANUAL: cerrada — AUTO en {BARRIER_DURATION}s"

            elif key == ord("s"):
                if stream.fps > 0.5:
                    pi.detener_stream()
                    with lock: state["message"] = "Stream Pi detenido."
                else:
                    pi.iniciar_stream()
                    with lock: state["message"] = "Stream Pi iniciado."

            elif key in (ord("+"), ord("=")):
                with lock:
                    state["conf"] = min(round(state["conf"] + 0.05, 2), 0.95)
                    state["message"] = f"conf → {state['conf']:.2f}"

            elif key == ord("-"):
                with lock:
                    state["conf"] = max(round(state["conf"] - 0.05, 2), 0.05)
                    state["message"] = f"conf → {state['conf']:.2f}"

            elif key == ord("c"):
                with lock:
                    if state["busy"]:
                        state["message"] = "Inferencia en curso, esperá."
                        continue
                    if live is None:
                        state["message"] = "Sin frame MQTT disponible."
                        continue
                    cap_cnt += 1
                    state["original"]  = live.copy()
                    state["busy"]      = True
                    state["veredicto"] = None
                    state["message"]   = f"Enviando screen_{cap_cnt:03d} a RunPod..."
                    conf_snap = state["conf"]
                    pat_snap  = state["patente_autorizada"]

                threading.Thread(
                    target=_worker,
                    args=(cap_cnt, state["original"], rp, pi,
                          conf_snap, pat_snap, assets, state, lock, stream),
                    daemon=True,
                ).start()

    finally:
        stream.stop()
        cv2.destroyAllWindows()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
