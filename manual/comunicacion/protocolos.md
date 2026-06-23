# Protocolos inter-nodo

Definición de los protocolos de transporte disponibles en Percepta, su estado y sus contratos de mensaje.

---

## Estado por protocolo (VERSION 1.21.0)

| Protocolo | Puerto | Estado |
|---|---|---|
| MQTT TLS | 8883 | **Funcional** — transporte principal entre nodos |
| MQTT plain | 1883 | Funcional — solo red local / SSH tunnel |
| HTTP/S | — | No implementado como transporte de nodo |
| WebSocket | — | No implementado (solo WSS proxy en broker TLS) |
| gRPC | — | No implementado |
| RTSP | — | No implementado |

---

## MQTT TLS — transporte principal

### Especificaciones técnicas

| Parámetro | Valor |
|---|---|
| Broker | `eclipse-mosquitto:2.0.20` en Docker |
| Puerto | `8883` (MQTT sobre TLS) |
| Puerto WebSocket | `9001` (WebSocket TLS, accesible via proxy nginx en `/mqtt`) |
| TLS versión mínima | TLS 1.2 |
| Certificado servidor | X.509 v3, CA propia (Go `crypto/x509`), SAN con IP pública del broker |
| Autenticación | Usuario + contraseña (obligatoria — no se admiten conexiones anónimas) |
| QoS telemetría | 0 (best effort) |
| QoS eventos | 1 (at least once) |
| Keep-alive | 60 s |

### Estructura de topics

```
percepta/v1/<node-id>/<tipo>/<subtopico>
```

| Segmento | Descripción |
|---|---|
| `percepta/v1` | Prefijo fijo — versión del protocolo |
| `<node-id>` | Identificador del nodo origen (ej. `node-fog-01`, `node-edge-01`) |
| `<tipo>` | Tipo semántico del mensaje (ver tabla abajo) |
| `<subtopico>` | Discriminador opcional (cámara, sensor, etc.) |

Topics estándar por tipo:

| Tipo | Topic ejemplo | Descripción |
|---|---|---|
| `frame` | `percepta/v1/<node-id>/frame/cam0` | Frame JPEG de cámara |
| `ldr` | `percepta/v1/<node-id>/ldr/s0` | Lectura de sensor LDR |
| `inference` | `percepta/v1/<node-id>/inference/traffic` | Resultado de inferencia |
| `telemetria` | `percepta/v1/<node-id>/telemetria` | Métricas periódicas del nodo |
| `heartbeat` | `percepta/v1/<node-id>/heartbeat` | Latido del nodo |
| `evento` | `percepta/v1/<node-id>/evento/alerta` | Evento de dominio |
| `comando` | `percepta/v1/<node-id>/comando` | Comando entrante |
| `frame/stream` | `percepta/v1/<node-id>/frame/stream` | Stream distribuido (Sprint 36) |

### Formato de payload — `PerceptaPayload`

Todos los mensajes MQTT de Percepta son JSON con este envoltorio:

```json
{
  "tipo": "<tipo>",
  "nodo_origen": "<node-id>",
  "timestamp": 1719000000.123,
  "datos": { ... },
  "firma": null
}
```

El campo `firma` es `null` en `security_mode: standard`. En `security_mode: strict` contendrá HMAC-SHA256 del payload (pendiente de implementación).

### Payloads por tipo

**frame:**
```json
{
  "tipo": "frame",
  "nodo_origen": "node-fog-01",
  "timestamp": 1719000000.123,
  "datos": {
    "frame_b64": "<base64 JPEG>",
    "fuente": "0",
    "ancho": 640,
    "alto": 480
  }
}
```

**ldr:**
```json
{
  "tipo": "ldr",
  "nodo_origen": "node-fog-01",
  "timestamp": 1719000000.456,
  "datos": {
    "valor": 0.87,
    "unidad": "lux",
    "sensor": "s0"
  }
}
```

**inference:**
```json
{
  "tipo": "inference",
  "nodo_origen": "node-edge-01",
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

**heartbeat:**
```json
{
  "tipo": "heartbeat",
  "nodo_origen": "node-edge-01",
  "timestamp": 1719000000.000,
  "datos": {
    "version": "1.21.0",
    "uptime_s": 3600
  }
}
```

---

## MQTT plain — uso en red local

Puerto 1883, sin TLS, sin autenticación (modo `dev`). Solo aceptable dentro de una red local controlada. No exponer en internet abierto.

Escenario válido: Fog y Edge en la misma red local, sin VPS disponible.

Para conectividad cross-subnet sin TLS: tunnel SSH.

```bash
# Crear tunnel local desde nodo Edge al broker en Fog
ssh -N -L 1883:localhost:1883 <usuario>@<fog-host>
```

---

## WebSocket TLS — acceso desde browser

El broker TLS expone WebSocket en el puerto 9001. Accesible desde navegadores vía proxy nginx en `wss://<broker-host>/mqtt`.

El snippet nginx se imprime automáticamente al hacer `per comm mqtt deploy-broker`. Ver [`seccionComunicacion.md`](seccionComunicacion.md).

No requiere configuración adicional en Percepta — los nodos usan siempre puerto 8883 (MQTT nativo sobre TLS).

---

## Protocolos pendientes

| Protocolo | Caso de uso previsto | Sprint estimado |
|---|---|---|
| RTSP | Stream de video entre nodos en tiempo real | Futuro |
| WebRTC | Stream con baja latencia, browser-to-node | Futuro |
| gRPC | Health distribuido, comandos síncronos | Futuro |
| HTTP/S | Transfer de artefactos grandes (modelos, datasets) | Futuro |
