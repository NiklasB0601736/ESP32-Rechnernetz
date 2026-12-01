# Backend V1

Start: `python -m backend`, optional `--port 8001 --seed 17`.

Das Backend liefert `frontend/` aus, validiert JSON-Befehle, verwaltet Wiederholungs-IDs und treibt die virtuelle Uhr. Die Netzlogik liegt vollständig im benachbarten Modul [simulated_network](../simulated_network/).

Der HTTP-Server bindet standardmäßig an `127.0.0.1:8000`. Laufzeit: Python-Standardbibliothek. API und Grenzen stehen im [V1-Konzept](../docs/KONZEPT_VERSION_1.md#10-api-und-betrieb).

## Hardwarebetrieb mit zwei ESP32

Für den vorläufigen Ein-Hop-Betrieb `node-02` als Sender per USB verbinden,
`node-01` als Empfänger mit Strom versorgen und aus dem Repository starten:

```sh
esp/.venv/bin/python -m backend --hardware-port /dev/cu.usbserial-0001
```

Das verwendet pyserial aus der ESP-Umgebung (`cd esp && uv sync`). Der
Hardwarebetrieb öffnet eine eigene reduzierte Ansicht an `/`. `set_running`
startet bzw. stoppt wiederholte Messaufträge. Laufende Runden werden beim
Stoppen noch abgeschlossen. Ergebnisse werden standardmäßig fortlaufend nach
`esp/measurements/backend.jsonl` geschrieben. Der Pfad kann mit
`--measurement-output` geändert werden. Nur ein Prozess darf den Port öffnen.

Die IDs 0/1 sind vorläufig `node-02`/`node-01` zugeordnet. RSSI wird am
Empfänger 1 für Richtung 0 → 1 ausgewiesen. RTT ist der in der Firmware
berechnete Mittelwert, die Simulation verwendet bisher einen Median. BER,
Gegenrichtung, Entfernung und reale Routen sind für diesen Versuch unbekannt.
`set_node`, `set_topology` und die übrigen Simulationsbefehle werden im
Hardwarebetrieb abgelehnt. Die tatsächliche Firmware spricht das bisherige
JSON-Messprotokoll, die langfristige CBOR-Netzschnittstelle bleibt offen.
