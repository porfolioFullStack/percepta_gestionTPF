# Manual Operativo — Percepta CLI

Referencia funcional del sistema Percepta CLI para agentes y desarrolladores.
Documenta únicamente comandos implementados y validados.

**Versión actual:** `1.20.0`  
**Binario:** `per`  
**Última validación:** 2026-06-21

---

## Índice por grupos

| Grupo | Secciones |
|---|---|
| [comunicacion/](comunicacion/README.md) | `per comm` — MQTT, heartbeat, protocolos, TLS, seguridad inter-nodo |
| [visualizacion/](visualizacion/README.md) | Dashboards, paneles estándar, controles OpenCV |
| [procesamiento/](procesamiento/README.md) | `per process` — IA, inferencia HF/RunPod/clásico, preprocesamiento, LDR, contrato unificado |
| [sistema/](sistema/README.md) | Instalación, `per system`, arquitectura de nodos, topología AIoT |
| [vision_aplicada/](vision_aplicada/README.md) | `per traffic / human / plate`, adquisición, calibración |
| [pipeline/](pipeline/README.md) | Ciclo completo: desarrollo → validación → deploy |

---

## Cores de Percepta

| Core | Estado | Secciones |
|---|---|---|
| **Visión** | En curso (Épica 10) | Preprocesamiento, Procesamiento, Visión Aplicada, IA |
| **Comunicación** | Parcial (MQTT funcional) | Comunicación |
| **Visualización** | Pendiente | — |

---

## Reglas de este manual

- Solo documenta lo que funciona hoy con evidencia real.
- Cuando un comando es placeholder o experimental, se indica con `[EXPERIMENTAL]`.
- Cuando una capacidad está planificada pero no implementada, se indica con `[PENDIENTE]`.
- El binario es siempre `per`, nunca `percepta`.
- Python corre en los 3 nodos (Edge, Fog, Cloud). Go orquesta, Python procesa.
