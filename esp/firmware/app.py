"""Selectable applications that run on an ESP32 node."""

from time import sleep
from led import Led


class LedBlinker:
    """Blink a supplied LED; this is the first replaceable node application."""

    def __init__(self, led, interval_seconds=0.5):
        self.led: Led = led
        self.interval_seconds = interval_seconds

    def run(self):
        while True:
            self.led.toggle()
            sleep(self.interval_seconds)
