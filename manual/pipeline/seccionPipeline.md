# Pipeline de Desarrollo — Percepta CLI

Ciclo obligatorio por sprint. No se cierra ningún sprint sin completar este pipeline completo.

---

## Flujo completo

```
┌─────────────────────────────────────────────────────────┐
│  DESARROLLO                                              │
│  1. Implementar scripts en python/ o internal/cli/       │
│  2. Incrementar VERSION si toca core Python o Go         │
│  3. per system sync-runtime  (sincroniza al runtime)     │
└───────────────────────┬─────────────────────────────────┘
                        │
┌───────────────────────▼─────────────────────────────────┐
│  VALIDACIÓN EDGE (Windows local)                         │
│  4. Ejecutar ejercicios E1..E3 con evidencia real        │
│     (cam0 / cam1 según el módulo)                        │
│  5. Resolver DTs que aparezcan                           │
│  6. Documentar resultados en kanbanSprintNN.md           │
└───────────────────────┬─────────────────────────────────┘
                        │
┌───────────────────────▼─────────────────────────────────┐
│  COMMIT + PUSH + DEPLOY                                  │
│  7. git commit (en español, sin firma)                   │
│  8. git push → GitHub Actions dispara build + deploy     │
│  9. MIENTRAS Actions corre (en paralelo):                │
│     - Edge:  Uninstall-Percepta (PowerShell)             │
│     - Fog:   ssh admin@ubuntu-pi → curl .../uninstall    │
│     - Cloud: ssh ubuntu@vps1-hostinger → curl .../uninstall │
│  10. Esperar confirmación: Actions 6/6 ✓                 │
└───────────────────────┬─────────────────────────────────┘
                        │
┌───────────────────────▼─────────────────────────────────┐
│  REINSTALACIÓN EN 3 NODOS                                │
│  11. Edge:  Install-Percepta -BootstrapPython            │
│  12. Fog:   curl .../install | bash                      │
│  13. Cloud: curl .../install | bash                      │
│  14. Verificar: per --version + per system health (x3)   │
└───────────────────────┬─────────────────────────────────┘
                        │
┌───────────────────────▼─────────────────────────────────┐
│  VALIDACIÓN DISTRIBUIDA                                  │
│  15. Fog:   ejercicios E4..E6 (arm64)                    │
│  16. Cloud: ejercicios E7..E9 (amd64)                    │
│  17. Resolver DTs en nodos remotos si aparecen           │
└───────────────────────┬─────────────────────────────────┘
                        │
┌───────────────────────▼─────────────────────────────────┐
│  CIERRE DE SPRINT                                        │
│  18. Marcar DoD completo en kanbanSprintNN.md            │
│  19. Actualizar scrumKanban.md                           │
│  20. Commit de cierre (en español, sin firma)            │
└─────────────────────────────────────────────────────────┘
```

---

## Comandos de instalación / desinstalación por nodo

**Edge (Windows):**
```powershell
# Desinstalar
irm https://percepta.visionsphere.cloud/uninstall.ps1 | iex; Uninstall-Percepta

# Instalar
irm https://percepta.visionsphere.cloud/install.ps1 | iex; Install-Percepta -BootstrapPython

# Verificar
per --version
per system health
```

**Fog (Ubuntu Pi arm64):**
```bash
export PATH=$HOME/.local/bin:$PATH

# Desinstalar
curl -fsSL https://percepta.visionsphere.cloud/uninstall | bash

# Instalar
curl -fsSL https://percepta.visionsphere.cloud/install | bash

# Verificar
per --version
per system health
```

**Cloud (VPS amd64):**
```bash
export PATH=$HOME/.local/bin:$PATH

# Desinstalar
curl -fsSL https://percepta.visionsphere.cloud/uninstall | bash

# Instalar
curl -fsSL https://percepta.visionsphere.cloud/install | bash

# Verificar
per --version
per system health
```

---

## sync-runtime

Tras cambios en `python/`, sincronizar antes de validar:

```bash
per system sync-runtime
```

Copia `python/` del repo al runtime instalado (`~/.local/share/percepta/python/`).
**Debe ejecutarse en cada nodo** donde se quiera validar el script modificado.

Sin sync-runtime, el CLI sigue ejecutando la versión anterior del script Python.

---

## Reglas inviolables

1. **No cerrar sprint sin install limpio en los 3 nodos** — el DoD requiere evidencia real en Edge, Fog y Cloud.
2. **No pushear sin incrementar VERSION** si el sprint toca `python/` o `internal/cli/`.
3. **No commitear `env.local`** — contiene `API_TOKEN_HUGGINFACE`, `API_TOKEN_RUNPOD`, `API_TOKEN_GITHUB`, `API_TOKEN_HOSTINGER`.
4. **No declarar una capacidad como lista** si solo se validó el contrato y no el resultado perceptual real con evidencia.
5. **No romper compatibilidad** con comandos Go existentes.
6. **No tocar configs de otros proyectos en el VPS** — solo paths de perceptaCLI.
7. **Commit por sprint, en español y sin firma**.
8. **No pushear sin esperar resultado del build anterior** — un push detrás de otro sin esperar resultado no permite identificar qué commit rompió qué.

---

## Convenciones de commits

```bash
git commit -m "descripción breve en español, modo imperativo, sin firma"
```

Ejemplos correctos:
```
implementa _hf_client.py con retry y timeout para per traffic --modo hf
corrige libtiff6→libtiff5 en Dockerfile de percepta_sauxYL
agrega flag --modelo a per traffic y per human
```

---

## Gestión de sandbox

El directorio `sandbox/` es el espacio de validación y experimentación. No reemplaza la implementación real en `python/`.

Estructura típica de un sprint en sandbox:
```
sandbox/epicaNN/
  ├── scrum.md           → objetivo y reglas del sprint
  ├── kanbanSprintNN.md  → tablero de tareas y ejercicios
  └── scrumKanban.md     → registro de avance global
```

La evidencia de validación (capturas, logs, reportes) se genera en `sandbox/reports/` y `sandbox/captures/`.

---

## Definition of Done (DoD) estándar

Un sprint se considera cerrado cuando:

- [ ] Scripts implementados y funcionando en `python/`
- [ ] Comandos Go actualizados si corresponde
- [ ] VERSION incrementada
- [ ] E1..E3 validados en Edge con evidencia real (cam0/cam1)
- [ ] Actions GitHub 6/6 ✓
- [ ] Install limpio en Edge, Fog y Cloud
- [ ] `per --version` y `per system health` OK en los 3 nodos
- [ ] E4..E9 validados en Fog y Cloud
- [ ] DTs registradas o resueltas
- [ ] kanbanSprintNN.md marcado completo
- [ ] Commit de cierre pusheado

---

## Estructura de épicas y sprints

| Épica | Tema | Sprints | Estado |
|---|---|---|---|
| epica01 | Baseline, cámaras, pipeline activo | S00–S07 | Hecho |
| epica02 | Core Python saneado | S08–S14 | Hecho |
| epica03 | CI/CD + VPS | S15–S19 | Hecho |
| epica04 | Instaladores + scope AIoT | S20 | Hecho |
| epica05 | Validación core Python (76 scripts, 3 nodos) | S22–S30 | Hecho |
| epica06 | Visión Aplicada clásica (plate/human/traffic) | S31–S32 | Hecho |
| epica10 | HF Cloud: inferencia con modelos open-source | S33–S35+ | En curso |
