# Contrato Unificado de Inferencia

Percepta normaliza las respuestas de todos los backends de inferencia a un schema único — `InferenceResult` — de forma que el código consumidor (dashboards, comunicación inter-nodo, análisis) trabaja igual independientemente de si la detección vino de HuggingFace, RunPod o un detector clásico local.

---

## Schema `InferenceResult`

| Campo | Tipo | Descripción |
|---|---|---|
| `backend` | str | Origen: `"hf"`, `"runpod"`, `"local"` |
| `model` | str | ID del modelo usado |
| `detecciones` | lista | Lista de `Deteccion` |
| `latencia_ms` | float | Tiempo de inferencia en milisegundos |
| `timestamp` | str | ISO 8601 UTC |
| `frame_shape` | tuple | `(alto, ancho, canales)` del frame procesado |
| `fuente` | str | Origen del frame: `"cam0"`, ruta, URL |

## Schema `Deteccion`

| Campo | Tipo | Descripción |
|---|---|---|
| `label` | str | Nombre de clase (`"car"`, `"person"`, etc.) |
| `score` | float | Confianza en rango [0, 1] |
| `bbox_xyxy` | tuple | Coordenadas `(x1, y1, x2, y2)` en píxeles |
| `clase_id` | int | Índice de clase (disponible en RunPod/YOLO) |

---

## Adaptadores por backend

Módulo: `python/core/procesamiento/adaptadores.py`

### `adaptar_hf(resp_json, model, latencia_ms, fuente, frame_shape)`

Convierte la respuesta de HuggingFace Inference API (object-detection):
```json
[{"label": "car", "score": 0.99, "box": {"xmin":120,"ymin":45,"xmax":380,"ymax":210}}]
```

### `adaptar_runpod(resp_json, model, latencia_ms, fuente, frame_shape)`

Convierte la respuesta de RunPod Serverless YOLO:
```json
{"detections": [{"label":"person","class_id":0,"score":0.61,"bbox_xyxy":[911,468,954,567]}]}
```

### `adaptar_clasico(contornos, labels, model, latencia_ms, fuente, frame_shape)`

Convierte contornos OpenCV (MOG2, Haar) a `InferenceResult`. El `score` es `1.0` ya que los detectores clásicos no producen probabilidades.

---

## Métodos de `InferenceResult`

### `filtrar(labels, score_min)`

Retorna una copia con solo las detecciones que cumplen ambos criterios:

```python
resultado = adaptar_hf(resp, model, latencia)
vehiculos = resultado.filtrar(labels=["car", "bus", "truck"], score_min=0.3)
```

### `a_dict()`

Serializa el resultado completo a dict JSON-compatible para linaje, MQTT o almacenamiento.
