# Comportamiento en red

## Por qué funciona en cualquier red

El sistema usa **MQTT sobre TLS** con un broker alojado en la nube (VPS).  
Ni la Raspberry Pi ni la PC Edge se comunican entre sí directamente: ambas apuntan siempre al mismo broker externo.

```
[Red A — familia]          [Internet]          [Red B — ACTKK]
  Raspberry Pi  ──────────►  VPS broker  ◄────── PC Edge (Windows)
  cam_stream.py  puerto 8883 TLS           dashboard.py
```

Esto significa que **no importa en qué red estén los nodos**, siempre que tengan salida a internet el flujo funciona sin cambiar ninguna configuración.

---

## Escenarios

### Escenario 1 — Red doméstica (familia)

- Raspberry Pi conectada por WiFi al router doméstico
- PC Edge conectada al mismo router (o a otro diferente)
- Ambos salen a internet y alcanzan el broker MQTT en el VPS
- **No requiere ningún cambio**

### Escenario 2 — Red institucional (ACTKK)

- Raspberry Pi conectada por WiFi a la red ACTKK
- PC Edge conectada por cable o WiFi a la misma red ACTKK
- El tráfico sale igual hacia el broker externo por el puerto 8883
- **No requiere ningún cambio**

### Escenario 3 — Nodos en redes distintas (familia y ACTKK simultáneo)

- Pi en una red, Edge en otra red diferente
- Cada uno se conecta al broker de forma independiente
- El broker actúa como intermediario en la nube
- **No requiere ningún cambio**

---

## Lo único que importa

| Requisito | Descripción |
|---|---|
| Salida a internet | Puerto **8883 TCP saliente** no bloqueado en el router |
| Broker alcanzable | VPS con Mosquitto corriendo y certificado TLS válido |
| Credenciales | `env.local` con `MQTT_PASSWORD` correcto en cada nodo |
| Certificado CA | `ca.crt` presente en la ruta configurada en cada nodo |

---

## Cuándo SÍ puede haber problemas

### Puerto 8883 bloqueado (poco frecuente en redes domésticas, posible en institucionales)

Algunos routers institucionales bloquean puertos no estándar por política de seguridad.  
Síntoma: el cliente MQTT no conecta y el dashboard muestra "sin señal".  
Solución: solicitar apertura del puerto 8883 saliente, o usar un túnel si corresponde.

### Pi cambia de IP al reconectarse

La Pi obtiene IP dinámica por DHCP. Si se desconecta y reconecta, la IP local cambia.  
Esto **no afecta al sistema** porque la Pi no expone ningún puerto: solo inicia conexiones salientes al broker.  
Donde sí importa: para conectarse por SSH a la Pi se usa el alias `ubuntu-2pi` (mDNS/Bonjour).  
Si el alias no resuelve, verificar que la Pi tenga `avahi-daemon` activo.

### Desconexión de la Pi (corte de luz, WiFi inestable)

El script `cam_stream.py` no reconecta automáticamente si se cae la red (limitación actual, ver DT-TP-002).  
Ante un corte:
1. El dashboard muestra `stream Pi: sin frames` y los fps caen a 0
2. Reconectar la Pi o reiniciar el script por SSH:
   ```bash
   ssh rp1@ubuntu-2pi "pkill -f cam_stream.py; nohup python -u ~/cam_stream.py > ~/cam_stream.log 2>&1 &"
   ```
3. En el dashboard presionar `s` para iniciar el stream si es necesario

### gpio_listener.py no está corriendo

El receptor de comandos de barrera es un proceso separado en la Pi.  
Si la Pi se reinició, hay que relanzarlo:
```bash
ssh rp1@ubuntu-2pi "nohup python -u ~/gpio_listener.py > ~/gpio_listener.log 2>&1 &"
```
Pendiente: convertir ambos scripts en servicios systemd con reinicio automático (DT-TP-002).

---

## Verificación rápida antes de una demo

```bash
# 1. ¿La Pi está en la red y responde SSH?
ssh rp1@ubuntu-2pi "echo OK"

# 2. ¿cam_stream.py está corriendo?
ssh rp1@ubuntu-2pi "pgrep -a python | grep cam_stream"

# 3. ¿gpio_listener.py está corriendo?
ssh rp1@ubuntu-2pi "pgrep -a python | grep gpio_listener"

# 4. Si alguno no está, lanzar:
ssh rp1@ubuntu-2pi "nohup python -u ~/cam_stream.py > ~/cam_stream.log 2>&1 &"
ssh rp1@ubuntu-2pi "nohup python -u ~/gpio_listener.py > ~/gpio_listener.log 2>&1 &"

# 5. Abrir dashboard (en Windows Edge):
.venv\Scripts\python client\dashboard.py
```

Si el dashboard muestra `MQTT: conectado fps=5.x` el sistema está listo.
