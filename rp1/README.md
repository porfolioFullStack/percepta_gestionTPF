# rp1/ — Nodo Fog (Raspberry Pi)

Scripts y configuración del nodo Fog del sistema percepta-patentYL.
Se despliegan en `/opt/percepta-patentYL/` en cualquier Raspberry Pi con Ubuntu/Raspberry Pi OS.

---

## Estructura

```
rp1/
  gpio_listener.py       adaptador MQTT → servo (corre como servicio systemd)
  servo.py               módulo de hardware pigpio (GPIO17, SG90)
  cam_stream.py          publicador de frames vía MQTT TLS
  servo_test.py          calibración manual del servo
  percepta-gpio.service  definición del servicio systemd
  deploy.sh              script de deploy en un solo comando
  env.local.example      plantilla de credenciales
  README.md              este archivo
```

`env.local` no va al repo — se crea manualmente en el nodo con `MQTT_PASSWORD=<valor>`.

---

## Deploy en un Pi nuevo

### Prerequisitos en el Pi
- Ubuntu 22.04 / Raspberry Pi OS (64-bit)
- Python 3.10+
- Acceso SSH configurado
- `~/.percepta/comm/mqtt/certs/ca.crt` copiado al nodo

### Desde la máquina de desarrollo

```bash
cd rp1/
cp env.local.example env.local
# editar env.local con la password real
bash deploy.sh rp1@ubuntu-2pi
```

El script:
1. Crea `/opt/percepta-patentYL/` en el nodo
2. Copia todos los scripts
3. Instala `paho-mqtt` y `pigpio` (pip3 sistema)
4. Compila e instala `pigpiod` si no existe
5. Instala y activa `percepta-gpio.service` (systemd)

### Verificar después del deploy

```bash
# Estado del servicio
ssh rp1@ubuntu-2pi "sudo systemctl status percepta-gpio"

# Logs en vivo
ssh rp1@ubuntu-2pi "sudo journalctl -u percepta-gpio -f"

# Probar servo manualmente
ssh rp1@ubuntu-2pi "python3 /opt/percepta-patentYL/servo_test.py open"
ssh rp1@ubuntu-2pi "python3 /opt/percepta-patentYL/servo_test.py close"
ssh rp1@ubuntu-2pi "python3 /opt/percepta-patentYL/servo_test.py pulse 1500"
```

---

## Calibración del servo

Los valores en `servo.py` son punto de partida:
```python
OPEN_US  = 1000   # pendiente calibrar
CLOSE_US = 2000   # pendiente calibrar
```

Usar `servo_test.py pulse <us>` hasta encontrar los ángulos correctos, luego actualizar `servo.py`.
Rango SG90: 500–2400 µs. Referencia: 1000≈0°, 1500≈90°, 2000≈180°.

---

## Administración del nodo

### Servicio barrera (gpio_listener.py)
```bash
sudo systemctl start|stop|restart|status percepta-gpio
sudo journalctl -u percepta-gpio -n 50 --no-pager
```

### Stream de cámara (cam_stream.py)
Controlado desde el dashboard Edge con tecla `s`. Para control manual:
```bash
# Iniciar
nohup python3 /opt/percepta-patentYL/cam_stream.py > /tmp/cam_stream.log 2>&1 &

# Detener
pkill -f cam_stream.py
```

### Verificar que no haya procesos duplicados
```bash
ps aux | grep -E "gpio_listener|cam_stream" | grep -v grep
```
Si aparecen más de una instancia de `gpio_listener.py`, el broker MQTT las expulsará mutuamente.

---

## Dependencias del sistema

Instaladas en Python3 del sistema (no en venv):
- `paho-mqtt` — cliente MQTT
- `pigpio` — binding Python para pigpiod
- `pigpiod` — daemon de control GPIO (compilado desde fuente)

El venv de Percepta (`~/.local/share/percepta/.venv/`) tiene `opencv` y `RPi.GPIO` para otros usos,
pero `gpio_listener.py` usa solo el Python3 del sistema.

---

## Credenciales y certs

| Archivo | Ubicación en el nodo | Descripción |
|---------|---------------------|-------------|
| `env.local` | `/opt/percepta-patentYL/env.local` | `MQTT_PASSWORD` |
| `ca.crt` | `~/.percepta/comm/mqtt/certs/ca.crt` | CA para TLS con el broker |

El `ca.crt` lo provee el administrador del broker (percepta.visionsphere.cloud).
