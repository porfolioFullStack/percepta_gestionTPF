# Sistema — `per system`

Comandos de gestión, diagnóstico y configuración del nodo Percepta.

---

## `per system health`

Valida que el motor Python esté operativo en el nodo actual.

```bash
per system health
```

Salida esperada:
```
[OK] Motor Python: Entorno de ejecución validado y operativo.
```

Lo que verifica internamente:
- Existencia del virtualenv del runtime
- Importación de dependencias críticas (cv2, numpy)
- Ejecución de un script Python de prueba vía el contrato Go→Python

No captura frames de cámara por defecto. La captura de prueba solo ocurre si se solicita explícitamente con `save_probe_frame=true` y `output_path`.

---

## `per system info`

Muestra información del nodo: versión, scope, OS, Python, runtime.

```bash
per system info
```

Salida típica:
```
Percepta CLI v1.20.0
Scope: edge
OS: windows / amd64
Python: 3.13.3
Runtime: ~/.local/share/percepta
Workspace: ~/.percepta
```

---

## `per --version`

```bash
per --version
```

```
per version 1.20.0
```

---

## `per system set-scope`

Configura el rol del nodo manualmente. Se persiste en `~/.percepta/config.yaml`.

```bash
per system set-scope edge
per system set-scope fog
per system set-scope cloud
```

---

## `per system sync-runtime`

Sincroniza el directorio `python/` del repositorio al runtime instalado en el nodo.

```bash
per system sync-runtime
```

**Cuándo usarlo:** después de cualquier cambio en `python/`, antes de validar con `per <comando>`. Sin sync-runtime, el CLI sigue ejecutando la versión anterior del script.

Debe ejecutarse en **cada nodo** donde se quiera validar el script modificado.

---

## `per system log`

Muestra el log reciente de operaciones del sistema.

```bash
per system log
```

---

## `per system setup` `[EXPERIMENTAL]`

Wizard de configuración inicial del nodo.

```bash
per system setup
```

---

## `per system test-error`

Prueba el manejo de errores del motor Python. Útil para verificar que el contrato Go→Python funciona correctamente en el nodo.

```bash
per system test-error
```

---

## Comandos experimentales

Los siguientes están registrados pero no son funcionales aún:

| Comando | Estado |
|---|---|
| `per system config` | `[EXPERIMENTAL]` — parámetros globales |
| `per system update` | `[EXPERIMENTAL]` — actualización OTA |
| `per system restart` | `[EXPERIMENTAL]` — reinicio seguro |
