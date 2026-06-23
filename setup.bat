@echo off
echo === percepta_gestionTPF — setup cliente Edge ===
cd /d "%~dp0"

python -m venv .venv
if errorlevel 1 ( echo ERROR: python no encontrado & pause & exit /b 1 )

call .venv\Scripts\activate.bat
pip install --upgrade pip

echo Instalando torch CPU (puede tardar varios minutos)...
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu

echo Instalando dependencias del cliente...
pip install paho-mqtt "opencv-python>=4.8.0" numpy easyocr

echo.
echo === Setup completo ===
echo Ejecutar el dashboard:
echo   .venv\Scripts\python client\dashboard.py
echo.
echo IMPORTANTE: Configurar env.local con API_TOKEN_RUNPOD, MQTT_PASSWORD, RUNPOD_PLATE_ENDPOINT_ID
pause
