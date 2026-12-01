"""MicroPython entry point; firmware installation is handled on the host."""

from app import LedBlinker
from espnow_link import EspNowLink
from led import Led
from link_quality import LinkQualityProbe
from node import EspNode
from serial_commands import SerialCommands

NODE_ID = "node-01"
PEER_ID = "node-02"
PEER_MAC = "10:52:1c:69:7d:a8"
APP_MODE = "blink"  # blink or link_quality
PROBE_ROLE = "receiver"  # receiver or sender (sender is connected to PC)
WIFI_CHANNEL = 1
TX_POWER_DBM = None
LED_PIN = 2
LED_ACTIVE_LOW = False
BLINK_SECONDS = 0.5


def main():
    if APP_MODE == "blink":
        application = LedBlinker(Led(LED_PIN, LED_ACTIVE_LOW), BLINK_SECONDS)
    elif APP_MODE == "link_quality":
        link = EspNowLink(PEER_MAC, WIFI_CHANNEL, TX_POWER_DBM)
        probe = LinkQualityProbe(NODE_ID, PEER_ID, link, PROBE_ROLE)
        application = SerialCommands(probe) if PROBE_ROLE == "sender" else probe
    else:
        raise ValueError("Unknown APP_MODE: %s" % APP_MODE)
    EspNode(NODE_ID, application).run()


main()
