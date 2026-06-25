import time
import pigpio

GPIO_PIN = 17
OPEN_US  = 1000   # pendiente calibrar con servo_test.py
CLOSE_US = 2000   # pendiente calibrar con servo_test.py

class Servo:
    def __init__(self):
        self._pi = pigpio.pi()
        if not self._pi.connected:
            raise RuntimeError("pigpiod no responde")

    def open(self):
        self._pulse(OPEN_US)

    def close(self):
        self._pulse(CLOSE_US)

    def _pulse(self, us):
        self._pi.set_servo_pulsewidth(GPIO_PIN, us)
        time.sleep(0.5)
        self._pi.set_servo_pulsewidth(GPIO_PIN, 0)

    def stop(self):
        self._pi.stop()
