# Frontend V1

Aktuelle Oberfläche für das [V1-Konzept](../docs/KONZEPT_VERSION_1.md). Über `python -m backend` starten und http://127.0.0.1:8000 öffnen. Ein direktes Öffnen der HTML-Datei verbindet kein Backend.

Das Frontend liest den Zustand von `/api/state` und sendet Befehle an `/api/commands`. Es berechnet keine Zufallsmesswerte und simuliert keine eigenen Netzknoten. Die Daten entstehen im separaten Modul `simulated_network/`.

Ansichten: elf Geräte mit virtuellen Abständen; Knoteneinstellungen und Linkausfälle; Gesamtgoodput; gestapelte Verfügbarkeit und Nutzdaten; vollständige Astvergleiche; Linkmetriken; Datagramm- und Ereignisprotokoll. Diagrammfarben, Ursprungsströme und Messrichtungen bleiben konsistent.

`vendor/chart.umd.min.js` ist Chart.js 4.5.1, lokal aus dem bisherigen Prototyp übernommen. Die [MIT-Lizenz](vendor/CHART-LICENSE.txt) liegt bei. Keine Build-Werkzeuge oder externen Schrift-/CSS-Dienste erforderlich.
