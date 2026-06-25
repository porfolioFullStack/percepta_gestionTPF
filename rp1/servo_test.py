"""
Calibración manual del servo en GPIO17.
Uso:
  python3 servo_test.py open
  python3 servo_test.py close
  python3 servo_test.py pulse <microsegundos>

Ajustar OPEN_US y CLOSE_US en servo.py con los valores encontrados.
Rango SG90: 500–2400 us. Típico: 1000=0°, 1500=90°, 2000=180°.
"""
import sys, time, pigpio

GPIO_PIN = 17
pi = pigpio.pi()
if not pi.connected:
    print("ERROR: pigpiod no responde — ejecutar: sudo systemctl start pigpiod")
    sys.exit(1)

def mover(us):
    print(f"Pulso: {us} us")
    pi.set_servo_pulsewidth(GPIO_PIN, us)
    time.sleep(0.8)
    pi.set_servo_pulsewidth(GPIO_PIN, 0)
    print("Señal cortada")

cmd = sys.argv[1] if len(sys.argv) > 1 else ""

if cmd == "open":
    mover(1000)
elif cmd == "close":
    mover(2000)
elif cmd == "pulse" and len(sys.argv) > 2:
    mover(int(sys.argv[2]))
else:
    print(__doc__)

pi.stop()
