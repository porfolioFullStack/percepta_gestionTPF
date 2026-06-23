# Paneles estándar — `paneles_estandar.py`

Paneles reutilizables para `BaseDashboard`. Implementados en Sprint 34 — VERSION 1.21.0.

Módulo: `core/visualizacion/paneles_estandar.py`

Cada función devuelve un `Panel` preconfigurado con su `render_fn`. Se pueden usar directamente o como punto de partida para variantes personalizadas.

---

## `panel_live_cam`

Video en tiempo real desde la fuente activa.

```python
panel_live_cam(
    nombre: str = "TL",
    x: int = 0, y: int = 0,
    ancho: int = 640, alto: int = 360
) -> Panel
```

Lee `estado["frame_live"]` — se actualiza automáticamente si se pasa `source` a `BaseDashboard.run()`.

Cuando no hay señal muestra: `"Sin señal de cámara"`.

---

## `panel_capture_original`

Último frame capturado sin procesar.

```python
panel_capture_original(
    nombre: str = "TR",
    x: int = 640, y: int = 0,
    ancho: int = 640, alto: int = 360
) -> Panel
```

Lee `estado["frame_capturado"]`. Cuando no hay captura muestra instrucción `"Presione [c] para capturar"`.

---

## `panel_capture_processed`

Frame con overlays de inferencia (bboxes, labels dibujados).

```python
panel_capture_processed(
    nombre: str = "BR",
    x: int = 640, y: int = 360,
    ancho: int = 640, alto: int = 360
) -> Panel
```

Lee `estado["frame_procesado"]`. Típicamente el caller aplica los overlays antes de poner el frame en `frame_procesado`.

---

## `panel_status`

Estado del sistema: backend activo, modelo, latencia, HTTP status, contadores, teclas disponibles.

```python
panel_status(
    nombre: str = "BL",
    x: int = 0, y: int = 360,
    ancho: int = 640, alto: int = 360
) -> Panel
```

Lee del estado:

| Clave | Descripción |
|---|---|
| `backend` | Nombre del backend activo (`hf`, `runpod`, `local`) |
| `model` | Nombre del modelo |
| `latencia_ms` | Última latencia de inferencia en ms |
| `http_status` | Código HTTP de la última llamada a API |
| `n_capturas` | Contador de capturas realizadas |
| `n_detecciones` | Contador de detecciones acumuladas |
| `_teclas_desc` | Descripción de teclas (generado por `MapaTeclas`) |
| `_msg_temporal` | Mensaje de feedback temporal (visible 3 s) |
| `_msg_ts` | Timestamp del mensaje temporal |

Fondo oscuro (`30, 30, 30`) con texto verde claro. Diseñado para panel inferior izquierdo en layout 2x2.

---

## `panel_inference_overlay`

Bboxes y labels dibujados sobre el frame. Compatible con `InferenceResult` de cualquier backend (HF, RunPod, clásico).

```python
panel_inference_overlay(
    nombre: str = "BR",
    x: int = 640, y: int = 360,
    ancho: int = 640, alto: int = 360,
    colores: dict | None = None   # {label: (B, G, R)}
) -> Panel
```

Lee del estado:
- `estado["frame_capturado"]` como base (o `frame_live` si no hay captura)
- `estado["inference_result"]` — objeto `InferenceResult`

Escala las coordenadas de bbox al tamaño del panel automáticamente. El parámetro `colores` permite asignar un color BGR por label:

```python
panel_inference_overlay(colores={
    "car":    (0, 200, 60),
    "person": (0, 100, 255),
    "truck":  (0, 150, 200),
})
```

Si no se especifica color para un label, usa `(0, 200, 60)` por defecto.

---

## `panel_ldr_chart`

Serie temporal de lecturas LDR como gráfico de barras verticales.

```python
panel_ldr_chart(
    nombre: str = "TR",
    x: int = 640, y: int = 0,
    ancho: int = 640, alto: int = 360,
    max_puntos: int = 60
) -> Panel
```

Lee `estado["ldr_historial"]` — lista de `float`. Mantiene los últimos `max_puntos` valores. Las barras se normalizan al máximo del período visible. Muestra el valor actual en texto.

Fondo oscuro (`20, 20, 20`) con barras verdes.

---

## `panel_metrics_bar`

Barras de latencia por frame. Útil para dashboards de ráfaga (inferencia sobre múltiples frames consecutivos).

```python
panel_metrics_bar(
    nombre: str = "BL",
    x: int = 0, y: int = 360,
    ancho: int = 640, alto: int = 360
) -> Panel
```

Lee `estado["metricas_frames"]` — lista de dicts con clave `latencia_ms`.

Las barras se colorean según latencia:
- Verde (`0, 180, 80`): latencia ≤ 3000 ms
- Azul (`0, 80, 200`): latencia > 3000 ms (cold start u overhead)

Muestra cantidad de frames procesados y latencia máxima.

---

## Layout 2x2 estándar

Posicionamiento por defecto de cada panel en un canvas 1280×720:

```
┌──────────────────┬──────────────────┐
│  LiveCam  (TL)   │ CaptureOrig (TR) │
│  0,0  640×360    │  640,0  640×360  │
├──────────────────┼──────────────────┤
│  Status   (BL)   │ Overlay    (BR)  │
│  0,360  640×360  │ 640,360  640×360 │
└──────────────────┴──────────────────┘
```

Uso con `layout_2x2()`:

```python
db = BaseDashboard("Dashboard", 1280, 720)
db.layout_2x2()
# db.panel("TL"), db.panel("TR"), db.panel("BL"), db.panel("BR") ya creados
# Asignar render a cada uno con set_render() o reemplazar con panel_*()
```

---

## Registro de estado — convención

Para que los paneles reciban los datos correctos, el código de aplicación debe escribir en el estado antes de cada tick:

```python
# En el handler de captura / inferencia
db.set_state("frame_capturado", frame)
db.set_state("inference_result", resultado)   # InferenceResult
db.set_state("backend",     resultado.backend)
db.set_state("model",       resultado.model)
db.set_state("latencia_ms", resultado.latencia_ms)
db.set_state("n_detecciones", len(resultado.detecciones))
```
