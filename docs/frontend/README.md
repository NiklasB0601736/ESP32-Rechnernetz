# Frontend und Konzeptabgleich

Prüfstand: **24.11.2026**. Grundlage: [Netzkonzept](../NETZKONZEPT.md) und der ergänzende [Schnittstellenentwurf](../SCHNITTSTELLEN_UND_NETZSIMULATION.md).

Das [Frontend](esp32_netz_frontend_v8.html) ist eine lokale Konzeptsimulation mit einem Master und neun weiteren Knoten. Es enthält keine Backend-, serielle oder ESP32-Anbindung. Angezeigte Messwerte, Nachbarschaftsbestätigungen und Konfigurationsantworten werden im Browser modelliert. Die Benutzeroberfläche kennzeichnet diesen Stand ausdrücklich.

## Start

`esp32_netz_frontend_v8.html` direkt im Browser öffnen. Alternativ im Repository einen lokalen Server starten:

```powershell
python -m http.server 8000 --bind 127.0.0.1
```

Anschließend `http://127.0.0.1:8000/docs/frontend/esp32_netz_frontend_v8.html` öffnen. CSS-, Diagramm- und Icon-Abhängigkeiten liegen lokal unter `vendor/`; für den Betrieb sind weder Internetzugriff noch ein Node-Build erforderlich. Die Anwendungslogik liegt in [app.js](app.js).

## Abgleich mit dem Konzept

| Anforderung | Stand im Frontend | Verbleibende Arbeit |
|---|---|---|
| Zwei vollständige Topologien auswählen | Version 1 bietet den festen Baum und ein redundantes Netz. Der Baum benötigt N ≥ 3, das zweite Netz N ≥ 4. | Topologien später aus dem Backend laden. |
| Höchstens N Nachbarn je Knoten | Ungültige Konfigurationen und Absenkungen von N werden abgelehnt. N wird nicht automatisch erhöht. | Individuelle Grenzwerte und eine mögliche Sonderregel für den Master sind im Konzept noch offen. Das Modell verwendet einen globalen Wert für alle Knoten einschließlich Master. |
| Bestätigter Konfigurationswechsel | Ziel wird zunächst vorbereitet; die aktive Topologie bleibt erhalten. Nach simulierter Bestätigung folgen Aktivierung und Prüfung der modellierten Masterpfade. Fehlende Bestätigung oder Teilnehmer führen zum statischen Rückfall. | Echte `CONFIG_PREPARE`-/`CONFIG_READY`-/`CONFIG_ACTIVATE`-/`CONFIG_RESULT`-Nachrichten und verteilte Aktivierung fehlen. Die 400-ms-Verzögerung ist eine lokale Demonstration. |
| Statisches Rückfallziel | Immer Standardnetz 1. Simulierte Link- und Knotenausfälle bleiben beim Rückfall bestehen. | Der Fehlerauslöser ist noch ein Konzeptvorschlag. Im Modell erfolgt nach 15 Sekunden Simulationszeit ohne vollständige Master-Erreichbarkeit ein gemeinsamer Rückfall; dies ist keine verteilte Lease-Implementierung. |
| Spätere periodische Wahl des besten Rückfallziels | Noch nicht implementiert. | Kriterien, Intervall, sichere Verteilung und Speicherung festlegen. |
| Wiederverbindung und Freigaberegel | In Version 1 werden nur Kanten der gewählten Topologie genutzt. Wiederkehrende erlaubte Kontakte werden im Modell erneut nutzbar. Ein hörbarer Kontakt wird dadurch kein freigegebener Partner. | Direkter Handshake, Wiederholungsfristen, Paketverluste und echte Anwendungsbestätigungen fehlen. |
| Solltopologie und beobachtete Verbindungen unterscheiden | Sollkanten, nutzbare Partner, ausgefallene Links und optionale hörbare Kontakte werden getrennt dargestellt. Lokale Verbindung ohne Masterpfad erhält einen eigenen Zustand. | Beobachteten Zustand aus periodischen Backend-Berichten statt aus dem lokalen Modell beziehen. |
| RTT, RSSI und Zustellquote | Richtungsabhängiger RX-RSSI; modellierte Link-RTT und Zustellquote aus synthetischen Sende-/Empfangszählern. Empfangsrichtung und Zustellung zum nächsten Hop sind benannt. | Echte Messfenster, Zähler und Quellen übernehmen. Das RTT-Pfadmodell summiert Link-RTTs und ist keine gemessene Ende-zu-Ende-RTT. |
| Fehlende und alte Berichte | Nicht erreichbare Knoten erhalten keine neue Berichtsnummer; der alte Bericht wird als veraltet markiert. Diagramme zeigen Lücken statt scheinbar guter Messwerte. | Vollständiges Backend-Modell für unbekannte, veraltete, leere und unvollständige Berichte ergänzen. |
| Durchsatz und BER als Platzhalter | Beide bleiben nicht verfügbar. Erfundenen Durchsatz oder aus RSSI/Paketverlust berechnete BER gibt es nicht mehr. | Messverfahren bzw. zugängliche Empfangsebene festlegen. |
| Variables Pilotintervall | Auswahl 0,5 / 1 / 2 / 5 Sekunden; eigene modellierte Zeitplanung und sichtbarer Rundenzähler. Unabhängig von Mess- und Rückfallfristen. | Tatsächliche Bytefolgen, Versand, Empfang und Bitvergleich fehlen. |
| Sendeleistung und Zufallsbereich | Je Knoten einstellbar; Zufall wird bei einer Messrunde neu gezogen und auf den modellierten Bereich begrenzt. | Hardwarestufen, Kalibrierung, Seed und Änderungsintervall festlegen. Der Master hat in diesem Modell eine feste Leistung. |
| Bewegliche Knoten, enger physischer Aufbau und wechselnde Last | Verschieben, Lastregler, Dämpfung sowie Link- und Knotenausfälle wirken auf das lokale Modell. | Echte Bewegung, Leistungssteuerung und Lastaufträge an Hardware fehlen. Die Kartendistanz und das Funkmodell sind frei gewählte Demonstrationswerte; daraus folgt keine kalibrierte Umrechnung von Sendeleistung in reale Entfernung. |
| Spätere Topologieoptimierung und Dijkstra | Version 1 verwendet je Konfiguration unveränderte, lokal abgeleitete Beispielpfade. Manuelle Änderungen und lokale Optimierungsversuche sind als Experiment getrennt. | Backend-Optimierer implementieren. Die lokale Gradbegrenzungsheuristik garantiert keine zusammenhängende optimale Topologie. |
| JSON/CBOR und Weiterleitungsprotokoll | Noch keine Implementierung der Netzschnittstellen. | Schemas, Versionen, Fehlerantworten, Fragmentierung, Duplikaterkennung und Transportadapter ergänzen. |

Für das Dijkstra-Experiment werden folgende Kosten verwendet: Link-RTT; positive RSSI-Strafkosten `max(0, -35 - RSSI)`; oder `-log(p)` für die modellierte Zustellwahrscheinlichkeit. Letzteres maximiert das Produkt der Linkwahrscheinlichkeiten unter der vereinfachenden Unabhängigkeitsannahme. Bei der kombinierten Vorschau werden RTT, RSSI-Strafkosten und Verlust durch 20 ms, 55 dB und 100 Prozentpunkte normiert und gleich gewichtet. Die Pfadauswahl ersetzt keine Topologieoptimierung. Im undirektionalen Routingmodell wird für RSSI und Zustellung jeweils die schlechtere der beiden Richtungen verwendet; die Anzeige der Empfangspegel bleibt gerichtet.

## Gefundene und behobene Fehler

- Manuelles Verbinden erhöhte N ohne ausdrückliche Nutzereingabe; der Master war von der Grenze ausgenommen. Jetzt gelten validierte Grenzen und keine stillen Änderungen.
- Das feste Netz konnte durch einzelne Linkaktionen verändert werden. Version 1 sperrt manuelle Topologieänderungen; ein simulierter Linkausfall verändert die Freigabeliste nicht.
- Die alten RSSI-Kosten bevorzugten schwächere Verbindungen. Die Kostentransformation ist korrigiert; die Zustellkosten berücksichtigen das Produkt statt einer willkürlichen Verlustsumme.
- Rückfallzeit verstrich bei Messfunktionsaufrufen, etwa durch Bedienung und Verschieben. Sie hängt jetzt ausschließlich von der fortschreitenden Simulationszeit ab. Alle Knoten wechseln auf dasselbe feste Rückfallziel.
- Rückfall entfernte injizierte Linkausfälle. Die Fehlerursachen bleiben nun bestehen und müssen unabhängig behoben werden.
- Anzeigeaktualisierungen erzeugten Messpunkte und vermischten Historien unterschiedlicher Knoten. Pro Knoten gibt es jetzt begrenzte Historien, die nur bei einer Messrunde wachsen. Auswahlwechsel zeigen die passende Historie.
- Fehlende Daten erschienen als aktuelle Berichte bzw. ließen alte Diagrammwerte stehen. Neue Messpunkte erhalten nun Lücken; Verfügbarkeit und Berichtsstand bleiben sichtbar.
- Der Pfad wurde vom Master zum Knoten angezeigt. Die sichtbare Reihenfolge führt nun vom ausgewählten Knoten zum Master.
- RSSI wurde aus der gemittelten Sendeleistung beider Enden berechnet. Empfangsrichtungen werden jetzt getrennt modelliert.
- Diagramme starteten mit erfundenen historischen Messwerten. Die Vorbelegung wurde entfernt.
- Pilotintervall änderte nur einen Rechenparameter. Es steuert nun einen eigenen modellierten Zeitplan.
- Graph- und Tabellenaktualisierungen ersetzten klickbare Elemente während der Bedienung. Kanten-Hitflächen, gleichbleibende Tabellenaktionen und Nachbaroptionen behalten ihre DOM-Identität.
- Verschieben war nur mit Mausereignissen umgesetzt. Pointer-Ereignisse unterstützen auch Touch; die Mobilansicht vermeidet horizontales Überlaufen.
- Unversionierte CDN-Abhängigkeiten erschwerten den Betrieb ohne Internet. Die benötigten Abhängigkeiten liegen jetzt lokal und mit Versionsangaben und Lizenzen vor.

## Funktionsprüfung

**Ergebnis: 58 von 58 automatisierten Prüfungen bestanden** in einem echten Chrome im Hintergrund unter Windows. Geprüft wurden Desktop (1440 × 1000), Mobilansicht (390 × 844), Start über einen lokalen HTTP-Server und direkt über `file://`. Externe HTTPS-Ressourcen waren dabei gesperrt. Es gab keine unbehandelten JavaScript-Ausnahmen und keine fehlgeschlagenen Ressourcenanfragen.

Die Prüfungen decken Initialisierung, komplette Topologien, N-Grenzen einschließlich Master, vorbereitete Aktivierung, fehlende Bestätigung, abgeschaltete Teilnehmer, statischen Rückfall, fortbestehende Fehlerursachen, Wiederverbindung im Modell, Freigaberegeln, gerichtete Messwerte, Kostenmodelle, Diagrammhistorien, Platzhalter, Pilotintervalle, Pause/Fortsetzen, experimentelle Änderungen, mobile Bedienung und einen Klick während einer Messaktualisierung ab.

Erneut ausführen, vom Repositoryverzeichnis aus:

```powershell
python -m pip install -r tests/requirements.txt
python tests/frontend_browser_check.py
```

Der Test benötigt Chrome am Standardpfad `C:\Program Files\Google\Chrome\Application\chrome.exe`. Er startet einen lokalen HTTP-Server und einen separaten Browser mit temporärem Profil und beendet beide danach. Ergebnisse und Screenshots werden unter dem ignorierten Ordner `.codex-tmp/` gespeichert. Die Prüfung belegt die getesteten Abläufe der lokalen Simulation; Backend-Kommunikation, reale Funkübertragung, verteilte Konfigurationswechsel und Hardwaremessungen sind damit nicht geprüft.

## Lokale Abhängigkeiten

| Abhängigkeit | Version | Quelle / Lizenz |
|---|---|---|
| Tailwind CSS Browser-Laufzeit | 3.4.17 | `https://cdn.tailwindcss.com` (lokal gespeicherte Version); [MIT-Lizenz](vendor/TAILWIND-LICENSE.txt) |
| Chart.js | 4.5.1 | `https://cdn.jsdelivr.net/npm/chart.js@4.5.1/dist/chart.umd.min.js`; [MIT-Lizenz](vendor/CHART-LICENSE.txt) |
| Font Awesome Free, CSS und WOFF2-Schriften | 6.4.0 | `https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/`; [Lizenzen](vendor/FONTAWESOME-LICENSE.txt) |

Die Tailwind-Browser-Laufzeit dient dem Prototyp. Für eine spätere ausgelieferte Anwendung sollte daraus beim Build eine statische CSS-Datei erzeugt werden.
