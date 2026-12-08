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

Für den neu geplanten Vier-Geräte-Aufbau wird der bisherige Sender mit MAC
`10:52:1c:69:7d:a8` als `node-01` und der bisherige Empfänger mit MAC
`7c:9e:bd:f4:f5:d0` als `node-02` bezeichnet. Diese Neuzuordnung steht in
`esp/topologies/star_1_sender_3_receivers.json`. Der bestehende Hardwareadapter
und die bereits aufgespielten Programme verwenden noch die alten IDs. Sie
müssen bei der Implementierung des neuen Aufbaus gemeinsam angepasst werden.
Alte Messprotokolle behalten ihre ursprünglichen IDs.

## Boards über das Frontend einrichten

Aus dem Repository mit der ESP-Umgebung starten:

```sh
esp/.venv/bin/python -m backend --setup
```

`http://127.0.0.1:8000` öffnen, USB-Port auswählen und das Board prüfen.
Danach können MicroPython mit expliziter FLASH-Bestätigung installiert oder
Programm und Board-Konfiguration übertragen werden. Die Einrichtung prüft die
MAC-Adresse vor jeder Aktion erneut. `board_config.py` wird nur auf dem Board
angelegt; die gemeinsame Firmware im Repository bleibt für alle Boards gleich.

Die Konfiguration enthält gegenwärtig eine Partner-ID und eine Partner-MAC.
Das Messprogramm und der Hardwareadapter unterstützen weiterhin nur die
bestehende direkte Zwei-Geräte-Messung; die Konfiguration zusätzlicher Partner
und Mehrhop-Kommunikation folgen in den nächsten Ausbauschritten. Einrichtung
und Hardwaremessung beanspruchen den Port jeweils exklusiv und laufen in
getrennten Backend-Modi.
