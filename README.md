# percepta — Sistema de Control de Acceso por Reconocimiento de Patentes

[![UTN](https://img.shields.io/badge/UTN-Gestión%20de%20Proyectos-003087?style=flat-square&logo=academia)](https://www.utn.edu.ar)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![MQTT TLS](https://img.shields.io/badge/MQTT-TLS%208883-660066?style=flat-square&logo=eclipse-mosquitto&logoColor=white)](https://mosquitto.org)
[![RunPod](https://img.shields.io/badge/RunPod-Serverless-7B2FBE?style=flat-square)](https://runpod.io)
[![YOLO11](https://img.shields.io/badge/YOLO11-license--plate-FF6600?style=flat-square)](https://github.com/ultralytics/ultralytics)
[![EasyOCR](https://img.shields.io/badge/EasyOCR-patentes-2196F3?style=flat-square)](https://github.com/JaidedAI/EasyOCR)
[![Estado](https://img.shields.io/badge/estado-funcional-brightgreen?style=flat-square)]()

> **UTN — Ingeniería en Automatización y Control**  
> Gestión de Proyectos · 2026 · Trabajo Práctico Final

---

## Descripción general

Sistema distribuido de control de acceso vehicular que combina visión artificial, inferencia en la nube y actuación IoT sobre hardware embebido.

```
┌─────────────────┐     MQTT TLS      ┌──────────────────────┐    HTTP/RunPod    ┌─────────────────┐
│  Raspberry Pi 2 │ ────────────────► │  Edge (Windows)       │ ─────────────────► │  RunPod Cloud   │
│  (Fog node)     │  percepta/v1/...  │  dashboard.py         │  YOLO11 inference  │  percepta_      │
│  webcam → MQTT  │                   │  ┌─ OCR EasyOCR       │ ◄───────────────── │  patentYL       │
└─────────────────┘                   │  └─ match + barrera   │  detecciones JSON  └─────────────────┘
                                      └──────────────────────┘
                                                │ MQTT TLS
                                                ▼
                                      ┌──────────────────────┐
                                      │  Raspberry Pi 2       │
                                      │  GPIO 17 → barrera    │
                                      └──────────────────────┘
```

### Flujo principal

1. La Raspberry Pi captura video por webcam y publica frames JPEG (base64) via **MQTT TLS** al broker `percepta.visionsphere.cloud:8883`
2. El **dashboard Edge** (Windows) suscribe el topic y muestra el stream en vivo
3. Al presionar `c`, el frame se envía a **RunPod Serverless** con un worker YOLO11 especializado en detección de patentes
4. Las detecciones se procesan con **EasyOCR** para extraer el texto de la patente
5. Si el texto coincide con la **patente autorizada** configurada, se publica un comando MQTT a la Pi para abrir la **barrera (GPIO 17)**

---

## Estructura del proyecto

```
percepta_gestionTPF/
├── client/
│   └── dashboard.py         # Dashboard principal (ejecutar aquí)
├── manual/                  # Documentación técnica por sección
│   ├── comunicacion/
│   ├── procesamiento/
│   ├── sistema/
│   ├── vision_aplicada/
│   └── visualizacion/
├── informe.md               # Orquestación y escenarios de red
├── requirements.txt         # Dependencias Python
├── setup.bat                # Instalación automática (Windows Edge)
└── env.local.example        # Ejemplo de variables de entorno
```

> El worker RunPod está en el repositorio separado [`percepta_patentYL`](https://github.com/porfolioFullStack/percepta_patentYL).

---

## Requisitos previos

| Componente | Versión | Notas |
|---|---|---|
| Python | ≥ 3.11 | Windows Edge |
| Raspberry Pi OS | Lite / Full | nodo Fog |
| Broker MQTT | Mosquitto + TLS | VPS o local |
| RunPod | cuenta activa | serverless |
| Hugging Face | token con acceso al modelo | `morsetechlab/yolov11-license-plate-detection` |

### Credenciales — `env.local`

```env
API_TOKEN_RUNPOD=<tu token runpod>
MQTT_PASSWORD=<password broker>
RUNPOD_PLATE_ENDPOINT_ID=<id del endpoint serverless>
```

> `env.local` está en `.gitignore`. Nunca se commitea.

---

## Instalación (Windows Edge)

```bat
git clone https://github.com/porfolioFullStack/percepta_gestionTPF.git
cd percepta_gestionTPF

REM Crear env.local con tus credenciales
copy env.local.example env.local
notepad env.local

REM Crear venv e instalar todo
setup.bat
```

El script `setup.bat` hace:
1. `python -m venv .venv`
2. Instala **torch CPU** desde el wheel oficial de PyTorch
3. Instala `paho-mqtt`, `opencv-python`, `numpy`, `easyocr`

---

## Ejecutar el dashboard

```bat
.venv\Scripts\python client\dashboard.py
```

O con nodo/cam específico:

```bat
.venv\Scripts\python client\dashboard.py node-fog-rp1 cam0
```

---

## Controles del dashboard

| Tecla | Acción |
|---|---|
| `c` | Capturar frame actual → detectar patente (RunPod) → OCR → comparar |
| `p` | Editar patente autorizada (modo texto: escribe + Enter) |
| `a` | Abrir barrera (manual) |
| `z` | Cerrar barrera (manual) |
| `s` | Iniciar / detener stream de la cámara Pi (vía SSH) |
| `+` / `=` | Aumentar umbral de confianza YOLO (+0.05) |
| `-` | Bajar umbral de confianza (−0.05) |
| `r` | Limpiar panel de detección |
| `q` / `Esc` | Salir |

### Layout del dashboard

```
┌────────────────────┬────────────────────┐
│  Live MQTT (Pi)    │  Captura original   │
├────────────────────┼────────────────────┤
│  Controles/Estado  │  YOLO11 + OCR       │
└────────────────────┴────────────────────┘
```

### Lógica de acceso

```
Presionar c
    └─► RunPod detecta región de patente
            └─► EasyOCR extrae texto  →  "NVZ 087"
                    └─► comparar con patente autorizada (p ej "NVZ 087")
                            ├─ MATCH  →  ACCESO PERMITIDO  →  MQTT open barrera GPIO17
                            └─ NO     →  ACCESO DENEGADO
```

---

## Pi — stream de cámara

El script `cam_stream.py` debe correr en la Raspberry Pi:

```bash
# Instalar dependencias
pip install paho-mqtt opencv-python-headless

# Ejecutar (lee MQTT_PASSWORD de ~/env.local)
nohup python -u ~/cam_stream.py > ~/cam_stream.log 2>&1 &
```

Topic publicado: `percepta/v1/node-fog-rp1/frame/cam0`

Para que inicie automáticamente con el sistema, ver [manual/sistema/seccionInstalacion.md](manual/sistema/seccionInstalacion.md).

---

## Worker RunPod

El endpoint serverless corre el modelo YOLO11 de detección de patentes:

| Parámetro | Valor |
|---|---|
| Modelo | `morsetechlab/yolov11-license-plate-detection` |
| Framework | Ultralytics YOLO11 |
| Input | `{"image_base64": "...", "conf": 0.15}` |
| Output | `{"detections": [{"label", "score", "bbox_xyxy"}], "n_detecciones", "modelo"}` |
| Repositorio | [percepta_patentYL](https://github.com/porfolioFullStack/percepta_patentYL) |

---

## Escenarios de red

### Red familia_vera (Pi + Edge en LAN diferente al VPS)

```
Pi ──WiFi──► router ──Internet──► VPS broker ──Internet──► Edge Windows
```

Pi publica a `percepta.visionsphere.cloud:8883`, Edge suscribe al mismo broker.

### Red ACTKK (Pi + Edge en la misma LAN)

```
Pi ──WiFi──► router ACTKK ──Internet──► VPS broker ──Internet──► Edge Windows
```

Mismo flujo, diferente SSID. Si el broker fuera local, cambiar `BROKER_HOST` en `dashboard.py`.

---

## Deudas técnicas

| ID | Descripción | Prioridad |
|---|---|---|
| DT-TP-001 | Integración CLI `per perceive stream --publish-mqtt` | Media |
| DT-TP-002 | Systemd service `percepta-stream.service` en Pi | Alta |
| DT-TP-003 | Comando MQTT remoto para iniciar/detener stream Pi | Alta |
| DT-TP-004 | IP estática o mDNS para la Pi | Media |
| DT-TP-005 | Integración con bloque4 GPIO para barrera real | Alta |

---

## Autores

- **Gonzalo Vera** — Automatización y Control · UTN · 2026
