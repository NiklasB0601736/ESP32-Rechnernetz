"""GPIO-backed LED output for MicroPython devices."""

from machine import Pin


class Led:
    """Control one LED connected to an ESP32 GPIO pin."""

    def __init__(self, pin_number, active_low=False):
        self.pin_number = pin_number
        self.active_low = active_low
        self._pin = Pin(pin_number, Pin.OUT)
        self.off()

    def on(self):
        self._pin.value(0 if self.active_low else 1)

    def off(self):
        self._pin.value(1 if self.active_low else 0)

    def toggle(self):
        self._pin.value(1 - self._pin.value())
