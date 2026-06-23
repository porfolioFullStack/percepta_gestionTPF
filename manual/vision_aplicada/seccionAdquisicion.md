# Adquisición — `per perceive`

Comandos para gestión de fuentes de captura: cámaras, streams y calibración.

---

## Cámaras locales (Edge)

| ID | Rol | Fuente |
|---|---|---|
| `0` | `operator_camera` — frontal, usuario/rostros/manos | cam0 |
| `1` | `traffic_camera` — exterior, vehículos/patentes | cam1 |

---

## `per perceive list`

Lista las fuentes de percepción disponibles en el nodo.

```bash
per perceive list
```

---

## `per perceive status <id>`

Estado actual de una fuente de captura.

```bash
per perceive status 0
per perceive status 1
```

---

## `per perceive capture`

Captura un frame desde la fuente activa y lo registra como artefacto.

```bash
per perceive capture
per perceive capture --source 1
per perceive capture --source 1 --output captura_trafico
```

El artefacto queda registrado en `.percepta/artifacts/index.json`.

---

## `per perceive config <id> <params>`

Configura parámetros de captura de una fuente.

```bash
per perceive config 1 fps=15
per perceive config 0 resolution=1280x720
```

---

## `per perceive calibrate <id>`

Inicia proceso de calibración de la fuente.

```bash
per perceive calibrate 1
```

---

## `per perceive stream <url> [url2]`

Abre stream desde URL o fuente remota.

```bash
per perceive stream rtsp://192.168.0.10:554/stream
```

---

## Manifiesto de cámaras

Las cámaras disponibles y su rol se registran en:

```
~/.percepta/manifests/cameras.json
```

El health del sistema valida que los índices asignados respondan correctamente.

---

## Nota sobre captura en los 3 nodos

- **Edge**: acceso directo a cámaras físicas (cam0, cam1)
- **Fog / Cloud**: captura desde streams RTSP, archivos o artefactos recibidos desde Edge
