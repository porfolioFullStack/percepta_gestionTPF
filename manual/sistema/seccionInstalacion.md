# Instalación — Percepta CLI

## Endpoint oficial de distribución

```
percepta.visionsphere.cloud
```

Todos los instaladores, binarios y scripts de desinstalación se sirven desde este dominio.

---

## Instalación en Linux (Fog / Cloud)

Aplica a `linux/amd64` (VPS) y `linux/arm64` (Raspberry Pi / Ubuntu Pi).

```bash
curl -fsSL https://percepta.visionsphere.cloud/install | bash
```

El instalador ejecuta automáticamente:
1. Detección de OS y arquitectura
2. Descarga del binario correcto desde `/binaries/latest/<os>/<arch>/`
3. Validación de checksum
4. Descarga del runtime `percepta-runtime.tar.gz`
5. Creación del virtualenv propio del runtime
6. Instalación de dependencias Python
7. Inicialización del workspace en `~/.percepta/`
8. Smoke test con `per system health`

## Instalación en Windows (Edge)

```powershell
irm https://percepta.visionsphere.cloud/install.ps1 | iex; Install-Percepta -BootstrapPython
```

El flag `-BootstrapPython` instala Python si no está disponible en el sistema.

---

## Resultado esperado tras instalación correcta

| Elemento | Ubicación |
|---|---|
| Binario | `~/.local/bin/per` (Linux) / `%USERPROFILE%\.local\bin\per.exe` (Windows) |
| Runtime Python | `~/.local/share/percepta/python/` |
| Workspace | `~/.percepta/` |
| Config | `~/.percepta/config.yaml` |
| Artifacts | `~/.percepta/artifacts/` |

---

## Verificación post-instalación

**Linux:**
```bash
export PATH=$HOME/.local/bin:$PATH
per --version
per system health
per system info
```

> Nota: en sesiones SSH no-interactivas el PATH no incluye `~/.local/bin` automáticamente. Siempre prefijar con `export PATH=$HOME/.local/bin:$PATH` o agregarlo al `.bashrc` del nodo.

**Windows:**
```powershell
per --version
per system health
per system info
```

Si `per` no está en PATH en la sesión actual:
```powershell
$env:USERPROFILE\.local\bin\per.exe --version
```

### Resultado esperado

```
per version 1.20.0
[OK] Motor Python: Entorno de ejecución validado y operativo.
```

---

## Desinstalación

**Linux:**
```bash
curl -fsSL https://percepta.visionsphere.cloud/uninstall | bash
```

**Windows:**
```powershell
irm https://percepta.visionsphere.cloud/uninstall.ps1 | iex; Uninstall-Percepta
```

---

## Ajuste de rol del nodo

El instalador asigna el rol automáticamente. Para sobreescribir:

```bash
per system set-scope edge
per system set-scope fog
per system set-scope cloud
```

El valor se persiste en `~/.percepta/config.yaml` bajo `system.type`.

---

## Ciclo de reinstalación (por sprint)

El flujo obligatorio en cada sprint que toca `python/` o `internal/cli/`:

```
git push → GitHub Actions (6/6 ✓)
  ├─ Edge:  Uninstall-Percepta  →  Install-Percepta -BootstrapPython
  ├─ Fog:   curl .../uninstall  →  curl .../install
  └─ Cloud: curl .../uninstall  →  curl .../install

per --version  (en los 3 nodos)
per system health  (en los 3 nodos)
```

No cerrar sprint sin install limpio validado en los 3 nodos.

---

## Validación de nodos confirmada

| Nodo | OS | Arch | Estado validado |
|---|---|---|---|
| Edge (PC local) | Windows 10 | amd64 | 2026-06-18 |
| Fog (Ubuntu Pi) | Ubuntu 22.04 | arm64 | 2026-06-18 |
| Cloud (VPS Hostinger) | Ubuntu 22.04 | amd64 | 2026-06-18 |
