# Backend V1

Start: `python -m backend`, optional `--port 8001 --seed 17`.

Das Backend liefert `frontend/` aus, validiert JSON-Befehle, verwaltet Wiederholungs-IDs und treibt die virtuelle Uhr. Die Netzlogik liegt vollständig im benachbarten Modul [simulated_network](../simulated_network/).

Der HTTP-Server bindet standardmäßig an `127.0.0.1:8000`. Laufzeit: Python-Standardbibliothek. API und Grenzen stehen im [V1-Konzept](../docs/KONZEPT_VERSION_1.md#10-api-und-betrieb).
