# Visión Aplicada — `per traffic` / `per human` / `per plate`

Comandos de detección perceptual aplicada a casos de uso reales.
Cada módulo tiene tres subcomandos: `detect`, `stream`, `monitor`.

---

## Módulos disponibles

| Comando raíz | Caso de uso | Cámara típica |
|---|---|---|
| `per traffic` | Detección de vehículos, cola y fase semáforo | cam1 (exterior) |
| `per human` | Detección de presencia humana y manos | cam0 (frontal) |
| `per plate` | Detección y lectura de patentes | cam1 (exterior) |

---

## Modos de inferencia

| Flag | Backend | Estado |
|---|---|---|
| `--modo motion` | MOG2 (sustracción de fondo) | Funcional |
| `--modo color` | Detección HSV estática | Funcional |
| `--modo full` | motion + color fusionados (IoU) | Funcional |
| `--modo hf` | HuggingFace Inference API (DETR/YOLO) | `[PENDIENTE]` Sprint 33 |

---

## `per traffic`

### `detect <id>`

Analiza un artefacto ya capturado y devuelve detecciones en JSON.

```bash
per traffic detect art_001
per traffic detect art_001 --modo color
per traffic detect art_001 --confianza 0.4
```

Salida JSON:
```json
{
  "status": "success",
  "data": {
    "vehicles": [
      {"type": "auto", "color": "blanco/plata", "bbox": [120, 80, 95, 60], "confidence": 0.72, "source": "motion"},
      {"type": "colectivo", "color": "amarillo", "bbox": [300, 70, 180, 90], "confidence": 0.81, "source": "color"}
    ],
    "vehicle_count": 2,
    "queue": {
      "vehicle_count": 2,
      "queue_density": 0.08,
      "queue_level": "fluido"
    },
    "modo": "full"
  }
}
```

### `stream <source>`

Procesa frames en secuencia desde una cámara o fuente y emite JSON por línea.

```bash
per traffic stream 1
per traffic stream 1 --modo full --limite 10
per traffic stream 1 --modo hf --limite 5   # [PENDIENTE Sprint 33]
```

Cada línea de salida es un JSON con el resultado del frame procesado.

### `monitor <source>`

Monitor interactivo con visualización OpenCV en tiempo real.

```bash
per traffic monitor 1
per traffic monitor 1 --modo full
per traffic monitor 1 --modo hf            # [PENDIENTE Sprint 33]
```

Controles del monitor:
| Tecla | Acción |
|---|---|
| ESPACIO | Captura y analiza frame actual |
| C | Activar/desactivar detección continua |
| M | Modo motion (MOG2) |
| O | Modo color (HSV) |
| F | Modo full (motion + color) |
| G | Alternar vista gris / color |
| B | Alternar overlay de binarización |
| +/- | Ajustar umbral manual |
| T | Activar/desactivar umbral manual |
| Q / ESC | Salir |

### Lógica de cola y semáforo (CU-01)

| n_vehicles | queue_level | fase_verde (seg) |
|---|---|---|
| 0 | libre | 30 |
| 1–3 | fluido | 45 |
| 4–7 | moderado | 60 |
| ≥ 8 | congestionado | 75–90 |

### Clasificación de vehículos

| Tipo | Criterio |
|---|---|
| `moto` | Área relativa < 0.8% del frame |
| `auto` | Área media, ratio < 2.2 |
| `colectivo` | Ratio > 2.2 o área > 7% del frame |

---

## `per human`

### `detect <id>`

```bash
per human detect art_001
per human detect art_001 --confianza 0.5
```

Salida JSON:
```json
{
  "status": "success",
  "data": {
    "humans": [
      {"type": "body", "bbox": [200, 80, 60, 150], "confidence": 0.78, "source": "haar"},
      {"type": "hand", "bbox": [310, 120, 40, 40], "confidence": 0.61, "source": "skin"}
    ],
    "human_count": 1,
    "hand_count": 1
  }
}
```

### `stream <source>`

```bash
per human stream 0
per human stream 0 --limite 20
```

### `monitor <source>`

```bash
per human monitor 0
```

### Detección dual (método clásico actual)

| Método | Detecta | Limitación conocida |
|---|---|---|
| Haar Cascade (`haarcascade_fullbody.xml`) | Cuerpos completos | Bajo recall en vista cenital |
| Skin HSV | Manos por color de piel | Falsos positivos con superficies claras iluminadas |
| MOG2 | Movimiento (body+motion) | Necesita warmup; no detecta personas estáticas |

> Las limitaciones de los métodos clásicos se resuelven en Sprint 34 con HF (YOLO-Pose / ViTPose).

---

## `per plate`

### `detect <id>`

```bash
per plate detect art_001
```

Salida JSON:
```json
{
  "status": "success",
  "data": {
    "plates": [
      {
        "text": "AB123CD",
        "bbox": [250, 180, 120, 35],
        "confidence": 0.65,
        "pais": "AR"
      }
    ],
    "plate_count": 1
  }
}
```

### `stream <source>`

```bash
per plate stream 1
per plate stream 1 --limite 10
```

### `monitor <source>`

```bash
per plate monitor 1
```

### Formatos de patente reconocidos

| País | Formato | Ejemplo |
|---|---|---|
| AR (nuevo) | 2 letras + 3 dígitos + 2 letras | AB123CD |
| AR (viejo) | 3 letras + 3 dígitos | ABC123 |

### OCR clásico (método actual)

Pipeline: umbralización (Otsu) → segmentación por contornos → proyección horizontal → matching de caracteres.

Limitaciones conocidas (deuda Épica 10):
- Falla con blur, ángulo o iluminación despareja.
- Otsu falla con patentes de fondo claro y letras claras.
- Se resuelve en Sprint 35 con TrOCR vía HF.

---

## Contrato de salida unificado (los 3 módulos)

```json
{
  "status": "success | error",
  "message": "descripción operativa",
  "data": { ... },
  "linaje": [
    {
      "seq": 1,
      "action": "detección_vehículos",
      "timestamp": "2026-06-21T14:30:00Z",
      "tool": "percepta_python_engine",
      "parameters": { "modo": "full", "confianza_min": 0.3 },
      "runtime_ms": 85.4
    }
  ],
  "execution_metadata": {
    "total_time_ms": 112.3,
    "python_version": "3.13.3"
  }
}
```
