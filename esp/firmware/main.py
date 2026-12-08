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

try:
    import board_config
except ImportError:
    board_config = None


def main():
    config = board_config
    node_id = config.NODE_ID if config else NODE_ID
    peer_id = config.PEER_ID if config else PEER_ID
    peer_mac = config.PEER_MAC if config else PEER_MAC
    app_mode = config.APP_MODE if config else APP_MODE
    role = config.PROBE_ROLE if config else PROBE_ROLE
    channel = config.WIFI_CHANNEL if config else WIFI_CHANNEL
    tx_power = config.TX_POWER_DBM if config else TX_POWER_DBM
    led_pin = config.LED_PIN if config else LED_PIN
    led_active_low = config.LED_ACTIVE_LOW if config else LED_ACTIVE_LOW
    blink_seconds = config.BLINK_SECONDS if config else BLINK_SECONDS
    if app_mode == "blink":
        application = LedBlinker(Led(led_pin, led_active_low), blink_seconds)
    elif app_mode == "link_quality":
        link = EspNowLink(peer_mac, channel, tx_power)
        probe = LinkQualityProbe(node_id, peer_id, link, role)
        application = SerialCommands(probe) if role == "sender" else probe
    else:
        raise ValueError("Unknown APP_MODE: %s" % app_mode)
    EspNode(node_id, application).run()


main()
