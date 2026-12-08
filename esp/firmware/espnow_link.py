"""Small ESP-NOW transport wrapper for one configured peer."""

import espnow
import network


def mac_from_hex(value):
    """Convert a MAC string such as ``24:6f:28:9e:3e:94`` to bytes."""
    parts = value.split(":")
    if len(parts) != espnow.ADDR_LEN:
        raise ValueError("Peer MAC must contain six colon-separated bytes")
    return bytes(int(part, 16) for part in parts)


class EspNowLink:
    """Own WLAN/ESP-NOW setup and expose send/receive operations."""

    def __init__(self, peer_mac, channel=1, tx_power_dbm=None):
        self.peer_mac = mac_from_hex(peer_mac) if isinstance(peer_mac, str) else peer_mac
        if len(self.peer_mac) != espnow.ADDR_LEN:
            raise ValueError("Peer MAC must be exactly six bytes")
        if not 1 <= channel <= 13:
            raise ValueError("Channel must be between 1 and 13")
        self.channel = channel
        self.tx_power_dbm = tx_power_dbm
        self._wlan = None
        self._espnow = None

    def start(self):
        self._wlan = network.WLAN(network.WLAN.IF_STA)
        self._wlan.active(True)
        # No access point is joined. The fixed channel keeps both test boards
        # on the same radio channel; ESP-NOW peer channel must match it.
        self._wlan.config(channel=self.channel)
        if self.tx_power_dbm is not None:
            self._wlan.config(txpower=self.tx_power_dbm)
        self._espnow = espnow.ESPNow()
        self._espnow.active(True)
        self._espnow.add_peer(self.peer_mac, channel=self.channel)

    def send(self, message):
        return self._espnow.send(self.peer_mac, message, False)

    def select_peer(self, mac):
        """Change the single active measurement peer between rounds."""
        address = mac_from_hex(mac) if isinstance(mac, str) else mac
        if len(address) != espnow.ADDR_LEN:
            raise ValueError("Peer MAC must be exactly six bytes")
        if address == self.peer_mac:
            return
        self._espnow.add_peer(address, channel=self.channel)
        try:
            self._espnow.del_peer(self.peer_mac)
        except OSError:
            self._espnow.del_peer(address)
            raise
        self.peer_mac = address

    def receive(self, timeout_ms=1000):
        mac, message = self._espnow.recv(timeout_ms)
        if mac is None:
            return None, None, None
        entry = self._espnow.peers_table.get(mac)
        rssi = entry[0] if entry else None
        return mac, message, rssi

    def stats(self):
        return self._espnow.stats()
