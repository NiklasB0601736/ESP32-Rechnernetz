# Frontend und Konzeptabgleich

**Aktuelle V1-Oberfläche:** Die überarbeitete ausführbare Version liegt jetzt unter [frontend/](../../frontend/README.md), mit API unter `backend/` und eigenem Netzmodul unter `simulated_network/`. Start im Repository: `python -m backend`, dann http://127.0.0.1:8000 öffnen. Sie verwendet zehn Knoten plus Master und zwei feste Topologien mit je zwei bis drei Nachbarn. [V1-Konzept und Modellgrenzen](../KONZEPT_VERSION_1.md). Diese Datei beschreibt im Weiteren den älteren Prototyp in `docs/frontend/` und dessen damalige Prüfungen.

Prüfstand: **24.11.2026**. Grundlage: [Netzkonzept](../NETZKONZEPT.md) und der ergänzende [Schnittstellenentwurf](../SCHNITTSTELLEN_UND_NETZSIMULATION.md).

Das [Frontend](esp32_netz_frontend_v8.html) ist eine lokale Konzeptsimulation mit einem Master und neun weiteren Knoten. Es enthält keine Backend-, serielle oder ESP32-Anbindung. Angezeigte Messwerte, Nachbarschaftsbestätigungen und Konfigurationsantworten werden im Browser modelliert. Die Benutzeroberfläche kennzeichnet diesen Stand ausdrücklich.

**Ergänzung: eigener RSSI-Modus.** Unter „Stufe“ ist „RSSI-Netz: 1 bis N direkte Nachbarn (lokal)“ auswählbar. Die beiden festen Topologien bleiben als Testszenarien erhalten. Für den nächsten separaten Netzsimulator ist ein **PC-Software-Master** festgelegt; dieser ist noch nicht an das Frontend angebunden.

## Start

`esp32_netz_frontend_v8.html` direkt im Browser öffnen. Alternativ im Repository einen lokalen Server starten:

```powershell
python -m http.server 8000 --bind 127.0.0.1
```

Anschließend `http://127.0.0.1:8000/docs/frontend/esp32_netz_frontend_v8.html` öffnen. CSS-, Diagramm- und Icon-Abhängigkeiten liegen lokal unter `vendor/`; für den Betrieb sind weder Internetzugriff noch ein Node-Build erforderlich. Die Anwendungslogik liegt in [app.js](app.js).

## Abgleich mit dem Konzept

**Neu im Frontend-Konzept:** Zwei zeitlich abgestimmte, gestapelte Flächendiagramme für Knotenverfügbarkeit (binärer Beitrag 0/1 je Knoten) und Nutzdatendurchsatz (am Master empfangener Strom je Ursprungsknoten). Farben und Knotenreihenfolge bleiben gleich; die Oberkante zeigt jeweils die Gesamtsumme. [Darstellung und Messdefinitionen](../NETZKONZEPT.md#frontend-zeitdiagramme-für-verfügbarkeit-und-nutzdatendurchsatz) sowie die [gemeinsame Vorschaugrafik](../images/verfuegbarkeit-datenverkehr-vorschau.png) sind im Netzkonzept aufgenommen. Diese beiden Diagramme sind eine geplante Erweiterung und noch nicht in der laufenden Oberfläche implementiert; die Durchsatzerfassung bleibt bis zur Umsetzung nicht verfügbar.

**Ebenfalls bestätigt:** [Ast-Balkendiagramme für Durchsatz und BER](../NETZKONZEPT.md#frontend-durchsatz-und-ber-je-knoten-entlang-vollständiger-äste) zeigen alle Stationen vom Endknoten bis einschließlich Master. Der Durchsatz verfolgt denselben Ursprungsstrom; BER ist dem eingehenden Hop je Empfänger zugeordnet und am sendenden Endknoten nicht verfügbar. Die [Vorschaugrafik](../images/ast-durchsatz-ber-vorschau.png) verwendet dieselben Knotenfarben und synthetische Werte. Diese Ansicht ist ebenfalls noch nicht implementiert.

**Zusätzliches Auswahlkriterium:** Verbindungsstabilität aus der Ausfallrate ergänzt RTT, RSSI, Zustellquote, Goodput, Lastverteilung und die später messbare BER. Ausfalldauer und Wiederherstellungszeit sollen bei der Ausarbeitung berücksichtigt werden; Definition, Bewertungsfenster und Gewichte bleiben offen. [Kriterien und Auswertungsziele](../NETZKONZEPT.md#bestätigte-kriterien-und-auswertungsziele) sind im Konzept zusammengefasst. Ein Stabilitätsoptimierer oder eine reale BER-Messung wird dadurch nicht als vorhanden ausgewiesen.

| Anforderung | Stand im Frontend | Verbleibende Arbeit |
|---|---|---|
| Zwei vollständige Topologien auswählen | Version 1 bietet den festen Baum und ein redundantes Netz. Der Baum benötigt N ≥ 3, das zweite Netz N ≥ 4. | Topologien später aus dem Backend laden. |
| Höchstens N Nachbarn je Knoten | Ungültige Konfigurationen und Absenkungen von N werden abgelehnt. N wird nicht automatisch erhöht. | Individuelle Grenzwerte und eine mögliche Sonderregel für den Master sind im Konzept noch offen. Das Modell verwendet einen globalen Wert für alle Knoten einschließlich Master. |
| Mindestens ein Partner und Auswahl nach RSSI | Im RSSI-Modus wird aus allen im Modell gegenseitig nutzbaren Kandidaten gewählt. Zuerst wird die Zahl der Knoten mit mindestens einem Partner maximiert, dann die Master-Erreichbarkeit, dann werden lexikografisch stärkere Links bevorzugt. Beide Enden halten N ein. Unvermeidbare Isolation und fehlende Masterpfade werden gemeldet. | Die Prioritäten und der schlechtere Empfangspegel beider Richtungen als Linkwert sind Modellentscheidungen. Verteilte Nachbarschaftsbestätigung und die Übernahme in den PC-Master fehlen. |
| N ist keine Kettenlänge | N zählt nur direkte aktive Partner. Im RSSI-Modus sind N = 1 und N = 2 unabhängig von den festen Testtopologien einstellbar. Längere Mehrsprungpfade bleiben zulässig. | Das vorgeschlagene unabhängige `hop_limit` gehört zum späteren Nachrichtenprotokoll. |
| Vollständige lokale Verbindungsmessliste | `nodeResults[id].linkMeasurements` enthält sämtliche im Modell empfangbaren Gegenüber mit RSSI, Zustellzählern und modellierter RTT auch außerhalb zugewiesener Partnerschaften; die Liste darf länger als N sein. | CBOR-Berichte werden noch nicht verschickt. `model_rtt_us` ist ein Modellwert; echte RTT-Statistiken bleiben mangels Paketmessung `null`. |
| Zentrale Topologieentscheidung | Die Berechnung im Browser vertritt die Backendrolle. ESP32-Modelle filtern keine Messliste nach N und wählen keine eigenen Top-N-Nachbarn. | `activeNeighbors` ist ausschließlich interner Istzustand für UI/Modellprüfung, kein Pflichtfeld eines ESP32-Messberichts. Die Backendvorgabe und ihre tatsächliche Bestätigung sind später getrennt zu übertragen. |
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

Der RSSI-Modus verwendet [rssi_neighbors.js](rssi_neighbors.js) für eine exakte Suche auf dem kleinen Zehn-Knoten-Modell. Die stärkeren Kanten werden zuerst geprüft; schwächere können nötig sein, um vermeidbare Isolation oder eine Mastertrennung zu verhindern. Bei Gleichstand der RSSI-Werte entscheidet die Kanten-ID. Es wird keine maximale RSSI-Summe behauptet und kein skalierender Optimierer für große Netze bereitgestellt. Bei einem Stern mit drei Blättern und N = 2 am Zentrum ist mindestens ein isoliertes Blatt unvermeidbar; auch physische Hörbarkeit kann diesen Kapazitätskonflikt nicht lösen.

Diese Suche ist eine zentrale Berechnung über den Modellgraphen, kein Algorithmus auf den einzelnen ESP32. Der RSSI-Vergleichsmodus verwendet RSSI als Auswahlkriterium; die Messliste bleibt für spätere Entscheidungen mit RTT, Zustellquote und anderen Metriken vollständig. Eine passive einseitige Empfangsbeobachtung bleibt enthalten, auch wenn keine RTT über einen Rückweg modelliert werden kann. Die spätere Firmware erhält Messaufträge, meldet deren Ergebnisse und führt nur zentral zugewiesene Partner/Routen aus.

In diesem Modus werden die alten Sollkanten nicht bevorzugt, manuelle Partneränderungen sind gesperrt und ein automatischer Rückfall in die feste Testtopologie wird nicht vorgetäuscht. Ein Wechsel zurück in den festen Testmodus wird abgelehnt, wenn dessen Topologien das aktuell eingestellte N überschreiten. Das Modell weist ausdrücklich darauf hin, dass keine verteilte Konfigurationsaktivierung stattfindet.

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

Zusätzlich bestehen **18 von 18 RSSI-/Messlistenprüfungen**: Auswahl gegen eine unabhängige vollständige Suche auf 100 kleinen Graphen, Mindestanbindung trotz ungünstiger gieriger Auswahl, lange Kette bei N = 2, unlösbarer Stern, stärkere Links bei gleichwertiger Anbindung, Ausfälle, vollständige Messliste, RTT und Zustellzähler auch für nicht zugewiesene Gegenüber, Trennung von Modellwerten und Messstatistiken, Masterrichtung und Wechsel zwischen den Betriebsarten. Zusammen mit den 58 bisherigen Browserprüfungen sind damit 76 Prüfungen erfolgreich.

Die Prüfungen decken Initialisierung, komplette Topologien, N-Grenzen einschließlich Master, vorbereitete Aktivierung, fehlende Bestätigung, abgeschaltete Teilnehmer, statischen Rückfall, fortbestehende Fehlerursachen, Wiederverbindung im Modell, Freigaberegeln, gerichtete Messwerte, Kostenmodelle, Diagrammhistorien, Platzhalter, Pilotintervalle, Pause/Fortsetzen, experimentelle Änderungen, mobile Bedienung und einen Klick während einer Messaktualisierung ab.

Erneut ausführen, vom Repositoryverzeichnis aus:

```powershell
python -m pip install -r tests/requirements.txt
python tests/frontend_browser_check.py
python tests/rssi_neighbors_check.py
```

Der Test benötigt Chrome am Standardpfad `C:\Program Files\Google\Chrome\Application\chrome.exe`. Er startet einen lokalen HTTP-Server und einen separaten Browser mit temporärem Profil und beendet beide danach. Ergebnisse und Screenshots werden unter dem ignorierten Ordner `.codex-tmp/` gespeichert. Die Prüfung belegt die getesteten Abläufe der lokalen Simulation; Backend-Kommunikation, reale Funkübertragung, verteilte Konfigurationswechsel und Hardwaremessungen sind damit nicht geprüft.

## Lokale Abhängigkeiten

| Abhängigkeit | Version | Quelle / Lizenz |
|---|---|---|
| Tailwind CSS Browser-Laufzeit | 3.4.17 | `https://cdn.tailwindcss.com` (lokal gespeicherte Version); [MIT-Lizenz](vendor/TAILWIND-LICENSE.txt) |
| Chart.js | 4.5.1 | `https://cdn.jsdelivr.net/npm/chart.js@4.5.1/dist/chart.umd.min.js`; [MIT-Lizenz](vendor/CHART-LICENSE.txt) |
| Font Awesome Free, CSS und WOFF2-Schriften | 6.4.0 | `https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/`; [Lizenzen](vendor/FONTAWESOME-LICENSE.txt) |

Die Tailwind-Browser-Laufzeit dient dem Prototyp. Für eine spätere ausgelieferte Anwendung sollte daraus beim Build eine statische CSS-Datei erzeugt werden.
