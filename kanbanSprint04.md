# Sprint 04 — Estructura profesional nodo Pi

**Objetivo:** Dejar el nodo Pi desplegable en cualquier Raspberry Pi con un solo comando,
sin rutas hardcodeadas, con scripts organizados en repo y servicio systemd correcto.

---

## Tareas

| ID | Tarea | Estado |
|----|-------|--------|
| S04-001 | Crear carpeta rp1/ con scripts organizados | ✅ Hecho |
| S04-002 | Eliminar rutas absolutas: gpio_listener.py lee env.local relativo a __file__ | ✅ Hecho |
| S04-003 | Eliminar rutas absolutas: cam_stream.py usa os.path.expanduser para CA y __file__ para env.local | ✅ Hecho |
| S04-004 | Crear deploy.sh reproducible (6 pasos, cualquier Pi) | ✅ Hecho |
| S04-005 | Crear percepta-gpio.service con WorkingDirectory=/opt/percepta-patentYL (sin User hardcodeado) | ✅ Hecho |
| S04-006 | Crear env.local.example en repo | ✅ Hecho |
| S04-007 | Crear README.md en rp1/ con instrucciones completas | ✅ Hecho |
| S04-008 | Crear scrum.md y kanbanScrum.md | ✅ Hecho |
| S04-009 | Migrar scripts del home Pi a /opt/percepta-patentYL/ en nodo actual | ⬜ Pendiente |
| S04-010 | Actualizar percepta-gpio.service en nodo actual | ⬜ Pendiente |
| S04-011 | Limpiar home Pi: scripts y logs huérfanos | ⬜ Pendiente |
| S04-012 | Actualizar CLAUDE.md con nueva estructura | ⬜ Pendiente |
| S04-013 | Commitear y pushear todo al repo | ⬜ Pendiente |

---

## Notas

- `percepta-gpio.service` ya no tiene `User=rp1` — el proceso hereda el usuario del sistema
- `env.local` vive en `/opt/percepta-patentYL/env.local`, no en home
- `ca.crt` sigue en `~/.percepta/comm/mqtt/certs/ca.crt` (manejado por Percepta, no cambiar)
- El home de la Pi queda limpio — solo archivos de Percepta y SSH
