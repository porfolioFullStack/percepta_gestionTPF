# Preprocesamiento — `per preprocess`

Operaciones de acondicionamiento de imágenes: corrección, filtrado y transformaciones geométricas.
No modifican el significado semántico del dato, solo su forma.

Todos los comandos operan sobre un artefacto registrado (`<id>`) o sobre una ruta directa (`<path>`).

---

## Canales — `per preprocess channels`

### `split [id]`
Separa los canales de una imagen (RGB → R, G, B individuales).
```bash
per preprocess channels split art_001
```

### `merge [ids...]`
Une canales separados en una imagen.
```bash
per preprocess channels merge ch_r ch_g ch_b
```

### `extract [id] [indice]`
Extrae un canal específico (0=R, 1=G, 2=B).
```bash
per preprocess channels extract art_001 0
```

---

## Ajustes — `per preprocess adjust`

### `brightness [id] [valor]`
Ajuste de brillo (-100 a +100).
```bash
per preprocess adjust brightness art_001 20
```

### `saturation [id] [valor]`
Ajuste de saturación.
```bash
per preprocess adjust saturation art_001 1.5
```

### `gamma [id] [valor]`
Corrección gamma (>1 aclara, <1 oscurece).
```bash
per preprocess adjust gamma art_001 1.2
```

### `whitebalance [id]`
Balance de blancos automático.
```bash
per preprocess adjust whitebalance art_001
```

### `shadows [id] [nivel]`
Ajuste de sombras y luces.
```bash
per preprocess adjust shadows art_001 30
```

### `invert [id]`
Inversión de colores (negativo).
```bash
per preprocess adjust invert art_001
```

---

## Filtros — `per preprocess filter`

### `blur [id] [tipo]`
Suavizado. Tipos: `gauss` | `median` | `bilateral`.
```bash
per preprocess filter blur art_001 gauss
per preprocess filter blur art_001 median
```

### `denoise [id]`
Eliminación de ruido adaptativa.
```bash
per preprocess filter denoise art_001
```

### `sharpen [id]`
Enfoque / nitidez.
```bash
per preprocess filter sharpen art_001
```

### `morpho [id] [op]`
Operaciones morfológicas. Ops: `dilate` | `erode` | `open` | `close`.
```bash
per preprocess filter morpho art_001 dilate
per preprocess filter morpho art_001 open
```

### `threshold [id]`
Umbralización. Por defecto usa Otsu automático.
```bash
per preprocess filter threshold art_001
per preprocess filter threshold art_001 --thresh 127
```

### `grayscale [id]`
Conversión a escala de grises.
```bash
per preprocess filter grayscale art_001
```

### `tensor-export [id]`
Exporta la imagen como tensor numpy `.npy`.
```bash
per preprocess filter tensor-export art_001
```

---

## Transformaciones — `per preprocess transform`

### `resize [id] [w] [h]`
Redimensiona la imagen.
```bash
per preprocess transform resize art_001 640 480
```

### `crop [id] [x] [y] [w] [h]`
Recorte de región de interés.
```bash
per preprocess transform crop art_001 100 50 400 300
```

### `rotate [id] [angulo]`
Rotación en grados (positivo = antihorario).
```bash
per preprocess transform rotate art_001 90
per preprocess transform rotate art_001 -45
```

### `flip [id] [modo]`
Espejo. Modos: `h` (horizontal) | `v` (vertical) | `hv` (ambos).
```bash
per preprocess transform flip art_001 h
```

### `perspective [id]`
Corrección de perspectiva (requiere puntos de referencia en config).
```bash
per preprocess transform perspective art_001
```

### `undistort [id]`
Corrección de distorsión de lente usando parámetros de calibración.
```bash
per preprocess transform undistort art_001
```

---

## Pipeline típico de tráfico (validado)

```bash
per perceive capture --source 1              # captura cam1 → art_001
per preprocess filter grayscale art_001       # → art_001_gray
per preprocess filter blur art_001_gray gauss # suavizado
per preprocess filter threshold art_001_blur  # Otsu
per process vision edges art_001_thresh       # bordes (Canny)
per process vision contours art_001_edges     # contornos
per process ldr generate art_001              # LDR
```

Validado con evidencia en `sandbox/reports/go_cli_contract_report.json` (6/6 success).

---

## Formato de artefacto de salida

Cada comando genera un nuevo artefacto con sufijo descriptivo y lo registra en el índice:
```
art_001_gray.png
art_001_gray_blur.png
art_001_gray_blur_thresh.png
```

La ruta de salida se resuelve automáticamente. Se puede sobreescribir con `--output <ruta>`.
