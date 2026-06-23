# Arquitectura — Percepta CLI

## Topología AIoT

Percepta opera sobre tres niveles de nodos que ejecutan el mismo binario `per` con el mismo contrato de datos:

| Nodo | Rol | OS / Arch | Acceso |
|---|---|---|---|
| **Edge** | Captura primaria, actuación | Windows 10 x64 | local |
| **Fog** | Agregación, validación regional | Ubuntu arm64 (Pi) | `ssh admin@ubuntu-pi` |
| **Cloud** | Orquestación, logs, dashboard | Ubuntu amd64 (VPS) | `ssh ubuntu@vps1-hostinger` |

**Regla fundamental:** un comando produce la misma estructura de salida en cualquier nodo. Solo varía el catálogo de operaciones disponibles según hardware, nunca la lógica ni el contrato.

El rol del nodo se detecta automáticamente en instalación:

| Condición | Rol asignado |
|---|---|
| IP pública en interfaz primaria | `cloud` |
| IP privada + ≤ 4 núcleos | `edge` |
| IP privada + > 4 núcleos | `fog` |

Ajuste manual: `per system set-scope <edge|fog|cloud>`

---

## Por qué Go

Go es la capa de interfaz y orquestación:
- Binario estático único, sin dependencias, corre en los 3 nodos sin instalación adicional.
- Parsea comandos (Cobra), valida argumentos, serializa parámetros como JSON.
- Lanza scripts Python como subproceso, lee stdout, parsea respuesta JSON y la entrega al usuario.
- Ejecuta operaciones clásicas rápidas (OpenCV via gocv) sin pasar por Python cuando es suficiente.

**Regla:** todo lo que se puede resolver con Go + OpenCV se hace en Go. Solo se delega a Python cuando la complejidad de IA o procesamiento lo requiere.

---

## Por qué Python

Python es el motor de procesamiento perceptual e inteligencia:
- Único ecosistema maduro para CV/IA: OpenCV avanzado, NumPy, PyTorch, ultralytics, HuggingFace.
- Permite integrar nuevos modelos en horas sin tocar el CLI Go.
- Corre en los **3 nodos** (Edge, Fog, Cloud) dentro del virtualenv del runtime instalado por Percepta.

---

## Contrato Go → Python

Toda comunicación entre Go y Python sigue este contrato:

```
per <comando> <args>
  └─► internal/utils.RunPythonScript(script, params, linaje)
        └─► JSON como sys.argv[1]: {"params": {...}, "linaje": [...]}
              └─► python/<modulo>.py
                    └─► stdout última línea: JSON parseable
                          └─► Go imprime estado, data y linaje
```

### Entrada al script Python

```json
{
  "params": {
    "id": "art_001",
    "source": "1",
    "modo": "motion"
  },
  "linaje": [
    {
      "seq": 1,
      "action": "captura_inicial",
      "timestamp": "2026-06-21T14:00:00Z",
      "tool": "percepta_go_cli"
    }
  ]
}
```

### Salida mínima requerida

```json
{
  "status": "success",
  "message": "Operación completada",
  "data": {},
  "linaje": []
}
```

`status` acepta: `success` | `error`  
Exit code: `0` en success, `1` en error.

---

## base_script.py — clase base de todos los scripts

Todos los scripts Python heredan del patrón `base = PerceptaScript()` definido en `python/core/base_script.py`.

Provee:
- `base.args` — dict con los parámetros recibidos desde Go
- `base.linaje` — lista de entradas de linaje acumuladas
- `base.add_lineage(action, parameters)` — agrega entrada al linaje
- `base.send_response(status, message, data)` — serializa y emite JSON, termina el proceso
- `base.send_error(message)` — atajo para errores
- `base.read_image(path)` → numpy array RGB
- `base.write_image(path, img)` — escribe BGR desde RGB
- `base.register_artifact(art_id, path, dtype, extra)` — registra en `.percepta/artifacts/index.json`

**Estándar:** todas las imágenes internas se manejan en **RGB**. La conversión BGR↔RGB ocurre solo en lectura/escritura de disco.

---

## Estructura del repositorio (partes relevantes)

```
perceptaCLI/
├── internal/cli/          # Comandos Go (Cobra)
│   ├── traffic.go         # per traffic
│   ├── human.go           # per human
│   ├── plate.go           # per plate
│   ├── preprocess.go      # per preprocess
│   ├── process.go         # per process
│   ├── comm.go            # per comm
│   ├── system.go          # per system
│   └── ...
├── python/
│   ├── core/
│   │   └── base_script.py # Clase base PerceptaScript
│   ├── vision_aplicada/   # Scripts de detección aplicada
│   │   ├── _traffic_core.py
│   │   ├── _human_core.py
│   │   ├── _plate_core.py
│   │   ├── monitor_trafico.py
│   │   ├── stream_trafico.py
│   │   └── ...
│   ├── preprocesamiento/  # Scripts de preprocesamiento
│   ├── procesamiento/     # Scripts de procesamiento clásico
│   └── inteligencia_artificial/  # Scripts de IA
├── docs/
│   ├── manual/            # Este manual
│   └── cloudHF/           # Arquitectura HF cloud
├── sandbox/               # Ejercicios y validación (no se commitea completamente)
├── VERSION                # Versión semántica del sistema
└── env.local              # Tokens y secretos — NUNCA commitear
```

---

## Versión y criterio de incremento

El archivo `VERSION` en la raíz define la versión instalada por el sistema.

| Tipo de cambio | Incremento |
|---|---|
| Nuevo script Python en `python/` o modificación de core | `minor` → 1.20.0 → 1.21.0 |
| Nuevo comando Go o modificación de `internal/cli/` | `minor` |
| Solo docs / sandbox / reorganización | ninguno |
| Ruptura de compatibilidad o cambio de arquitectura | `major` |

**Regla:** no pushear sin incrementar VERSION si el sprint toca `python/` o `internal/cli/`.
