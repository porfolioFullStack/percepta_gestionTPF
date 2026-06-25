#!/bin/bash
# deploy.sh — instala el nodo Fog (Raspberry Pi) desde cero
# Uso: bash deploy.sh [usuario@host]
# Ejemplo: bash deploy.sh rp1@ubuntu-2pi

set -e

TARGET=${1:-"rp1@ubuntu-2pi"}
REMOTE_DIR="/opt/percepta-patentYL"
SERVICE="percepta-gpio"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "==> Deploy percepta-patentYL en $TARGET"
echo "    Directorio destino: $REMOTE_DIR"
echo ""

# 1. Crear directorio en el nodo
echo "[1/6] Creando $REMOTE_DIR en el nodo..."
ssh "$TARGET" "sudo mkdir -p $REMOTE_DIR && sudo chown \$(whoami):\$(whoami) $REMOTE_DIR"

# 2. Copiar scripts y cert
echo "[2/6] Copiando scripts..."
scp "$SCRIPT_DIR/gpio_listener.py" \
    "$SCRIPT_DIR/servo.py" \
    "$SCRIPT_DIR/cam_stream.py" \
    "$SCRIPT_DIR/servo_test.py" \
    "$TARGET:$REMOTE_DIR/"

echo "[2b/6] Copiando cert TLS..."
ssh "$TARGET" "mkdir -p $REMOTE_DIR/certs"
if [ -f "$SCRIPT_DIR/certs/ca.crt" ]; then
    scp "$SCRIPT_DIR/certs/ca.crt" "$TARGET:$REMOTE_DIR/certs/ca.crt"
else
    echo "       ADVERTENCIA: certs/ca.crt no encontrado — copiar manualmente a $REMOTE_DIR/certs/ca.crt"
fi

# 3. Copiar env.local si existe localmente
if [ -f "$SCRIPT_DIR/env.local" ]; then
    echo "[3/6] Copiando env.local..."
    scp "$SCRIPT_DIR/env.local" "$TARGET:$REMOTE_DIR/env.local"
else
    echo "[3/6] ADVERTENCIA: env.local no encontrado — crearlo manualmente en $REMOTE_DIR/env.local"
    echo "      Contenido requerido: MQTT_PASSWORD=<password>"
fi

# 4. Instalar dependencias Python
echo "[4/6] Instalando dependencias Python del sistema..."
ssh "$TARGET" "pip3 install --quiet paho-mqtt pigpio"

# 5. Verificar/instalar pigpiod
echo "[5/6] Verificando pigpiod..."
ssh "$TARGET" "
if ! which pigpiod > /dev/null 2>&1; then
    echo 'Compilando pigpiod desde fuente...'
    cd /tmp && git clone --depth=1 https://github.com/joan2937/pigpio.git
    cd /tmp/pigpio && make -j4 && sudo make install
    echo 'pigpiod instalado'
else
    echo 'pigpiod ya instalado'
fi
"

# 6. Instalar y arrancar servicio systemd
echo "[6/6] Instalando servicio systemd..."
scp "$SCRIPT_DIR/percepta-gpio.service" "$TARGET:/tmp/percepta-gpio.service"
ssh "$TARGET" "
sudo mv /tmp/percepta-gpio.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable $SERVICE

# pigpiod como servicio
if ! systemctl is-active --quiet pigpiod; then
    sudo bash -c 'cat > /etc/systemd/system/pigpiod.service << EOF
[Unit]
Description=pigpio daemon
After=network.target

[Service]
ExecStart=/usr/local/bin/pigpiod -g
Restart=always

[Install]
WantedBy=multi-user.target
EOF'
    sudo systemctl daemon-reload
    sudo systemctl enable pigpiod
fi

sudo killall pigpiod 2>/dev/null || true
sudo rm -f /var/run/pigpio.pid
sudo systemctl restart pigpiod
sleep 2
sudo systemctl restart $SERVICE
sleep 2
sudo systemctl status $SERVICE --no-pager
"

echo ""
echo "==> Deploy completo."
echo "    Verificar servo: ssh $TARGET 'python3 $REMOTE_DIR/servo_test.py open'"
echo "    Ver logs:        ssh $TARGET 'sudo journalctl -u $SERVICE -f'"
