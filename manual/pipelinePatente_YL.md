# Pipeline — Sistema de Control de Acceso por Patentes

Guía de arranque y operación end-to-end del sistema percepta-patentYL.

---

## Prerequisitos

### Nodo Pi (ubuntu-2pi)
- `pigpiod` corriendo como servicio systemd
- `percepta-gpio` corriendo como servicio systemd
- Scripts en `/opt/percepta-patentYL/`
- `env.local` con `MQTT_PASSWORD` en `/opt/percepta-patentYL/`

Verificar:
```bash
ssh rp1@ubuntu-2pi "sudo systemctl status percepta-gpio pigpiod --no-pager"
```

### Edge (Windows)
- Venv con dependencias instaladas
- `env.local` en raíz del proyecto con `MQTT_PASSWORD` y token RunPod

---

## Arranque del sistema

### 1. Verificar la Pi
```bash
ssh rp1@ubuntu-2pi "sudo systemctl status percepta-gpio --no-pager"
```
Debe mostrar `active (running)` y `Suscrito` en los logs.

### 2. Lanzar el dashboard Edge
```powershell
C:/Users/Usuario/.local/share/percepta/.venv/Scripts/python.exe client/dashboard.py
```

### 3. Iniciar stream de cámara
Desde el dashboard, presionar **`s`** — lanza `cam_stream.py` en la Pi vía SSH.
El panel superior izquierdo del dashboard comienza a mostrar frames.

---

## Flujo de operación

```
[Pi]  cam_stream.py  →  frames MQTT TLS  →  [Edge] stream.py
                                                     ↓
                                              dashboard.py (tecla c)
                                                     ↓
                                              inferencia.py → RunPod YOLO11
                                                     ↓
                                              recorte de patente detectada
                                                     ↓
                                              ocr.py → texto patente
                                                     ↓
                                         ¿match con patente autorizada?
                                            (Levenshtein ≤ 1)
                                                     ↓ sí
                                              puerto_pi.py → MQTT cmd "open"
                                                     ↓
[Pi]  gpio_listener.py  →  servo.py  →  SG90 abre barrera
                                                     ↓
                                         timer 20s → cmd "close" → barrera cierra
```

---

## Teclas del dashboard

| Tecla | Acción |
|-------|--------|
| `c` | Capturar frame → RunPod → OCR → evaluar match |
| `p` | Configurar patente autorizada |
| `a` | Abrir barrera (MANUAL — 20s → AUTO) |
| `z` | Cerrar barrera (MANUAL — 20s → AUTO) |
| `s` | Iniciar/detener stream de cámara |
| `+` / `-` | Ajustar umbral de confianza RunPod |
| `r` | Limpiar capturas |
| `q` | Salir |

---

## Modos de la barrera

| Modo | Comportamiento |
|------|---------------|
| AUTO | OCR match → abre → 20s → cierra → vuelve a AUTO |
| MANUAL | Tecla `a`/`z` → abre o cierra → 20s → cierra → vuelve a AUTO |

El modo MANUAL tiene prioridad sobre el AUTO mientras está activo.
Al arrancar: barrera se cierra sola a los 2s y queda en AUTO.

---

## Diagnóstico rápido

### El servo no se mueve
```bash
# Verificar servicio
ssh rp1@ubuntu-2pi "sudo systemctl status percepta-gpio --no-pager"
# Ver logs
ssh rp1@ubuntu-2pi "sudo journalctl -u percepta-gpio -n 20 --no-pager"
# Verificar que no haya procesos duplicados
ssh rp1@ubuntu-2pi "ps aux | grep gpio_listener | grep -v grep"
# Probar servo directo
ssh rp1@ubuntu-2pi "python3 /opt/percepta-patentYL/servo_test.py open"
```

### No llegan frames
```bash
# Verificar que cam_stream esté corriendo en la Pi
ssh rp1@ubuntu-2pi "ps aux | grep cam_stream | grep -v grep"
```

### Deploy en Pi nueva
```bash
cd rp1/
cp env.local.example env.local   # completar con password real
# copiar certs/ca.crt al mismo directorio
bash deploy.sh usuario@host-nuevo
```
