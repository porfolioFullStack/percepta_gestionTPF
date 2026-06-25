"""
Renderizado del dashboard 2x2. No contiene lógica de negocio.

Layout:
  TL: Live MQTT (Pi)        TR: Captura original
  BL: Controles / Estado    BR: YOLO11 detecciones
"""
import cv2
import numpy as np

PANEL_W = 640
PANEL_H = 360
FONT    = cv2.FONT_HERSHEY_SIMPLEX

# Paleta
C_GREEN  = (50,  200, 80)
C_RED    = (80,  80,  220)
C_WHITE  = (210, 210, 210)
C_YELLOW = (60,  200, 220)
C_GRAY   = (140, 140, 140)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _base(title: str) -> np.ndarray:
    p = np.full((PANEL_H, PANEL_W, 3), 22, dtype=np.uint8)
    cv2.rectangle(p, (0, 0), (PANEL_W - 1, 27), (40, 40, 40), -1)
    cv2.putText(p, title, (10, 19), FONT, 0.50, (220, 220, 220), 1, cv2.LINE_AA)
    return p

def _fit(image: np.ndarray | None, title: str) -> np.ndarray:
    p = _base(title)
    if image is not None:
        h, w   = image.shape[:2]
        scale  = min(PANEL_W / w, (PANEL_H - 28) / h)
        rw, rh = max(1, int(w * scale)), max(1, int(h * scale))
        r      = cv2.resize(image, (rw, rh), interpolation=cv2.INTER_AREA)
        y      = 28 + (PANEL_H - 28 - rh) // 2
        x      = (PANEL_W - rw) // 2
        p[y:y + rh, x:x + rw] = r
    return p

def _txt(panel, text: str, y: int, color, scale: float = 0.42) -> int:
    cv2.putText(panel, text, (10, y), FONT, scale, color, 1, cv2.LINE_AA)
    return y + 22


# ── Anotación de detecciones ──────────────────────────────────────────────────

def anotar(frame: np.ndarray, detecciones: list) -> np.ndarray:
    out = frame.copy()
    for d in detecciones:
        x1, y1, x2, y2 = d.bbox
        if x2 <= x1 or y2 <= y1:
            continue
        match = d.match
        color = C_GREEN if match is True else C_RED if match is False else C_GREEN
        label = f"{d.texto}  {d.score:.2f}" if d.texto else f"patente {d.score:.2f}"
        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)
        cv2.putText(out, label, (x1, max(20, y1 - 6)),
                    FONT, 0.55, color, 2, cv2.LINE_AA)
    return out


# ── Panel de controles ────────────────────────────────────────────────────────

def panel_controles(state: dict) -> np.ndarray:
    p = _base("Controles / Estado")

    conn    = state.get("connected", False)
    fps     = state.get("fps", 0.0)
    stream  = fps > 0.5
    rp_st   = state.get("rp_status", "-")
    lat     = state.get("latency_ms", 0)
    dets    = state.get("detecciones", [])
    textos  = [d.texto for d in dets if d.texto and d.texto != "---"]
    ver     = state.get("veredicto")
    pat     = state.get("patente_autorizada", "")
    edit    = state.get("edit_mode", False)
    buf     = state.get("edit_buffer", "")
    conf    = state.get("conf", 0.15)
    msg     = state.get("message", "")

    c_conn  = C_GREEN if conn   else C_RED
    c_st    = C_GREEN if stream else C_RED
    c_rp    = C_GREEN if rp_st == 200 else C_RED if isinstance(rp_st, int) else C_WHITE
    c_ver   = C_GREEN if ver == "ACCESO PERMITIDO" else C_RED if ver == "ACCESO DENEGADO" else C_WHITE

    if edit:
        pat_txt, c_pat = f"> {buf}|", C_YELLOW
    else:
        pat_txt, c_pat = f"  {pat or '(no configurada)'}", C_GREEN if pat else C_WHITE

    barrier_open  = state.get("barrier_open", False)
    mode          = state.get("mode", "auto").upper()
    close_at      = state.get("barrier_close_at", 0)
    remaining     = max(0, int(close_at - __import__("time").time())) if close_at else 0
    countdown_txt = f" — {remaining}s" if remaining > 0 else ""
    if barrier_open:
        barrier_txt = f"BARRERA: ABIERTA [{mode}]{countdown_txt}"
        c_barrier   = C_GREEN
    else:
        barrier_txt = f"BARRERA: CERRADA [{mode}]{countdown_txt}"
        c_barrier   = C_RED

    y = 36
    y = _txt(p, f"MQTT: {'conectado' if conn else 'sin señal'}  fps={fps:.1f}", y, c_conn)
    y = _txt(p, f"stream Pi: {'activo' if stream else 'sin frames'}  (s=iniciar/detener)", y, c_st)
    y = _txt(p, barrier_txt, y, c_barrier, scale=0.45)
    y = _txt(p, "", y, C_WHITE)
    y = _txt(p, "c detectar | p patente | r limpiar | q salir", y, C_WHITE)
    y = _txt(p, "a abrir barrera | z cerrar | s stream | +/- conf", y, C_WHITE)
    y = _txt(p, "", y, C_WHITE)
    y = _txt(p, f"conf: {conf:.2f}  |  RunPod: {rp_st}  {lat}ms", y, c_rp)
    y = _txt(p, f"patentes: {len(dets)}  OCR: {', '.join(textos) or '---'}", y, c_rp)
    y = _txt(p, "Patente autorizada:", y, C_WHITE)
    y = _txt(p, pat_txt, y, c_pat)
    _txt(p, ver or msg[:64], y, c_ver if ver else C_GRAY)

    return p


# ── Composición final ─────────────────────────────────────────────────────────

def componer(live, original, processed, state: dict) -> np.ndarray:
    topic = state.get("topic", "")
    tl = _fit(live,      f"Live MQTT — {topic}")
    tr = _fit(original,  "Captura original")
    bl = panel_controles(state)
    br = _fit(processed, "YOLO11 patentes (RunPod)")
    return np.vstack((np.hstack((tl, tr)), np.hstack((bl, br))))
