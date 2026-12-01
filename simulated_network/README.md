# Simuliertes ESP32-Netz V1

Dieses Modul enthält den Software-Master M0, zehn virtuelle ESP32 und den gesamten Datagrammverkehr des V1-Profils. Es benötigt weder HTTP noch Browser und kann mit einer vorgegebenen virtuellen Zeit deterministisch ausgeführt werden:

```python
from simulated_network import NetworkSimulation

network = NetworkSimulation(seed=7)
network.advance(10)
state = network.snapshot()
```

Die beiden JSON-Dateien unter `topologies/` enthalten alle elf Geräte, Kanten und virtuellen Abstände. Der Validator verlangt zwei bis drei direkte Partner je Gerät und vollständige Erreichbarkeit im Sollgraphen. A ist das statische Rückfallziel.

`engine.py` verwaltet Ereignisse, CBOR-Frames, Fragmentierung, Hop-ACKs, Wiederholungen, queues, Berichte und Konfigurationswechsel. `codec.py` unterstützt ein begrenztes Profil aus [CBOR, RFC 8949](https://www.rfc-editor.org/rfc/rfc8949.html): definite Container, Zeichen-/Bytefolgen, Ganzzahlen, endliche 64-Bit-Fließkommazahlen, boolesche Werte und null. Es implementiert weder vollständiges CBOR noch ESP-NOW selbst.

Die BER ist ein Bitvergleich im explizit definierten virtuellen Kanal vor CRC-Verwerfung. Er ist nicht mit einer Messung realer beschädigter ESP-NOW-Anwendungsdaten gleichzusetzen. Vollständige Modelle, Parameter und Grenzen: [Konzept Version 1](../docs/KONZEPT_VERSION_1.md).
