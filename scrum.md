# Scrum — percepta-patentYL

Sistema distribuido de control de acceso vehicular por reconocimiento de patentes.
Materia: Gestión de Proyectos — UTN Licenciatura en Automatización y Control.

---

## Visión

Demostrar un sistema IoT completo de producción: captura de video en nodo Fog (Pi),
detección de patentes con IA en nube (RunPod/YOLO11), control físico de barrera (servo SG90)
todo orquestado vía MQTT TLS, sin rutas ni configs hardcodeadas, desplegable en cualquier nodo en minutos.

---

## Definition of Done

- Código en repo, sin rutas absolutas ni credenciales hardcodeadas
- Deploy reproducible con un solo comando (`deploy.sh`)
- Funcionalidad validada end-to-end en hardware real
- Documentación actualizada

---

## Épicas

| ID | Épica | Estado |
|----|-------|--------|
| E1 | Infraestructura MQTT TLS 3 nodos | Completado |
| E2 | Stream de cámara Pi → Edge | Completado |
| E3 | Detección patentes RunPod YOLO11 | Completado |
| E4 | OCR patentes argentinas (viejo + Mercosur) | Completado |
| E5 | Control de barrera servo SG90 vía MQTT | Completado |
| E6 | Dashboard Edge con modo AUTO/MANUAL | Completado |
| E7 | Estructura y deploy profesional del nodo Pi | En curso |
| E8 | Portabilidad Edge (cliente sin rutas absolutas) | Pendiente |
| E9 | Calibración servo y validación flujo completo | Pendiente |
| E10 | LED indicador + sensor IR (expansión GPIO) | Pendiente |

---

## Backlog de producto

### E7 — Estructura y deploy nodo Pi

| ID | Historia | Prioridad |
|----|----------|-----------|
| E7-001 | Crear carpeta rp1/ en repo con scripts organizados | Alta |
| E7-002 | Eliminar rutas absolutas de cam_stream.py y gpio_listener.py | Alta |
| E7-003 | Crear deploy.sh reproducible | Alta |
| E7-004 | Actualizar percepta-gpio.service: WorkingDirectory=/opt/percepta-patentYL | Alta |
| E7-005 | Migrar scripts del home Pi a /opt/percepta-patentYL/ en nodo actual | Alta |
| E7-006 | Limpiar home Pi: eliminar scripts y logs huérfanos | Media |
| E7-007 | Actualizar CLAUDE.md con nueva estructura | Media |

### E8 — Portabilidad Edge

| ID | Historia | Prioridad |
|----|----------|-----------|
| E8-001 | Eliminar rutas absolutas del venv en cliente Edge | Alta |
| E8-002 | Script deploy_edge.bat o instrucciones para notebook nueva | Alta |
| E8-003 | Externalizar hostname Pi (ubuntu-2pi) a config/env | Media |

### E9 — Calibración y validación

| ID | Historia | Prioridad |
|----|----------|-----------|
| E9-001 | Calibrar OPEN_US con servo_test.py | Alta |
| E9-002 | Calibrar CLOSE_US con servo_test.py | Alta |
| E9-003 | Actualizar servo.py con valores reales | Alta |
| E9-004 | Test flujo completo: patente autorizada → OCR → apertura AUTO → 20s → cierre | Alta |
| E9-005 | Test modo MANUAL vs AUTO, prioridades | Media |

### E10 — Expansión GPIO

| ID | Historia | Prioridad |
|----|----------|-----------|
| E10-001 | LED verde/rojo en GPIO27 (BCM) — indicador de estado barrera | Baja |
| E10-002 | Sensor IR en GPIO22 (BCM) — detección de vehículo | Baja |
| E10-003 | Integrar LED y sensor en gpio_listener.py | Baja |
