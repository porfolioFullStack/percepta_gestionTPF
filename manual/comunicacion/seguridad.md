# Seguridad inter-nodo

Implementado en Sprint 35 — VERSION 1.21.0.

---

## TLS en el transporte MQTT

Percepta usa TLS 1.2+ en todas las conexiones MQTT entre nodos. El broker rechaza conexiones sin cifrado y sin autenticación.

### Infraestructura de certificados

- **CA propia**: generada en Go (`crypto/x509`), válida 10 años. No depende de ninguna CA externa.
- **Certificado de servidor**: emitido por la CA propia, incluye la IP pública del broker como Subject Alternative Name (SAN).
- **Distribución**: `ca.crt` se copia manualmente a cada nodo cliente vía `scp`. No hay rotación automática aún.

El certificado del servidor se genera al ejecutar `deploy-broker` y queda en el workspace del nodo broker:
```
~/.percepta/comm/mqtt/broker/certs/ca.crt    ← distribuir a nodos cliente
~/.percepta/comm/mqtt/broker/certs/server.crt
~/.percepta/comm/mqtt/broker/certs/server.key
```

### Autenticación

- El broker exige usuario y password en toda conexión. No se admiten conexiones anónimas en producción.
- La password **nunca se persiste en `config.yaml`** — se resuelve en runtime desde `env.local` o variable de entorno.
- Ver [`seccionSecretos.md`](../sistema/seccionSecretos.md) para el mecanismo de resolución.

### Puerto y firewall

- Puerto estándar: **8883** (MQTT TLS). El puerto 1883 (texto plano) no está expuesto en producción.
- El acceso al nodo broker debe estar habilitado en el firewall de la infraestructura para el puerto 8883 TCP.

---

## Separación de credenciales

| Credencial | Alcance | Dónde vive |
|---|---|---|
| `MQTT_PASSWORD` | Autenticación broker — compartida entre nodos | `env.local` en cada nodo (misma password, configurada individualmente) |
| `API_TOKEN_HUGGINFACE` | Inferencia cloud HF — solo el nodo que la invoca | `env.local` local — no viaja entre nodos |
| `API_TOKEN_RUNPOD` | GPU serverless RunPod — solo el nodo que la invoca | `env.local` local — no viaja entre nodos |

Los tokens de servicios externos nunca se transmiten entre nodos Percepta.

---

## Validación de la cadena TLS

Al ejecutar `per comm mqtt connect`, Percepta valida:

1. Handshake TLS con el certificado del servidor
2. Que el certificado fue emitido por la CA local (`ca.crt` en `~/.percepta/comm/mqtt/certs/`)
3. Que el hostname/IP de conexión coincide con el SAN del certificado
4. Autenticación usuario/password

Error más frecuente:
```
x509: certificate is valid for <IP_PUBLICA>, not for 127.0.0.1
```
Causa: el cliente intentó conectarse por `localhost` pero el certificado tiene SAN con la IP pública. Siempre conectar por la misma dirección declarada en `--advertise-host` del `deploy-broker`.

---

## Pendiente

| Ítem | Estado |
|---|---|
| Rotación automática de certificados | `[PENDIENTE]` |
| Tokens efímeros punto a punto entre nodos | `[PENDIENTE]` |
| Firmado de payloads de inferencia | `[PENDIENTE]` |
| mTLS (certificados de cliente) | `[PENDIENTE]` |
