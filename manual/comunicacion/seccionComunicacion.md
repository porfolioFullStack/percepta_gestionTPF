# Comunicación — `per comm`

Gestión del transporte de datos entre nodos. Estado actual: **MQTT TLS funcional en topología 3 nodos** (Sprint 35 — VERSION 1.21.0).

---

## Estado de implementación

| Comando | Estado |
|---|---|
| `per comm status` | Funcional |
| `per comm profile` | Funcional |
| `per comm heartbeat` | Funcional (MQTT) |
| `per comm publish` | Funcional (MQTT) |
| `per comm subscribe-once` | Funcional (MQTT) |
| `per comm mqtt status` | Funcional |
| `per comm mqtt connect` | Funcional — resuelve credenciales desde secrets |
| `per comm mqtt deploy-broker` | Funcional — TLS con CA propia, Docker, Linux cloud/fog |
| `per comm mqtt configure-client` | Funcional — apunta nodo cliente al broker TLS |
| `per comm log` | `[PENDIENTE]` — placeholder operativo |

---

## `per comm status`

Estado del perfil de comunicación activo y del transporte.

```bash
per comm status
```

Salida:
```
--- Estado de Comunicaciones ---
Perfil Activo: fog
Tipo de Nodo: fog
Protocolo Activo: mqtt
Broker/Endpoint: <broker-host>:8883
Topic Prefix: percepta/v1
TLS: true
Capacidades:
  - client [bidirectional] enabled=true
  - publish-heartbeat [outbound] enabled=true
  - publish-events [outbound] enabled=true
  - subscribe-commands [inbound] enabled=true
Estado: [ONLINE] Sesión MQTT validada correctamente.
```

Estados posibles: `ONLINE` | `OFFLINE` | `TIMEOUT` | `ERROR` | `UNCONFIGURED`

---

## `per comm mqtt connect`

Prueba la conectividad real del nodo con el broker configurado. Resuelve las credenciales automáticamente desde `env.local` o variable de entorno — no requiere ingresarlas manualmente.

```bash
per comm mqtt connect
per -c /ruta/config.yaml comm mqtt connect
```

Salida de éxito:
```
--- Prueba de Conexion MQTT ---
Nodo: fog
Politica: primary-then-fallback
Candidatos de transporte:
- ssl://<broker-host>:8883
Estado: [ONLINE] Sesión MQTT validada correctamente.
```

Causa más frecuente de `[OFFLINE] not Authorized`: las credenciales no están configuradas en `env.local`. Ver [`seccionSecretos.md`](../sistema/seccionSecretos.md).

---

## `per comm mqtt deploy-broker`

Despliega un broker MQTT con TLS en un nodo `cloud` o `fog`. Genera CA propia y certificados de servidor con Go (`crypto/x509`), levanta `eclipse-mosquitto:2.0.20` en Docker con autenticación obligatoria y TLS 1.2+.

**Disponibilidad:** Fog / Cloud (Linux con Docker)

```bash
per comm mqtt deploy-broker --advertise-host <ip-o-hostname-publico> --username percepta
```

Argumentos:

| Flag | Default | Descripción |
|------|---------|-------------|
| `--advertise-host` | — | **Requerido.** IP o hostname que los clientes usarán para conectarse. Se incluye como SAN en el certificado. |
| `--username` | `percepta` | Usuario del broker. La password se resuelve desde `MQTT_PASSWORD` en el entorno. |
| `--port` | `8883` | Puerto TLS. |
| `--websocket-port` | `9001` | Puerto WebSocket TLS. |
| `--mode` | `auto` | Modo de despliegue: `auto` o `docker`. |
| `--allow-anonymous` | `false` | Permite conexiones sin autenticación (solo para testing; no usar en producción). |
| `--password` | — | Password explícita (alternativa a `MQTT_PASSWORD` en entorno). |

La password se busca en este orden: `--password` → `$MQTT_PASSWORD` → `env.local` en directorio actual/padres → `~/.local/share/percepta/env.local`.

Salida de éxito:
```
[secrets] MQTT_PASSWORD resuelto desde env.local
[OK] Broker MQTT desplegado y validado.
Modo: docker
Assets: ~/.percepta/comm/mqtt/broker
Contenedor: percepta-mqtt-broker
Imagen: eclipse-mosquitto:2.0.20
Broker local: localhost:8883
Broker anunciado: <ip-o-hostname-publico>:8883
WSS publico: wss://<ip-o-hostname-publico>/mqtt
Proxy target WS: <docker-gateway>:9001
Snippet nginx para WSS:
    location /mqtt {
        proxy_pass http://<docker-gateway>:9001;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "Upgrade";
        proxy_set_header Host $host;
        proxy_read_timeout 86400s;
        proxy_send_timeout 86400s;
    }
TLS:            habilitado
Broker seguro:  <ip-o-hostname-publico>:8883
CA cert:        ~/.percepta/comm/mqtt/broker/certs/ca.crt

[!] Pasos siguientes para conectar nodos clientes:
    1. Copiar CA a cada nodo cliente:
       scp ~/.percepta/comm/mqtt/broker/certs/ca.crt <usuario>@<nodo-cliente>:/tmp/percepta-ca.crt
    2. En cada nodo cliente ejecutar:
       per comm mqtt configure-client --broker-host <ip-o-hostname-publico> --ca-cert /tmp/percepta-ca.crt --username percepta
Config actualizada: ~/.percepta/config.yaml
```

> **Nota TLS:** el certificado del servidor incluye `--advertise-host` como SAN. Si el cliente conecta por una dirección diferente a la declarada en el deploy, el handshake TLS fallará con `x509: certificate is valid for ... not for ...`.

Errores esperables:
```
Error: --password requerido (o configurar MQTT_PASSWORD en env.local)
Error desplegando broker MQTT: docker no está disponible en PATH
Error desplegando broker MQTT: el despliegue de broker MQTT requiere nodo cloud o fog; nodo actual: edge
Error desplegando broker MQTT: deploy-broker MQTT soporta despliegue automático por ahora solo en Linux
```

---

## `per comm mqtt configure-client`

Apunta un nodo (Edge, Fog o Cloud) al broker TLS desplegado. Copia `ca.crt` al directorio local de Percepta y actualiza `config.yaml`. **No persiste credenciales** — deben estar en `env.local`.

**Disponibilidad:** Edge / Fog / Cloud

```bash
per comm mqtt configure-client --broker-host <ip-o-hostname-publico> --ca-cert /tmp/percepta-ca.crt --username percepta
```

Argumentos:

| Flag | Default | Descripción |
|------|---------|-------------|
| `--broker-host` | — | **Requerido.** IP o hostname del broker (debe coincidir con `--advertise-host` del deploy). |
| `--broker-port` | `8883` | Puerto TLS. |
| `--ca-cert` | — | Ruta local al `ca.crt` generado por `deploy-broker`. |
| `--username` | `percepta` | Usuario MQTT. |
| `--test` | `true` | Prueba la conexión al terminar. Requiere credenciales en el entorno. |

Salida de éxito:
```
[OK] Cliente MQTT TLS configurado.
Broker:   <ip-o-hostname-publico>:8883
TLS:      habilitado
CA cert:  copiado a ~/.percepta/comm/mqtt/certs/ca.crt
Usuario:  percepta

[!] Configurar MQTT_PASSWORD en env.local de este nodo antes de publicar:
    per secrets set MQTT_PASSWORD
--- Prueba de Conexion MQTT ---
Nodo: <nombre-nodo>
Politica: primary-then-fallback
Candidatos de transporte:
- ssl://<ip-o-hostname-publico>:8883
Estado: [ONLINE] Sesión MQTT validada correctamente.
```

---

## `per comm mqtt status`

Estado específico de la capacidad MQTT del nodo.

```bash
per comm mqtt status
```

Salida:
```
--- Estado MQTT ---
Rol: cloud
Broker: <broker-host>:8883
Client ID: <client-id>
Topic Prefix: percepta/v1
QoS Eventos: 1
QoS Telemetría: 0
Estado: [ONLINE] Sesión MQTT validada correctamente.
```

---

## `per comm heartbeat`

Publica un heartbeat por el transporte activo (MQTT).

```bash
per comm heartbeat
```

Salida de éxito: `[OK] Heartbeat MQTT publicado.`

---

## `per comm publish`

Publica un mensaje puntual sobre el transporte activo.

```bash
per comm publish --topic percepta/v1/<node-id>/events --payload '{"kind":"test"}'
per comm publish --topic percepta/v1/<node-id>/telemetry --payload "ok" --qos 1
```

Argumentos: `--topic` (obligatorio), `--payload`, `--qos`

---

## `per comm subscribe-once`

Espera y consume un único mensaje del transporte activo.

```bash
per comm subscribe-once --topic percepta/v1/<node-id>/commands
per comm subscribe-once --topic percepta/v1/<node-id>/commands --timeout 15
```

Argumentos: `--topic` (obligatorio), `--qos`, `--timeout`

---

## Flujo completo: activar broker TLS en producción

### Paso 1 — Desplegar broker en el nodo Cloud

```bash
# En el nodo cloud (broker)
per comm mqtt deploy-broker --advertise-host <ip-publica> --username percepta
```

> Requiere `MQTT_PASSWORD` configurada en `env.local`. Ver [`seccionSecretos.md`](../sistema/seccionSecretos.md).

### Paso 2 — Distribuir el CA a los nodos cliente

```bash
# Desde el nodo broker hacia cada nodo cliente (Linux)
scp ~/.percepta/comm/mqtt/broker/certs/ca.crt <usuario>@<nodo-fog>:/tmp/percepta-ca.crt

# Para nodos Windows: copiar el contenido del ca.crt al nodo manualmente
```

### Paso 3 — Configurar cada nodo cliente (Linux/Fog)

```bash
# En el nodo cliente
per comm mqtt configure-client --broker-host <ip-publica> --ca-cert /tmp/percepta-ca.crt --username percepta
per comm mqtt connect
# → [ONLINE] Sesión MQTT validada correctamente.
```

### Paso 4 — Configurar nodo Edge (Windows)

```powershell
# En el nodo Edge (Windows)
per comm mqtt configure-client --broker-host <ip-publica> --ca-cert "$env:TEMP\percepta-ca.crt" --username percepta
per comm mqtt connect
# → [ONLINE] Sesión MQTT validada correctamente.
```

---

## Tópicos estándar Percepta

```
percepta/v1/<node-id>/events       → eventos del nodo
percepta/v1/<node-id>/telemetry    → telemetría periódica
percepta/v1/<node-id>/commands     → comandos entrantes
percepta/v1/<node-id>/heartbeat    → latido del nodo
percepta/v1/<node-id>/frame/<cam>  → frames de cámara [PENDIENTE Sprint 36]
```

---

## Errores esperables

| Error | Causa |
|---|---|
| `[UNCONFIGURED] No hay endpoint configurado` | No se configuró broker en `config.yaml` |
| `[OFFLINE] not Authorized` | Credenciales ausentes o incorrectas — verificar `env.local` |
| `[OFFLINE] No se pudo establecer sesión MQTT` | Broker caído o no alcanzable |
| `[TIMEOUT] Timeout validando sesión MQTT` | Red lenta o broker no responde |
| `x509: certificate is valid for ... not for ...` | El `--advertise-host` del deploy no coincide con la IP de conexión |
| `Error: --broker-host requerido` | Falta argumento obligatorio en `configure-client` |
| `Error: --password requerido (o MQTT_PASSWORD en env.local)` | Credencial no configurada para `deploy-broker` |
| `Error: docker no está disponible en PATH` | Docker no instalado en el nodo |
| `Error: deploy-broker requiere nodo cloud o fog` | Se intentó desde un nodo edge |
| `Error: deploy-broker solo disponible en Linux` | Se intentó desde Windows |

---

## Próximas incorporaciones `[PENDIENTE]`

| Módulo | Sprint | Capacidad |
|---|---|---|
| Camera streaming | Sprint 36 | `per perceive stream --publish-mqtt` → publica frames por MQTT |
| Dashboard distribuido | Sprint 36 | `per present dashboard` → suscribe frames MQTT y los muestra |
| gRPC | Futuro | Health combinado MQTT + gRPC |
| RTSP | Futuro | Stream de video entre nodos |
