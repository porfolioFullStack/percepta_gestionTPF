#!/bin/bash
# deploy.sh — instala el nodo Fog (Raspberry Pi) desde cero
# Uso: bash deploy.sh [usuario@host]
# Ejemplo: bash deploy.sh rp1@ubuntu-2pi

set -e

TARGET=${1:-"rp1@ubuntu-2pi"}
REMOTE_DIR="/opt/percepta-patentYL"
VENV="$REMOTE_DIR/.venv"
SERVICE="percepta-gpio"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

echo "==> Deploy percepta-patentYL en $TARGET"
echo "    Directorio destino: $REMOTE_DIR"
echo ""

# 1. Crear directorio en el nodo
echo "[1/7] Creando $REMOTE_DIR..."
ssh "$TARGET" "sudo mkdir -p $REMOTE_DIR && sudo chown \$(whoami):\$(whoami) $REMOTE_DIR"

# 2. Copiar scripts, requirements y cert
echo "[2/7] Copiando scripts..."
scp "$SCRIPT_DIR/gpio_listener.py" \
    "$SCRIPT_DIR/servo.py" \
    "$SCRIPT_DIR/cam_stream.py" \
    "$SCRIPT_DIR/servo_test.py" \
    "$SCRIPT_DIR/requirements.txt" \
    "$TARGET:$REMOTE_DIR/"

echo "[2b/7] Copiando cert TLS..."
ssh "$TARGET" "mkdir -p $REMOTE_DIR/certs"
if [ -f "$SCRIPT_DIR/certs/ca.crt" ]; then
    scp "$SCRIPT_DIR/certs/ca.crt" "$TARGET:$REMOTE_DIR/certs/ca.crt"
else
    echo "       ADVERTENCIA: certs/ca.crt no encontrado — copiar manualmente a $REMOTE_DIR/certs/ca.crt"
fi

# 3. Copiar env.local
if [ -f "$SCRIPT_DIR/env.local" ]; then
    echo "[3/7] Copiando env.local..."
    scp "$SCRIPT_DIR/env.local" "$TARGET:$REMOTE_DIR/env.local"
else
    echo "[3/7] ADVERTENCIA: env.local no encontrado — crearlo manualmente en $REMOTE_DIR/env.local"
    echo "      Contenido requerido: MQTT_PASSWORD=<password>"
fi

# 4. Crear venv propio del nodo e instalar dependencias
echo "[4/7] Creando venv e instalando dependencias..."
ssh "$TARGET" "
python3 -m venv $VENV
$VENV/bin/pip install --quiet --upgrade pip
$VENV/bin/pip install --quiet -r $REMOTE_DIR/requirements.txt
echo 'Dependencias instaladas:'
$VENV/bin/pip list | grep -E 'paho|opencv|pigpio'
"

# 5. Verificar/instalar pigpiod
echo "[5/7] Verificando pigpiod..."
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

# 6. Instalar servicio systemd (con ruta al venv del nodo)
echo "[6/7] Instalando servicio systemd..."
ssh "$TARGET" "cat > /tmp/percepta-gpio.service << EOF
[Unit]
Description=Percepta PatentYL — GPIO Listener (barrera servo)
After=network-online.target pigpiod.service
Wants=network-online.target pigpiod.service

[Service]
WorkingDirectory=$REMOTE_DIR
ExecStart=$VENV/bin/python3 gpio_listener.py
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF
sudo mv /tmp/percepta-gpio.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable $SERVICE

if ! systemctl is-active --quiet pigpiod; then
    sudo bash -c 'cat > /etc/systemd/system/pigpiod.service << SEOF
[Unit]
Description=pigpio daemon
After=network.target

[Service]
ExecStart=/usr/local/bin/pigpiod -g
Restart=always

[Install]
WantedBy=multi-user.target
SEOF'
    sudo systemctl daemon-reload
    sudo systemctl enable pigpiod
fi
"

# 7. Arrancar servicios
echo "[7/7] Arrancando servicios..."
ssh "$TARGET" "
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
echo "    Venv del nodo:   $VENV"
echo "    Verificar servo: ssh $TARGET 'python3 $REMOTE_DIR/servo_test.py open'"
echo "    Ver logs:        ssh $TARGET 'sudo journalctl -u $SERVICE -f'"
echo "    Iniciar stream:  ssh $TARGET '$VENV/bin/python3 $REMOTE_DIR/cam_stream.py'"
