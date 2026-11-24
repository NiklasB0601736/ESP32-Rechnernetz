# ESP32-Netzlabor

Version 1 simuliert **zehn Netzknoten plus einen Software-Master**. Zwei feste Topologien mit jeweils zwei bis drei direkten Nachbarn pro Gerät sind auswählbar. Nutzdaten, Kontrollnachrichten, Weiterleitung, Bestätigungen und Messungen laufen als einzelne virtuelle Datagramme; Abstände und ein reproduzierbarer Zufalls-Seed bestimmen das Modell.

## Starten

Python 3.10 oder neuer, aus diesem Verzeichnis:

```powershell
python -m backend
```

Im Browser **http://127.0.0.1:8000** öffnen. Es sind keine ESP32, kein Node.js und keine zusätzlichen Python-Laufzeitpakete erforderlich. Mit `--port 8001 --seed 17` lassen sich Port und Anfangs-Seed ändern.

## Aufbau

| Ordner | Aufgabe |
|---|---|
| [frontend](frontend/) | Neue V1-Oberfläche mit Netzansicht, Knotensteuerung und Diagramm-Tabs |
| [backend](backend/) | HTTP-/JSON-API, Validierung, Befehle und Simulationsuhr |
| [simulated_network](simulated_network/) | Software-Master, zehn Knoten, CBOR-Datagramme und beide gespeicherten Topologien |
| [docs](docs/) | Grundkonzept, V1-Spezifikation und frühere Frontend-Prototypen |
| [tests](tests/) | Modell-, API- und Browserprüfungen |

Die Messwerte sind **Simulationsergebnisse**, keine Hardwaremessungen. BER entsteht aus dem Bitvergleich einer virtuellen Pilotsequenz; die reale ESP-NOW-BER-Erfassung bleibt offen.

Details: [Konzept für Version 1](docs/KONZEPT_VERSION_1.md), [übergeordnetes Netzkonzept](docs/NETZKONZEPT.md), [Schnittstellen und Simulation](docs/SCHNITTSTELLEN_UND_NETZSIMULATION.md).

## Prüfen

```powershell
python -m unittest discover -s tests -p "test_v1*.py" -v
```

Für den zusätzlichen Chrome-Browsertest:

```powershell
python -m pip install -r tests/requirements.txt
python tests/v1_browser_check.py
```

Die Diagrammbibliothek liegt lokal unter [frontend/vendor](frontend/vendor/) einschließlich Lizenz. Kein CDN-Zugriff ist für die Oberfläche nötig.
