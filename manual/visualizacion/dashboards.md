# BaseDashboard — Visualización OpenCV

Clase base reutilizable para todos los dashboards OpenCV de Percepta. Implementada en Sprint 34 — VERSION 1.21.0.

Módulo: `core/visualizacion/base_dashboard.py`

---

## Propósito

`BaseDashboard` centraliza el loop de visualización, la gestión de paneles, el manejo de teclas y la persistencia de frames. Todos los dashboards de Percepta heredan de esta clase — no se duplica lógica de ventana ni de ciclo de render.

---

## Uso básico

```python
from core.visualizacion.base_dashboard import BaseDashboard, Panel
from core.visualizacion.paneles_estandar import panel_live_cam, panel_status

db = BaseDashboard(titulo="Mi Dashboard", ancho=1280, alto=720)
db.layout_2x2()
db.panel("TL").set_render(panel_live_cam().render.__func__)  # o usar paneles_estandar directamente
db.on_key("s", lambda: db.save_frame("TL"), "Guardar frame")
db.run(source=0)
```

Patrón recomendado — layout 2x2 con paneles estándar:

```python
from core.visualizacion.base_dashboard import BaseDashboard
from core.visualizacion.paneles_estandar import (
    panel_live_cam, panel_capture_original,
    panel_inference_overlay, panel_status
)

db = BaseDashboard("Percepta Vision", 1280, 720)
w2, h2 = 640, 360

db.add_panel(panel_live_cam("TL", 0, 0, w2, h2))
db.add_panel(panel_capture_original("TR", w2, 0, w2, h2))
db.add_panel(panel_inference_overlay("BR", w2, h2, w2, h2))
db.add_panel(panel_status("BL", 0, h2, w2, h2))

db.on_key("c", capturar, "Capturar frame")
db.run(source=0)
```

---

## Constructor

```python
BaseDashboard(
    titulo: str,
    ancho: int = 1280,
    alto: int = 720,
    assets_dir: str | None = None
)
```

| Parámetro | Default | Descripción |
|---|---|---|
| `titulo` | — | Título de la ventana OpenCV |
| `ancho` | `1280` | Ancho del canvas en píxeles |
| `alto` | `720` | Alto del canvas en píxeles |
| `assets_dir` | `~/.percepta/artifacts` | Directorio donde se guardan frames capturados |

---

## Métodos principales

### Paneles

```python
db.add_panel(panel: Panel) -> BaseDashboard
db.panel(nombre: str) -> Panel | None
db.layout_2x2() -> BaseDashboard   # crea TL, TR, BL, BR automáticamente
```

`layout_2x2()` divide el canvas en cuatro cuadrantes iguales con nombres `TL`, `TR`, `BL`, `BR`.

### Estado compartido

```python
db.set_state(clave: str, valor: Any) -> None
db.get_state(clave: str, default=None) -> Any
```

El estado es un dict compartido entre todos los paneles durante cada frame. Claves reservadas:

| Clave | Tipo | Descripción |
|---|---|---|
| `frame_live` | `np.ndarray` | Frame actual de la cámara (se actualiza automáticamente si se pasa `source` a `run()`) |
| `frame_capturado` | `np.ndarray` | Último frame capturado manualmente |
| `frame_procesado` | `np.ndarray` | Frame con overlays aplicados |
| `inference_result` | `InferenceResult` | Resultado de inferencia actual |
| `ldr_historial` | `list[float]` | Historial de lecturas LDR para el gráfico |
| `metricas_frames` | `list[dict]` | Métricas por frame para `MetricsBar` |
| `backend` | `str` | Nombre del backend activo (`hf`, `runpod`, `local`) |
| `model` | `str` | Nombre del modelo activo |
| `latencia_ms` | `float` | Última latencia de inferencia |
| `_canvas` | `np.ndarray` | Canvas del frame actual (uso interno) |

### Teclas

```python
db.on_key(tecla: str, fn: Callable, descripcion: str = "") -> BaseDashboard
db.on_key_code(codigo: int, fn: Callable, descripcion: str = "") -> BaseDashboard
```

Nombres de tecla estándar: `"salir"`, `"s"`, `"c"`, `"r"`, `"espacio"`. La tecla `"salir"` (`q` / `Esc`) está registrada por defecto.

### Persistencia

```python
db.save_frame(panel_nombre: str, prefijo: str = "frame") -> str | None
```

Guarda la región del panel como JPEG numerado en `assets_dir`. Retorna la ruta completa o `None` si el panel no existe.

### Loop

```python
db.run(source=None) -> None   # source: índice de cámara (int) o ruta de video/stream (str)
db.stop() -> None
```

`run()` bloquea hasta que se llama `stop()` o se presiona la tecla de salida. Renderiza todos los paneles en cada tick (~30 ms por frame).

---

## Clase Panel

```python
Panel(nombre: str, x: int, y: int, ancho: int, alto: int)
```

Métodos disponibles dentro de un `render_fn`:

```python
panel.region(canvas)                          # submatriz del canvas
panel.escribir_imagen(canvas, img)            # escala img al panel y lo copia
panel.escribir_texto(canvas, lineas, color, escala)  # texto en esquina superior izquierda
```

Definir render personalizado:

```python
def mi_render(canvas, panel, estado):
    panel.escribir_imagen(canvas, estado.get("mi_frame"))
    panel.escribir_texto(canvas, ["Mi Panel"], color=(0, 200, 100))

panel.set_render(mi_render)
```

---

## Extensión por subclase

```python
class MiDashboard(BaseDashboard):
    def __init__(self):
        super().__init__("Mi App", 1280, 720)
        self.layout_2x2()
        self._configurar_paneles()
        self._configurar_teclas()

    def _configurar_paneles(self):
        from core.visualizacion.paneles_estandar import panel_live_cam
        self.add_panel(panel_live_cam("TL", 0, 0, 640, 360))

    def _configurar_teclas(self):
        self.on_key("c", self._capturar, "Capturar")

    def _capturar(self):
        frame = self.get_state("frame_live")
        if frame is not None:
            self.set_state("frame_capturado", frame)
```

---

## Dependencias

- `opencv-python` (`cv2`)
- `numpy`
- `core/visualizacion/controles.py` (`MapaTeclas`, `esperar_tecla`)
