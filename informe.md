# Informe — Sistema distribuido de deteccion de patentes

## Arquitectura general

```
[Raspberry Pi 2]          [Broker MQTT VPS]        [Edge Windows]         [RunPod Cloud]
  Webcam USB               percepta.              dashboard.py          percepta_patentYL
  cam_stream.py   ──────►  visionsphere.cloud  ──► suscribe frames  ──► YOLO11 patentes
  (publica frames           puerto 8883 TLS         captura con 'c'      devuelve bboxes
   cada 200ms)                                       muestra resultado
```

### Flujo paso a paso

1. **Pi** captura frames de la webcam USB (índice 0) y los publica vía MQTT TLS al broker VPS.  
   Topic: `percepta/v1/node-fog-rp1/frame/cam0`  
   Formato payload: PerceptaPayload tipo `"frame"` con frame JPEG en base64.

2. **Edge (Windows)** ejecuta `dashboard.py`, que suscribe el topic y muestra el stream en tiempo real.

3. El operador presiona `c` para capturar el frame actual y enviarlo al worker RunPod.

4. **RunPod** (`percepta_patentYL`, endpoint `kc3uy5jyw7ze7`) corre YOLO11 sobre el frame y devuelve las bounding boxes de patentes detectadas.

5. **Edge** dibuja las detecciones sobre el frame capturado y lo muestra en el panel BR del dashboard.

---

## Escenario A — Pi en familia_vera (red actual)

En esta configuracion, el Pi y la laptop Edge estan en redes distintas. Toda la comunicacion pasa por el broker VPS.

```
Pi (192.168.0.96 o DHCP)  ──TLS 8883──►  VPS (percepta.visionsphere.cloud)  ◄──TLS 8883──  Edge Windows
```

### Pasos para orquestar

**1. Verificar IP del Pi**
```
ssh rp1@ubuntu-2pi
```
Si falla, el Pi puede estar en `192.168.68.110` (IP alternativa familia_vera). Actualizar `~/.ssh/config`.

**2. Iniciar stream en el Pi**
```bash
ssh rp1@ubuntu-2pi
nohup python -u /home/rp1/cam_stream.py > /home/rp1/cam_stream.log 2>&1 &
```
Verificar: `tail -f /home/rp1/cam_stream.log`  
Esperado: `[STREAM] Conectado a percepta.visionsphere.cloud:8883` + frames publicados cada ~5s

**3. Iniciar dashboard en Edge**
```
C:/Users/Usuario/.local/share/percepta/.venv/Scripts/python.exe tpFinal_imp/client/dashboard.py
```
Panel BL debe mostrar: `MQTT: conectado  fps=5.0`

**4. Capturar y detectar**
- Enfocar patente frente a la webcam del Pi
- Presionar `c` en el dashboard
- Resultado aparece en panel BR con bounding box verde

---

## Escenario B — Pi y Edge en la misma red ACTKK

Cuando ambos dispositivos estan en la red hotspot ACTKK, la comunicacion sigue pasando por el broker VPS (no hay cambio en el codigo). La diferencia es que el SSH al Pi usa la IP de ACTKK.

```
Pi (10.36.35.162)  ──TLS 8883──►  VPS  ◄──TLS 8883──  Edge Windows (misma red ACTKK)
```

### Diferencias respecto al Escenario A

| Aspecto | familia_vera | ACTKK |
|---|---|---|
| IP del Pi | 192.168.0.96 (DHCP) | 10.36.35.162 (DHCP) |
| SSH alias | `ubuntu-2pi` apunta a familia_vera | Cambiar HostName en `~/.ssh/config` |
| Stream MQTT | igual (via VPS) | igual (via VPS) |
| Dashboard | igual | igual |
| Latencia MQTT | mayor (Pi → VPS → Edge) | menor (ambos mas cerca del VPS) |

### Cambiar SSH config para ACTKK
```
Host ubuntu-2pi
    HostName 10.36.35.162
    User rp1
    IdentityFile ~/.ssh/id_ed25519_rp1
    IdentitiesOnly yes
```

> **Nota**: La IP en ACTKK también puede cambiar. Si el Pi tiene `avahi-daemon` activo, se puede usar `rp1.local` como HostName sin depender de IP.

---

## Componentes y ubicacion de archivos

| Componente | Ubicacion | Nodo |
|---|---|---|
| Worker YOLO11 | `percepta_patentYL/` (repo GitHub) | RunPod cloud |
| Script streaming | `/home/rp1/cam_stream.py` | Raspberry Pi |
| Dashboard | `tpFinal_imp/client/dashboard.py` | Edge Windows |
| Credenciales | `tpFinal_imp/env.local` | Edge Windows |
| CA cert MQTT | `C:\Users\Usuario\.percepta\comm\mqtt\certs\ca.crt` | Edge Windows |
| CA cert MQTT | `/home/rp1/.percepta/comm/mqtt/certs/ca.crt` | Raspberry Pi |

---

## Comandos de referencia rapida

### Iniciar stream en Pi
```bash
ssh rp1@ubuntu-2pi "nohup python -u /home/rp1/cam_stream.py > /home/rp1/cam_stream.log 2>&1 &"
```

### Verificar stream activo
```bash
ssh rp1@ubuntu-2pi "ps aux | grep cam_stream | grep -v grep"
ssh rp1@ubuntu-2pi "tail -5 /home/rp1/cam_stream.log"
```

### Detener stream
```bash
ssh rp1@ubuntu-2pi "pkill -f cam_stream.py"
```

### Iniciar dashboard Edge
```
C:/Users/Usuario/.local/share/percepta/.venv/Scripts/python.exe tpFinal_imp/client/dashboard.py
```

### Verificar endpoint RunPod activo
```bash
curl -s -X POST "https://api.runpod.ai/v2/kc3uy5jyw7ze7/health" \
  -H "Authorization: Bearer {API_TOKEN_RUNPOD}"
```

---

## Deudas tecnicas y mejoras pendientes

| ID | Descripcion |
|---|---|
| DT-TP-001 | Pi con IP dinamica — implementar IP estatica o mDNS (`rp1.local`) para evitar cambiar SSH config |
| DT-TP-002 | `cam_stream.py` no se reinicia solo si cae — agregar systemd service o supervisor |
| DT-TP-003 | Dashboard no puede iniciar el stream del Pi remotamente — agregar topic MQTT de comando `percepta/v1/node-fog-rp1/cmd/stream` |
| DT-TP-004 | OCR sobre la region de patente detectada — RunPod devuelve bbox pero no el texto; agregar EasyOCR en Edge sobre el crop |
| DT-TP-005 | Integracion con barrera GPIO (bloque4) — cuando se detecte patente autorizada, publicar a `percepta/v1/node-fog-rp1/gpio/barrier` |
