# Core de Comunicación

Gestión del intercambio de datos entre nodos (Edge, Fog, Cloud) mediante mensajes semánticamente tipados (`PerceptaPayload`). Transporte activo: **MQTT TLS**.

---

## Estado por protocolo (VERSION 1.21.0)

| Protocolo | Puerto | Estado | Notas |
|---|---|---|---|
| MQTT TLS | 8883 | **Funcional** | Sprint 35 — CA propia, auth obligatoria, 3 nodos validados |
| MQTT plain | 1883 | Funcional — solo LAN | Sin TLS — no usar en internet abierto |
| gRPC | — | No implementado | Pendiente |
| WebSocket | — | No implementado | Pendiente |
| RTSP | — | No implementado | Pendiente |

---

## Topología de broker

Percepta soporta cuatro modos de topología, configurables en `config.yaml`:

| Modo | Descripción |
|---|---|
| `cloud` | Todos los mensajes pasan por el broker en el VPS |
| `local` | Un nodo Fog actúa como broker de la red local |
| `bridge` | Broker local + reenvío de eventos críticos al cloud |
| `auto` | Usa broker local si está configurado, cloud como fallback |

```yaml
communication:
  broker_topology: "auto"

  local_broker:
    host: "<fog-host>"
    port: 8883
    auto_deploy: true
    bridge_to_cloud: true

  bridge:
    topics_upstream:
      - "percepta/v1/+/evento/+"
      - "percepta/v1/+/alerta/+"
    topics_local:
      - "percepta/v1/+/frame/+"
      - "percepta/v1/+/ldr/+"
```

El modo `auto` permite comunicación Fog↔Edge dentro de la red local aunque internet no esté disponible.

---

## Modos de seguridad

| Modo | TLS | Autenticación | Firmado de payload | ACL |
|---|---|---|---|---|
| `dev` | No | Anónimo | No | No |
| `standard` | Sí | Usuario + contraseña | No | Por rol |
| `strict` | Sí | Cert. por cliente | Sí (HMAC-SHA256) | Por rol |

El modo por defecto es `standard` desde Sprint 35. Cambiar a `dev` requiere editar explícitamente `config.yaml`.

```yaml
communication:
  security_mode: "standard"
```

---

## Roles pub/sub

| Rol | Publica | Suscribe |
|---|---|---|
| `edge` | frame, inference, telemetria | comando, regla, alerta |
| `fog` | frame, ldr, inference, telemetria | comando, regla |
| `cloud` | evento, alerta, regla | frame, ldr, inference, telemetria |

Roles personalizados:

```yaml
communication:
  roles:
    mi_nodo_custom:
      publish:   ["ldr", "telemetria"]
      subscribe: ["comando"]
```

---

## Topics configurables

Template por defecto:

```
{prefix}/{nodo}/{tipo}/{subtopico}
```

```bash
per comm topic list
per comm topic resolve --tipo frame --subtopico cam0
per comm topic resolve --tipo ldr --subtopico s1 --nodo <nodo-id>
```

Topic personalizado en `config.yaml`:

```yaml
communication:
  topic_prefix: "percepta/v1"
  topics:
    mi_sensor: "{prefix}/{nodo}/mi_sensor/{subtopico}"
```

---

## `PerceptaPayload` — tipos semánticos

Todos los mensajes entre nodos tienen tipo explícito. Tipos válidos:

| Tipo | Descripción |
|---|---|
| `frame` | Frame JPEG en base64 desde cámara |
| `ldr` | Lectura de sensor LDR |
| `inference` | Resultado de inferencia IA |
| `telemetria` | Métricas periódicas del nodo |
| `evento` | Evento de dominio (alerta, detección, etc.) |
| `video_chunk` | Chunk de video (pendiente) |
| `stream_ref` | URL de stream RTSP/WebRTC (pendiente) |
| `artefacto_ref` | Referencia a artefacto en disco |

Estructura base:

```json
{
  "tipo": "frame",
  "nodo_origen": "<node-id>",
  "timestamp": 1719000000.123,
  "datos": { ... },
  "firma": null
}
```

---

## Publicar datos inter-nodo

### Frame de cámara

```bash
per comm send-frame --fuente 0 --nodo cloud
per comm send-frame --fuente /dev/video0 --nodo <nodo-destino>
```

Payload generado:

```json
{
  "tipo": "frame",
  "nodo_origen": "<node-id>",
  "timestamp": 1719000000.123,
  "datos": {
    "frame_b64": "<base64 JPEG>",
    "fuente": "0",
    "ancho": 640,
    "alto": 480
  }
}
```

### Lectura LDR

```bash
per comm send-ldr --valor 0.87 --unidad lux --sensor s0 --nodo cloud
```

Payload generado:

```json
{
  "tipo": "ldr",
  "nodo_origen": "<node-id>",
  "timestamp": 1719000000.456,
  "datos": {
    "valor": 0.87,
    "unidad": "lux",
    "sensor": "s0"
  }
}
```

### Resultado de inferencia

```bash
per comm send-inference \
  --modulo traffic \
  --nodo cloud \
  --payload '{"backend":"hf","model":"detr","latencia_ms":901,"detecciones":[]}'
```

Payload generado:

```json
{
  "tipo": "inference",
  "nodo_origen": "<node-id>",
  "timestamp": 1719000000.789,
  "datos": {
    "modulo": "traffic",
    "backend": "hf",
    "model": "facebook/detr-resnet-50",
    "latencia_ms": 901,
    "detecciones": [
      {
        "label": "car",
        "score": 0.997,
        "bbox_xyxy": [40, 219, 57, 245]
      }
    ]
  }
}
```

---

## Gestión del broker

```bash
# Desplegar broker TLS
per comm mqtt deploy-broker --advertise-host <ip-publica> --username percepta

# Eliminar broker
per comm broker delete

# Ver ACL generada
per comm broker acl
```

Ver documentación completa en [`seccionComunicacion.md`](seccionComunicacion.md).

---

## Verificar topics y conectividad

```bash
per comm status
per comm mqtt status
per comm mqtt connect

# Diagnóstico manual
per comm publish --topic percepta/v1/test/ping --payload "hola"
per comm subscribe-once --topic percepta/v1/test/ping --timeout 5
```

---

## Autenticación inter-nodo

El token efímero de sesión se basa en `PERCEPTA_NODE_SECRET`:

```bash
per secrets set PERCEPTA_NODE_SECRET
```

Los tokens de servicios externos (HuggingFace, RunPod) nunca se transmiten entre nodos.

---

## Limitaciones conocidas (VERSION 1.21.0)

### `subscribe-once` — timing

El suscriptor debe estar conectado **antes** de que el publicador envíe. Si el publicador llega primero, el mensaje se pierde (QoS 1 sin sesión persistente). Arrancar el suscriptor primero, luego disparar el publicador.

### Broker solo en Linux

`per comm mqtt deploy-broker` requiere Docker. En Windows Edge no está disponible — el broker debe correr en Fog o Cloud.

### `send-frame` / `send-ldr` / `send-inference` — solo MQTT

Estos comandos solo usan MQTT como transporte, independientemente del protocolo configurado en `config.yaml`. La selección dinámica de protocolo queda pendiente.

---

## Pipeline validado (Sprint 34)

```
Nodo Fog (cam0)
  └─ per comm send-frame --fuente 0 --nodo <nodo-edge>
       └─ MQTT TLS (ssl://<broker>:8883) → PerceptaPayload{tipo:frame, frame_b64:...}
            └─ Nodo Edge — per comm subscribe-once
                 └─ frame decodificado → HF DETR inference
                      └─ 7 detecciones: tv[1.00], dining table[0.99], 5×chair — 630ms
```
