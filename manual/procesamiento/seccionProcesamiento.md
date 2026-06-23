# Procesamiento — `per process`

Transformaciones, extracción de características, visión clásica, video y LDR.
Aquí se modifica y crea información nueva a partir del dato original.

---

## Matriz y tensores — `per process matrix`

### `info [id]`
Muestra dimensiones, tipo, min/max y estadísticas del artefacto.
```bash
per process matrix info art_001
```

### `getpixel [id] [x] [y]`
Lee el valor de un píxel en coordenadas (x, y).
```bash
per process matrix getpixel art_001 320 240
```

### `setpixel [id] [x] [y] [val]`
Escribe un valor en un píxel.
```bash
per process matrix setpixel art_001 320 240 255
```

### `tensor-create`
Crea un tensor vacío con dimensiones especificadas.
```bash
per process matrix tensor-create --shape 640 480 3
```

### `math [id] [op]`
Operación matemática sobre la matriz. Ops: `add` | `sub` | `mul` | `div` | `norm`.
```bash
per process matrix math art_001 norm
```

---

## Visión clásica — `per process vision`

### `edges [id]`
Detección de bordes (Canny).
```bash
per process vision edges art_001
```

### `enhance [id]`
Realce de bordes y contraste local.
```bash
per process vision enhance art_001
```

### `lines [id]`
Detección de líneas rectas (Hough).
```bash
per process vision lines art_001
```

### `circles [id]`
Detección de círculos (Hough circular).
```bash
per process vision circles art_001
```

### `corners [id]`
Detección de esquinas (Harris / Shi-Tomasi).
```bash
per process vision corners art_001
```

### `contours [id]`
Extracción de contornos externos.
```bash
per process vision contours art_001
```

---

## Características — `per process features`

### `extract [id]`
Extrae descriptores locales (ORB / SIFT según config).
```bash
per process features extract art_001
```

### `match [idA] [idB]`
Empareja descriptores entre dos artefactos.
```bash
per process features match art_001 art_002
```

### `histogram [id]`
Calcula y exporta histograma de la imagen.
```bash
per process features histogram art_001
```

---

## Video — `per process video`

### `extractframes [id]`
Extrae frames de un video como artefactos individuales.
```bash
per process video extractframes video_001
```

### `detectmotion [id]`
Detección de movimiento con sustracción de fondo (MOG2).
```bash
per process video detectmotion video_001
```

### `stabilize [id]`
Estabilización de secuencia de video.
```bash
per process video stabilize video_001
```

### `speed [id] [factor]`
Cambia la velocidad del video (factor < 1 = cámara lenta, > 1 = acelerado).
```bash
per process video speed video_001 0.5
```

### `track [id]`
Seguimiento de objetos en secuencia.
```bash
per process video track video_001
```

### `encode [id] [codec]`
Recodifica el video con el codec especificado.
```bash
per process video encode video_001 h264
```

---

## LDR — `per process ldr`

LDR (Low Data Representation) es la representación compacta del artefacto para almacenamiento y comparación eficiente.

### `generate [id]`
Genera el LDR del artefacto.
```bash
per process ldr generate art_001
```

Salida: vector numérico compacto registrado junto al artefacto en el índice.

### `compare [idA] [idB]`
Compara dos LDR y devuelve distancia/similitud.
```bash
per process ldr compare art_001 art_002
```

### `export [id]`
Exporta el LDR como archivo `.npy` o `.json`.
```bash
per process ldr export art_001
```

---

## IA — `per process ai`

Ver [seccionIA.md](seccionIA.md) para la documentación completa.

| Comando | Descripción | Estado |
|---|---|---|
| `per process ai detect [id]` | Detección de objetos | Haar/clásico funcional; HF en Sprint 33 |
| `per process ai face [id]` | Reconocimiento facial | Haar Cascade + CLAHE funcional |
| `per process ai ocr [id]` | OCR de texto | Clásico funcional; TrOCR en Sprint 35 |
| `per process ai classify [id]` | Clasificación de imagen | Funcional |
| `per process ai segment [id]` | Segmentación semántica | Funcional |
| `per process ai sr [id]` | Super-resolución | Funcional |

---

## Dataset y modelos (gestión)

### `per process dataset`

| Comando | Descripción |
|---|---|
| `prepare [ruta]` | Prepara dataset para entrenamiento |
| `train` | Inicia entrenamiento de modelo |
| `tune` | Ajuste de hiperparámetros |
| `evaluate` | Evaluación de rendimiento |
| `export` | Exporta modelo entrenado |

### `per process model`

| Comando | Descripción |
|---|---|
| `load [id]` | Carga modelo en memoria |
| `verify [id]` | Verifica integridad y compatibilidad del modelo |
