# Guía: Control de Periféricos GPIO en Raspberry Pi — RP_IO

## Introducción

Esta guía documenta el patrón de implementación para controlar periféricos físicos (servos, relés, LEDs, motores) conectados al Raspberry Pi (nodo Fog) desde cualquier nodo de la red Percepta (Edge, Fog local, Cloud) a través de MQTT TLS.

El caso de referencia implementado: **servo de barrera en GPIO17 (pin físico 11)**, controlado desde Edge Windows vía MQTT TLS al broker en Cloud VPS.

---

## Arquitectura del pipeline de control

```
┌─────────────────┐        MQTT TLS         ┌──────────────────┐       GPIO PWM      ┌──────────────┐
│  Nodo Origen    │ ──────────────────────► │  Broker Cloud    │ ──────────────────► │  Raspberry   │
│  (Edge/Cloud)   │  topic: gpio/barrier    │  VPS :8883       │  topic: gpio/barrier│  Pi (Fog)    │
│  cmd_barrier.py │                         │  mosquitto TLS   │  gpio_barrier.py    │  GPIO17      │
└─────────────────┘                         └──────────────────┘                     └──────┬───────┘
                                                                                             │ PWM 50Hz
                                                                                      ┌──────▼───────┐
                                                                                      │  Servo SG90  │
                                                                                      │  0°/90°      │
                                                                                      └──────────────┘
```

**Flujo:**
1. Nodo origen publica `{"cmd": "open"|"close"|"toggle"|"status"}` al topic MQTT
2. Broker Cloud reenvía al Pi (suscriptor activo)
3. Pi ejecuta el movimiento PWM en GPIO17
4. Pi publica el nuevo estado como mensaje retenido en topic `*/state`

---

## Implementación de referencia (bloque4)

### Lado Pi — `gpio_barrier.py`

Suscriptor MQTT + controlador GPIO. Corre como proceso en background en el Pi.

**Archivos:**
- Fuente: `sandbox/saux/bloque4/gpio_barrier.py`
- Deploy en Pi: `/home/rp1/gpio_barrier.py`

**Dependencias:**
```bash
# En el venv de percepta en el Pi
~/.local/share/percepta/.venv/bin/pip install RPi.GPIO
```

**Parámetros clave:**
```python
GPIO_PIN   = 17      # BCM — pin físico 11
PWM_FREQ   = 50      # Hz estándar para servos
DUTY_CLOSE = 7.5     # duty cycle para posición cerrada (90°)
DUTY_OPEN  = 2.5     # duty cycle para posición abierta (0°)
HOLD_MS    = 600     # ms manteniendo señal antes de apagar PWM
```

> **Nota:** Los valores DUTY_OPEN/DUTY_CLOSE dependen de la orientación física del servo.
> Si el comportamiento es inverso al esperado, intercambiar los valores.
> Referencia estándar: 2.5% ≈ 0°, 7.5% ≈ 90°, 12.5% ≈ 180°.

**Topics MQTT:**
```
percepta/v1/node-fog-rp1/gpio/barrier        ← recibe comandos
percepta/v1/node-fog-rp1/gpio/barrier/state  ← publica estado (retained)
```

**Payload de comando:**
```json
{"cmd": "open"}
{"cmd": "close"}
{"cmd": "toggle"}
{"cmd": "status"}
```

**Payload de estado (retenido):**
```json
{
  "node": "node-fog-rp1",
  "pin": 17,
  "estado": "open",
  "timestamp": 1750649231.4
}
```

**Lanzar en el Pi:**
```bash
# Foreground (desarrollo)
~/.local/share/percepta/.venv/bin/python -u /home/rp1/gpio_barrier.py

# Background (producción)
nohup ~/.local/share/percepta/.venv/bin/python -u /home/rp1/gpio_barrier.py \
  > /home/rp1/gpio_barrier.log 2>&1 &
```

**Verificar log:**
```bash
grep '\[GPIO\]' /home/rp1/gpio_barrier.log
```

---

### Lado Origen — `cmd_barrier.py`

Cliente MQTT que publica comandos al Pi. Corre en cualquier nodo con acceso al broker.

**Archivo:** `sandbox/saux/bloque4/cmd_barrier.py`

**Uso:**
```bash
# Desde Edge (Windows)
python cmd_barrier.py open
python cmd_barrier.py close
python cmd_barrier.py toggle
python cmd_barrier.py status
python cmd_barrier.py loop [N]   # N ciclos open/close (default 5)
```

**Usa helpers de Percepta:**
```python
from core.comunicacion.mqtt_helpers import _construir_cliente_tls
```

---

## Patrón general: cómo implementar control de un nuevo periférico

Cualquier periférico GPIO (LED, relé, motor DC, buzzer, sensor digital) sigue el mismo patrón. Los pasos para implementarlo como sprint:

### Paso 1 — Definir el periférico

| Campo | Ejemplo (servo) | Tu periférico |
|-------|----------------|---------------|
| Nombre | `barrier` | `led`, `relay`, `buzzer` |
| Pin BCM | 17 | el que corresponda |
| Tipo de señal | PWM 50Hz | Digital OUT / PWM |
| Comandos | open/close/toggle | on/off/blink/set_speed |
| Estado | open \| close | on \| off \| nivel |

### Paso 2 — Definir los topics MQTT

```
percepta/v1/<node-id>/gpio/<nombre>          ← comandos
percepta/v1/<node-id>/gpio/<nombre>/state    ← estado (retained)
```

Convención de `node-id` para el Pi: `node-fog-rp1`

### Paso 3 — Implementar el listener en el Pi

Copiar y adaptar `gpio_barrier.py`:

```python
# Cambiar estas constantes:
GPIO_PIN = <pin BCM>
TOPIC_CMD   = f"percepta/v1/{NODE_ID}/gpio/<nombre>"
TOPIC_STATE = f"percepta/v1/{NODE_ID}/gpio/<nombre>/state"

# Adaptar _mover() según el tipo de periférico:
def _mover(posicion: str):
    # Para relé: GPIO.output(GPIO_PIN, GPIO.HIGH if posicion == "on" else GPIO.LOW)
    # Para LED:  igual que relé
    # Para motor: usar H-bridge con dos pines
    # Para servo: PWM como en el ejemplo de referencia
    pass
```

### Paso 4 — Deploy en el Pi

```bash
# Desde Edge/Cloud: copiar el listener
scp gpio_<nombre>.py rp1@ubuntu-2pi:/home/rp1/

# En el Pi: lanzar
nohup ~/.local/share/percepta/.venv/bin/python -u /home/rp1/gpio_<nombre>.py \
  > /home/rp1/gpio_<nombre>.log 2>&1 &
```

### Paso 5 — Implementar el cliente en el nodo origen

Copiar y adaptar `cmd_barrier.py` con el topic y comandos del nuevo periférico.

### Paso 6 — Validar el ciclo completo

```
Nodo origen  →  publish cmd  →  broker  →  Pi recibe  →  GPIO actúa  →  Pi publica state
```

Checklist de validación:
- [ ] `[GPIO] <nombre> -> <estado>` aparece en log del Pi
- [ ] El periférico responde físicamente al comando
- [ ] El topic `*/state` con retain=True refleja el estado actual
- [ ] `toggle` invierte el estado correctamente
- [ ] `status` devuelve el estado sin mover el periférico

---

## Control local vs remoto

| Modo | Desde dónde | Latencia típica | Caso de uso |
|------|------------|-----------------|-------------|
| **Local Pi** | Proceso en el Pi mismo | < 1ms | Automático por sensor local, sin red |
| **Edge** | Windows del operador | ~150ms (MQTT TLS via VPS) | Panel de control manual |
| **Fog** | Otro Pi en LAN | ~150ms (via VPS) o ~5ms (MQTT local) | Coordinación entre nodos Fog |
| **Cloud** | VPS o servicio en la nube | ~50ms (local al broker) | Automatización desde inferencia cloud |

### Control local (desde el Pi mismo)

Para triggear GPIO desde lógica local (ej: sensor GPIO, script de visión local):

```python
# En cualquier script corriendo en el Pi
import paho.mqtt.client as mqtt

client = mqtt.Client()
client.connect("localhost", 1883)  # broker local si existe
client.publish("percepta/v1/node-fog-rp1/gpio/barrier", '{"cmd":"open"}')
```

O directamente con RPi.GPIO sin pasar por MQTT (si el control es 100% local):

```python
import RPi.GPIO as GPIO
GPIO.setmode(GPIO.BCM)
GPIO.setup(17, GPIO.OUT)
pwm = GPIO.PWM(17, 50)
pwm.start(0)
pwm.ChangeDutyCycle(2.5)   # open
```

### Control remoto (Edge/Cloud → Pi)

Usar `cmd_barrier.py` como referencia. El broker Cloud actúa de intermediario:

```
Edge/Cloud  ──MQTT TLS:8883──►  VPS broker  ──MQTT──►  Pi subscriber
```

No se requiere acceso directo al Pi (no importa su IP ni si está en NAT). Solo necesita:
- Acceso al broker MQTT (`72.61.129.238:8883`)
- `ca.crt` para TLS
- Credenciales MQTT (`MQTT_PASSWORD`)

---

## Configuración requerida en el Pi (post-reinstall)

Después de un reinstall limpio de Percepta en el Pi, restaurar manualmente:

```bash
# 1. Instalar RPi.GPIO en venv percepta
~/.local/share/percepta/.venv/bin/pip install RPi.GPIO

# 2. Copiar ca.crt desde Edge
# (desde Edge)
scp C:\Users\Usuario\.percepta\comm\mqtt\certs\ca.crt rp1@ubuntu-2pi:~/.percepta/comm/mqtt/certs/

# 3. Crear env.local con MQTT_PASSWORD
echo "MQTT_PASSWORD=<password>" > ~/env.local

# 4. Copiar mqtt_helpers.py actualizado (hasta que se publique en release)
scp C:\Users\Usuario\.local\share\percepta\python\core\comunicacion\mqtt_helpers.py \
    rp1@ubuntu-2pi:~/.local/share/percepta/python/core/comunicacion/mqtt_helpers.py
```

> Ver DTs: DT-S36-001 (mqtt_helpers), DT-S36-002 (ca.crt), DT-S36-003 (PATH SSH).

---

## Periféricos implementados

| ID | Periférico | Pin BCM | Script Pi | Topic | Estado |
|----|-----------|---------|-----------|-------|--------|
| B4-001 | Servo barrera | GPIO17 (pin 11) | `gpio_barrier.py` | `gpio/barrier` | ✅ Validado |

---

## Próximos periféricos — bloque4

| ID | Periférico | Pin | Propósito |
|----|-----------|-----|-----------|
| B4-002 | LED indicador | GPIO27 | Señal visual de barrera abierta/cerrada |
| B4-003 | Sensor IR / reed | GPIO22 | Detectar vehículo en posición de lectura |
| B4-004 | Buzzer | GPIO23 | Alerta sonora en acceso denegado |
