# per secrets — Gestión de credenciales

Percepta requiere credenciales para acceder a servicios externos (inferencia cloud) y para autenticar nodos entre sí. El comando `per secrets` centraliza su gestión de forma segura.

---

## Tokens gestionados

| Token | Servicio |
|---|---|
| `API_TOKEN_HUGGINFACE` | HuggingFace Inference API |
| `API_TOKEN_RUNPOD` | RunPod Serverless |
| `MQTT_PASSWORD` | Broker MQTT Percepta |
| `PERCEPTA_NODE_SECRET` | Autenticación inter-nodo |

---

## Comandos

### `per secrets status`

Muestra el estado de todos los tokens: cuáles están disponibles y desde qué fuente. **No muestra valores.**

```
per secrets status
```

Salida de ejemplo:

```
TOKEN                   SERVICIO                    ESTADO        FUENTE
---------------------------------------------------------------------------
API_TOKEN_HUGGINFACE    HuggingFace Inference API   [OK]          /home/rp1/.local/share/percepta/env.local
API_TOKEN_RUNPOD        RunPod Serverless            [FALTA]       —
MQTT_PASSWORD           Broker MQTT Percepta         [OK]          /home/rp1/.local/share/percepta/env.local
PERCEPTA_NODE_SECRET    Auth inter-nodo Percepta     [FALTA]       —
```

---

### `per secrets set <NOMBRE_TOKEN>`

Configura un token por primera vez. El valor se ingresa con **entrada oculta** — no queda visible en pantalla ni en el historial del terminal.

```
per secrets set API_TOKEN_HUGGINFACE
```

Percepta solicita el valor de forma interactiva y lo guarda automáticamente en `env.local`.

> Obtener token: https://huggingface.co/settings/tokens

---

### `per secrets rotate <NOMBRE_TOKEN>`

Renueva un token ya configurado. Solicita confirmación antes de reemplazarlo.

```
per secrets rotate API_TOKEN_HUGGINFACE
```

Útil cuando un token vence, es revocado, o se rota por política de seguridad.

---

### `per secrets list-known`

Lista los nombres de tokens reconocidos por Percepta.

```
per secrets list-known
```

---

## Dónde se guardan los tokens

Percepta busca tokens en este orden:

1. Variable de entorno del sistema (`export API_TOKEN_HUGGINFACE=...`)
2. Archivo `env.local` en el directorio de trabajo o directorios padres
3. Archivo `~/.local/share/percepta/env.local` (ruta de instalación)

`per secrets set` escribe en `env.local` del directorio de trabajo si existe, o en la ruta de instalación si no.

---

## Buenas prácticas

- Nunca pases un token como argumento de comando — quedaría en el historial.
- Nunca compartas ni publiques el archivo `env.local`.
- Usá `per secrets rotate` periódicamente o al sospechar compromiso.
- Los tokens de servicios externos (HF, RunPod) **nunca viajan entre nodos** — cada nodo tiene los suyos propios.

---

## Configuración en nodos remotos (fog / cloud)

Para configurar tokens en un nodo remoto conectate por SSH y ejecutá el comando directamente:

```bash
ssh rp1@ubuntu-2pi
per secrets set API_TOKEN_HUGGINFACE
```

O copiá el `env.local` de forma segura:

```bash
scp env.local rp1@ubuntu-2pi:~/.local/share/percepta/env.local
```
