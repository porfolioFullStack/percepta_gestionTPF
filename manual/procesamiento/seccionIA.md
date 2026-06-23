# Inteligencia Artificial — `per process ai` + Capa Cloud

El core de IA de Percepta se divide en dos capas:

1. **IA local** — `per process ai`: modelos en el nodo (CPU), basados en OpenCV y frameworks ligeros.
2. **IA cloud** — HuggingFace / RunPod: inferencia GPU serverless vía HTTP, sin GPU local.

---

## `per process ai` — IA local

### `detect [id]`

Detección de objetos sobre un artefacto. Usa Haar Cascade por defecto.

```bash
per process ai detect <id-artefacto>
per process ai detect <id-artefacto> --modelo haar
```

### `face [id]`

Reconocimiento facial con Haar Cascade + CLAHE (ecualización adaptativa de histograma).

```bash
per process ai face <id-artefacto>
```

Parámetros configurables:

| Parámetro | Default | Descripción |
|---|---|---|
| `scale_factor` | `1.05` | Factor de escala de la pirámide |
| `min_neighbors` | `3` | Vecinos mínimos para confirmar detección |
| `min_size` | `20` | Tamaño mínimo de rostro (px) |
| `equalize` | `true` | Aplica CLAHE antes de detectar |

Salida:
```json
{
  "faces": [{"bbox": [x, y, w, h], "confidence": 0.82}],
  "face_count": 1
}
```

### `ocr [id]`

OCR clásico de texto en imagen. Método: segmentación de contornos + proyección horizontal.

```bash
per process ai ocr <id-artefacto>
```

### `classify [id]`

Clasificación de imagen (clase dominante).

```bash
per process ai classify <id-artefacto>
```

### `segment [id]`

Segmentación semántica.

```bash
per process ai segment <id-artefacto>
```

### `sr [id]`

Super-resolución — aumenta resolución de imagen.

```bash
per process ai sr <id-artefacto>
```

---

## Capa cloud — HuggingFace Inference API

**Estado:** Funcional — validado en 3 nodos (Sprint 33 — VERSION 1.20.4)

### Arquitectura

```
per traffic/human/plate --modo hf
  └─► python/vision_aplicada/_hf_client.py
        └─► POST https://api-inference.huggingface.co/models/<modelo>
              Content-Type: image/jpeg
              Authorization: Bearer {API_TOKEN_HUGGINFACE}
              Body: bytes JPEG del frame
        └─► JSON: [{label, score, box: {xmin,ymin,xmax,ymax}}]
  └─► adaptar_hf() → InferenceResult
  └─► filtrado por whitelist + conf_min
  └─► lógica de dominio (analizar_cola, etc.)
```

### Credenciales

Token leído desde `env.local` → `API_TOKEN_HUGGINFACE`. Nunca se hardcodea ni se commitea.

```bash
per secrets set API_TOKEN_HUGGINFACE
```

### Función principal `hf_detect`

```python
hf_detect(
    frame_bgr: np.ndarray,
    model_id: str,
    token: str,
    conf_min: float = 0.3,
    whitelist: list[str] = None
) -> tuple[list[dict], float]   # (detecciones, latencia_ms)
```

Comportamiento:
- Encode frame como JPEG → POST a HF Inference API
- Retry automático ante HTTP 503: 3 intentos con espera de 20 s entre cada uno
- Timeout por request: 30 s
- Retorna `[]` ante cualquier error — el caller decide si usa fallback local
- Registra latencia medida desde el envío hasta la respuesta completa

### Contrato de respuesta HF

```json
[
  {
    "label": "car",
    "score": 0.997,
    "box": { "xmin": 40, "ymin": 219, "xmax": 57, "ymax": 245 }
  }
]
```

La conversión al contrato `InferenceResult` la realiza `adaptar_hf()` en `core/procesamiento/adaptadores.py`.

### Latencias observadas

| Condición | Latencia |
|---|---|
| Cold start (primer request, plan Pro / ZeroGPU H200) | 4800–28000 ms |
| Warm (modelo ya cargado en GPU) | ~901 ms (p50) |
| Timeout máximo configurado | 30 000 ms |

Mitigación de cold start: el retry ante 503 espera 20 s antes de reintentar — tiempo suficiente para que el worker arranque.

### Modelos prioritarios

| Caso de uso | Modelo HF |
|---|---|
| Vehículos / cola de tráfico | `facebook/detr-resnet-50` |
| Vehículos (alternativa) | `PekingU/rtdetr_r50vd` |
| OCR patentes | `microsoft/trocr-base-printed` |

---

## Capa cloud — RunPod Serverless (YOLO11n)

**Estado:** Funcional — validado en Sprint 34 — VERSION 1.21.0

Worker YOLO11n deployado en RunPod como endpoint serverless. Integrado vía `_rl_client.py`.

### Arquitectura

```
per <módulo> --modo runpod
  └─► python/vision_aplicada/_rl_client.py
        └─► POST https://api.runpod.ai/v2/<ENDPOINT_ID>/runsync
              Authorization: Bearer {API_TOKEN_RUNPOD}
              Body: {"input": {"image_base64": "...", "conf": 0.25, "imgsz": 640}}
        └─► {"output": {"detections": [{label, class_id, score, bbox_xyxy}]}}
  └─► adaptar_runpod() → InferenceResult
```

### Credenciales

Token leído desde `env.local` → `API_TOKEN_RUNPOD`. Nunca se commitea.

```bash
per secrets set API_TOKEN_RUNPOD
```

### Contrato de request

```json
{
  "input": {
    "image_base64": "<base64 JPEG>",
    "conf": 0.25,
    "imgsz": 640
  }
}
```

### Contrato de respuesta RunPod

```json
{
  "output": {
    "detections": [
      {
        "label": "car",
        "class_id": 2,
        "score": 0.91,
        "bbox_xyxy": [120, 85, 340, 210]
      }
    ]
  }
}
```

La conversión al contrato `InferenceResult` la realiza `adaptar_runpod()` en `core/procesamiento/adaptadores.py`.

### Latencias observadas

| Condición | Latencia |
|---|---|
| Warm (L40S 48 GB, modelo cargado) | ~937 ms |

---

## Adaptadores de backend — `adaptadores.py`

El módulo `core/procesamiento/adaptadores.py` normaliza la respuesta de cualquier backend al contrato `InferenceResult`.

### `adaptar_hf(resp_json, model, latencia_ms, fuente, frame_shape)`

Convierte respuesta HF object-detection (`[{label, score, box:{xmin,ymin,xmax,ymax}}]`) a `InferenceResult` con `bbox_xyxy`.

### `adaptar_runpod(resp_json, model, latencia_ms, fuente, frame_shape)`

Convierte respuesta RunPod YOLO (`{detections:[{label, class_id, score, bbox_xyxy}]}`) a `InferenceResult`.

### `adaptar_clasico(contornos, labels, model, latencia_ms, fuente, frame_shape)`

Convierte contornos cv2 (`cv2.boundingRect`) + lista de labels a `InferenceResult`. Score fijo = 1.0 (detección determinística).

### Uso

```python
from core.procesamiento.adaptadores import adaptar_hf, adaptar_runpod, adaptar_clasico

# Desde HF
resultado = adaptar_hf(hf_json, model_id="facebook/detr-resnet-50", latencia_ms=901.0)

# Desde RunPod
resultado = adaptar_runpod(rp_json, model="yolo11n", latencia_ms=937.0)

# Desde clásico
resultado = adaptar_clasico(contornos, labels=["vehiculo"]*len(contornos), model="mog2")
```

---

## Deuda técnica IA local (métodos clásicos)

| ID | Descripción | Resuelto por |
|---|---|---|
| DT-E10-001 | Haar + skin HSV → falsos positivos en manos | HF Pose (pendiente) |
| DT-E10-002 | MOG2 no detecta objetos estáticos | HF DETR (Sprint 33) |
| DT-E10-004 | OCR clásico falla con blur / ángulo / iluminación | TrOCR (pendiente) |
| DT-E10-007 | Haar fullbody bajo recall en vista cenital | YOLO-Pose (pendiente) |

---

## Estado de sprints Épica 10

| Sprint | Módulo | Estado |
|---|---|---|
| S33 | `_hf_client.py` + `per traffic --modo hf` (DETR) | Cerrado — VERSION 1.20.4 |
| S34 | Core comunicación + RunPod (`_rl_client.py`) + adaptadores | Cerrado — VERSION 1.21.0 |
| S35 | Deploy cycle + MQTT TLS + secretos Go | Cerrado — VERSION 1.21.0 |
| S36 | Camera streaming distribuido via MQTT | Pendiente |
| S37 | OCR patentes via TrOCR (`per plate --modelo trocr`) | Pendiente |
