# CLAUDE.md — percepta_patentYL (tpFinal_imp)

Proyecto propio de la materia Gestión de Proyectos (UTN). Usa Percepta como infraestructura
de comunicación y nodos, pero es independiente del repo perceptaCLI.

---

## Qué hace el proyecto

Sistema distribuido de control de acceso por reconocimiento de patentes vehiculares:

1. Raspberry Pi (Fog) captura video con webcam y publica frames JPEG vía MQTT TLS
2. Dashboard Edge (Windows) recibe frames, los envía a RunPod YOLO11 para detectar patentes
3. EasyOCR lee el texto de la patente recortada
4. Si coincide con la patente autorizada (fuzzy match Levenshtein ≤ 1) → abre barrera
5. Barrera física: servo SG90 en GPIO17 del Pi, controlado vía MQTT TLS

---

## Arquitectura de nodos

```
Pi (Fog) ubuntu-2pi
  cam_stream.py         ← publica frames MQTT (controlado via SSH desde dashboard)
  gpio_listener.py      ← adaptador MQTT → servo (systemd: percepta-gpio)
  servo.py              ← módulo hardware pigpio

      ↕ MQTT TLS :8883 (percepta.visionsphere.cloud)

Edge (Windows/Fog)
  client/dashboard.py   ← orquestador principal, OpenCV, teclas
  client/stream.py      ← suscriptor MQTT frames + ACK barrera
  client/inferencia.py  ← cliente RunPod YOLO11
  client/ocr.py         ← EasyOCR patentes argentinas
  client/puerto_pi.py   ← publica comandos MQTT a la Pi
  client/ui.py          ← renderizado dashboard 2x2
  client/config.py      ← credenciales y constantes

      ↕ HTTPS

RunPod Serverless (Cloud)
  endpoint: kc3uy5jvyw7ze7   ← YOLO11 detección de patentes
```

---

## Cómo correr el dashboard

```powershell
# Desde Edge (Windows)
C:/Users/Usuario/.local/share/percepta/.venv/Scripts/python.exe client/dashboard.py
```

El dashboard se lanza sin ventana (WindowStyle Hidden) desde PowerShell tool cuando se trabaja con Claude.

**Teclas:**
| Tecla | Acción |
|-------|--------|
| `c` | Capturar frame y enviar a RunPod + OCR |
| `p` | Configurar patente autorizada (Enter confirma, Esc cancela) |
| `a` | Abrir barrera (MANUAL — timer 20s → AUTO) |
| `z` | Cerrar barrera (MANUAL — timer 20s → AUTO) |
| `s` | Iniciar/detener stream de la Pi |
| `+`/`-` | Ajustar conf RunPod |
| `r` | Limpiar capturas |
| `q` | Salir |

---

## Lógica de barrera

- **Modo AUTO** (default): OCR válido + match → abre → 20s → cierra → vuelve a AUTO
- **Modo MANUAL** (`a`/`z`): cancela auto, abre o cierra → 20s → cierra → vuelve a AUTO
- **Arranque**: `barrier_open=True` (visual, el servo físicamente estaba abierto) → a los 2s manda "close" → queda CERRADA [AUTO]
- El dashboard NUNCA supone que el servo se movió — el estado se actualiza solo desde el código

---

## OCR — patentes argentinas

Formatos soportados:
- **Viejo**: `LLL NNN` (3 letras + 3 dígitos) — ej: `NVZ 087`
- **Mercosur**: `LL NNN LL` (2L + 3D + 2L) — ej: `AB 123 CD`

Pipeline:
1. Detectar formato por franja azul HSV (H:90-135, S:40+, ratio > 0.12)
2. Recortar: Mercosur quita 28% superior (franja azul), viejo quita 18% (header ARGENTINA)
3. 6 variantes de preprocesamiento: gray, otsu, otsu_inv, clahe, adaptive, sharpen
4. EasyOCR (gpu=False, lazy singleton, allowlist A-Z0-9)
5. Votación carácter a carácter entre variantes
6. Corrección posicional: dígito en posición L → tabla _DIG_A_LET, letra en posición D → _LET_A_DIG
7. Validación estricta de formato + score ≥ 0.70
8. Fallback: si no detecta con formato primario, intenta el otro

Fuzzy match: `levenshtein(ocr, autorizada) ≤ 1` — absorbe confusiones B/D, 0/O, etc.

---

## Pi (ubuntu-2pi) — setup

**SSH:** `ssh rp1@ubuntu-2pi` (sin -i, configurado en SSH config)

**Servicios systemd en la Pi:**
```bash
sudo systemctl status percepta-gpio    # gpio_listener.py (barrera)
sudo journalctl -u percepta-gpio -n 20 --no-pager
```

**pigpiod** corre como servicio systemd (instalado desde fuente en `/usr/local/bin/pigpiod`).
Debe estar activo para que `gpio_listener.py` funcione.

**cam_stream.py** NO corre como servicio — se controla con tecla `s` del dashboard (SSH).

**Scripts en `/opt/percepta-patentYL/`** (deploy desde `rp1/` del repo):
```
gpio_listener.py      ← adaptador MQTT→servo (servicio systemd)
servo.py              ← módulo pigpio (OPEN_US=1000, CLOSE_US=2000 — pendiente calibrar)
cam_stream.py         ← streaming de cámara (controlado via SSH desde dashboard)
servo_test.py         ← calibración: python3 /opt/percepta-patentYL/servo_test.py open|close|pulse <us>
certs/ca.crt          ← CA cert TLS (no al repo — copiar desde ~/.percepta/comm/mqtt/certs/)
env.local             ← MQTT_PASSWORD (no al repo)
barrier_state.json    ← estado persistido del servo (runtime)
```

Deploy en nodo nuevo: `bash rp1/deploy.sh rp1@ubuntu-2pi`

**Regla crítica:** nunca dejar procesos huérfanos de gpio_listener corriendo.
Si hay más de uno con el mismo client_id, el broker los expulsa mutuamente en loop → ráfaga de comandos.
Verificar con: `ps aux | grep gpio_listener | grep -v grep`

---

## MQTT TLS

- Broker: `percepta.visionsphere.cloud:8883`
- CA cert: `/opt/percepta-patentYL/certs/ca.crt` (en el nodo Pi)
- Usuario: `percepta` / password en `env.local` → `MQTT_PASSWORD=...`
- Topics:
  - Frames: `percepta/v1/node-fog-rp1/frame/cam0`
  - Barrera cmd: `percepta/v1/node-fog-rp1/gpio/barrier`
  - Barrera ACK: `percepta/v1/node-fog-rp1/gpio/barrier/ack`
- **qos=0** para comandos de barrera (evita acumulación en broker si el listener reconecta)
- **qos=0** para frames (best effort)

---

## Servo SG90 — calibración pendiente

Valores actuales en `servo.py`:
```python
OPEN_US  = 1000   # posición abierta — pendiente verificar
CLOSE_US = 2000   # posición cerrada — pendiente verificar
```

Para calibrar usar `servo_test.py` en la Pi:
```bash
ssh rp1@ubuntu-2pi "python3 servo_test.py open"
ssh rp1@ubuntu-2pi "python3 servo_test.py close"
ssh rp1@ubuntu-2pi "python3 servo_test.py pulse 1500"
```

El servo corta señal después del pulso (0.5s) — no mantiene PWM permanente.
Si hay bamboleo: verificar que pigpiod esté corriendo y que no haya procesos duplicados.

---

## Convenciones de trabajo

- Commits en **español**, sin firma de co-autor
- El dashboard siempre arranca reflejando el estado físico real del servo
- No mezclar lógica de negocio en `gpio_listener.py` — es adaptador puro
- La lógica de modo AUTO/MANUAL vive en `dashboard.py`
- `env.local` nunca va al repo (contiene MQTT_PASSWORD y RunPod token)

---

## Estado actual (sprint cierre junio 2026)

- [x] MQTT TLS validado en 3 nodos (Edge/Fog/VPS)
- [x] Stream de cámara Pi → Edge funcional
- [x] RunPod YOLO11 detecta patentes
- [x] OCR argentino (viejo + Mercosur) con fuzzy match
- [x] Barrera servo SG90 controlada vía MQTT TLS (pigpio)
- [x] Modo AUTO + MANUAL con timer 20s
- [x] gpio_listener como adaptador puro + servo.py como módulo de hardware
- [x] Estructura nodo Pi en `/opt/percepta-patentYL/` — sin rutas hardcodeadas
- [x] deploy.sh reproducible — cualquier Pi en minutos
- [x] cert TLS en proyecto, no en home de usuario
- [ ] Calibrar OPEN_US / CLOSE_US del servo con servo_test.py
- [ ] Validar flujo completo: patente autorizada → OCR match → apertura automática → cierre 20s
- [ ] Portabilidad Edge: eliminar rutas absolutas en client/
- [ ] Agregar LED indicador GPIO27 (B4-002) y sensor IR GPIO22 (B4-003)
