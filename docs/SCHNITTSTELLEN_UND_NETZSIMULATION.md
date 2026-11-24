# Schnittstellen und Vorbereitung einer Netzsimulation

Stand: 24.11.2026. Grundlage: [NETZKONZEPT.md](NETZKONZEPT.md), insbesondere Abschnitt 5.

Dieses Dokument beschreibt, welche Komponenten welche Daten austauschen und wie eine spätere Simulation die übrigen Netzknoten gegenüber dem Master vertreten kann. Es implementiert noch keinen Simulator und keine Firmware.

**Status der Aussagen:** JSON an den PC-Schnittstellen, CBOR im Netz, zwei vollständige Testtopologien und die grundsätzlichen Nachrichtenfamilien sind aus dem Netzkonzept übernommen. Konkrete Feldnamen, zusätzliche Nachrichtentypen, Transportadapter, Testnetze und Zahlenwerte in diesem Dokument sind **Entwurfsvorschläge**. Sie ergänzen das Konzept, ohne dessen offene Entscheidungen als bereits beschlossen zu behandeln. Ein endgültiges maschinenlesbares Schema und ein bytegenaues Funkformat folgen vor der Implementierung.

## 1. Gesamtüberblick

```mermaid
flowchart LR
    F[Frontend] <-->|JSON; Transport noch offen| B[Backend]
    B <-->|Seriell: UTF-8-JSON pro Zeile| M[Master]
    M <-->|CBOR; Funkverfahren noch offen| N[Direkte Netznachbarn]
    N <-->|CBOR; Weiterleitung über Zwischenknoten| R[Weitere Netzknoten]
    S[Netzsimulator] <-.->|Alternative zum übrigen Netz; Adapter erforderlich| M
```

Der Master ist selbst ein Netzknoten und zugleich das Gateway zum Backend. Der Simulator ersetzt zunächst die anderen Knoten einschließlich ihrer Verbindungen und Weiterleitungsabläufe. Er benötigt deshalb einen Rückkanal für Befehle des Masters.

| Schnittstelle | Richtung | Ausgetauschte Daten | Format und Rahmung | Stand |
|---|---|---|---|---|
| Frontend ↔ Backend | Frontend → Backend | Topologieauswahl, Knoteneinstellungen, Messparameter, Ereignisse, später Optimierungskriterien | JSON; HTTP für Befehle und WebSocket für laufende Aktualisierungen als Vorschlag | JSON übernommen; Transport offen |
| Frontend ↔ Backend | Backend → Frontend | Solltopologie, beobachteter Graph, Messwerte, Aktualität, Erreichbarkeit, Befehlsfortschritt und Fehler | JSON; vollständiger Zustand als Einstieg, spätere Änderungen optional | Inhalte übernommen; konkrete API offen |
| Backend ↔ Master | Backend → Master | Vollständige Zielkonfiguration, Routinginformationen, Messaufträge, Einstellungen | Seriell; ein kompaktes UTF-8-JSON-Objekt je Zeile | Formatrichtung und Zeilenrahmung übernommen |
| Backend ↔ Master | Master → Backend | Einzelberichte der Ursprungsknoten, Startmeldungen, Konfigurationsantworten, Rückfallereignisse; eigener Masterstatus als Ergänzung | Dieselbe serielle JSON-Rahmung | Masterstatus und Zusatzmetadaten neu vorgeschlagen |
| Master ↔ direkte Nachbarn | Beide | Direkte Nachbarschaftsverwaltung, Messpakete, eigene bzw. weitergeleitete Berichte und Befehle | CBOR in Funkdatagrammen; ESP-NOW ist eine mögliche Umsetzung | CBOR übernommen; Funkverfahren offen |
| Netzknoten ↔ Netzknoten | Beide | Dieselben logischen Netznachrichten; zusätzlich Weiterleitung für andere Ursprungsknoten | Derselbe CBOR-Vertrag wie zum Master | Kein zweites Protokoll für entfernte Knoten |
| Simulator ↔ Master | Beide | Empfangene Netzdatagramme einschließlich Empfangskontext sowie Sendewünsche und Sendeergebnisse | CBOR am virtuellen Netzanschluss; tatsächlicher Träger abhängig vom Master | Neu vorgeschlagene Testgrenze |
| Szenariosteuerung ↔ Simulator | Beide | Startnetz, Linkprofile, Seed, Ausfallereignisse, Zeitfortschritt, Protokollierung | Lokale JSON-Dateien und interne API als Vorschlag | Nur Teststeuerung; kein reguläres Netzknotenprotokoll |

**Drei unterschiedliche Dinge:** JSON/CBOR bestimmen die Kodierung. Seriell, HTTP oder Funk bestimmen den Transport. Versionen, Bestätigungen, Weiterleitung und Fehlerbehandlung bestimmen das Anwendungsprotokoll. CBOR übernimmt weder Routing noch Zustellgarantien.

Im vorhandenen [Frontend-Prototyp](frontend/esp32_netz_frontend_v8.html) werden Werte und Topologien bereits lokal in JavaScript berechnet. Diese Darstellung ist noch keine Implementierung der hier beschriebenen Backend- oder Master-Schnittstelle. Für den Simulator sollten insbesondere künstliche BER- und Durchsatzwerte daraus nicht ungeprüft als Messwerte übernommen werden.

## 2. Frontend ↔ Backend

| Datenobjekt | Richtung | Vorgeschlagene Angaben | Antwort bzw. Wirkung |
|---|---|---|---|
| Topologieauswahl | Frontend → Backend | `request_id`, `topology_id` | Backend prüft das Ziel und startet einen Konfigurationsvorgang. Auswahl ist noch kein Beweis der Aktivierung. |
| Knoteneinstellung | Frontend → Backend | `request_id`, `node_id`, Leistungsmodus, feste Sendeleistung oder Zufallsbereich und Änderungsintervall | Validierung und Weitergabe; wirksamer Wert wird später bestätigt. |
| Messkonfiguration | Frontend → Backend | Messfenster, Paketanzahl und -größe, Probe-/Status-/Pilotintervalle | Bestätigter Messplan mit Runde und Konfigurationsbezug |
| Ereignis | Frontend → Backend | Ereignis-ID, Ziel, Art, Parameter, Ausführungszeit und Kennzeichnung `real`/`simulated` | Auftrag angenommen, ausgeführt oder abgelehnt |
| Netzabbild | Backend → Frontend | Zustandrevision, Knoten, Sollkanten, beobachtete gerichtete Kanten, Messfenster, Alter und Datenherkunft | Frontend zeichnet den vom Backend gelieferten Zustand. |
| Vorgangsstatus | Backend → Frontend | `request_id`, `transaction_id`, Zustand, betroffene Knoten, Fehler | Anzeige von Vorbereitung, Aktivierung und Ergebnis |

Vorschlag: Das Backend erzeugt einen versionierten vollständigen Zustand. Bei Verbindungsaufbau oder nach einer Unterbrechung lädt das Frontend diesen Zustand neu. Falls später nur Änderungen übertragen werden, brauchen diese eine Bezugsrevision und eine Möglichkeit zur erneuten vollständigen Synchronisierung.

Fehlende Berichte, alte Berichte und eine gemeldete leere Nachbarliste bleiben sichtbar verschieden. Die Ansicht zeigt getrennt, ob eine Kante gewünscht, bestätigt, aktuell messbar oder ausgefallen ist. Gegenrichtungen werden nicht automatisch gleichgesetzt.

## 3. Backend ↔ Master

### 3.1 Transport

Über die serielle Verbindung wird jedes Objekt kompakt als UTF-8-JSON mit abschließendem LF übertragen. Die eingerückten Beispiele in diesem Dokument dienen der Lesbarkeit; auf der Leitung steht jedes Objekt in einer Zeile.

Der Empfänger sammelt Bytes bis zum Zeilenende. Ein einzelner Leseaufruf kann Teile einer Zeile oder mehrere Zeilen enthalten. Ein unvollständiger Rest wird zunächst gepuffert; bei Fristüberschreitung, Überlänge oder Verbindungsabbruch wird er verworfen. Nach einer ungültigen vollständigen Zeile wird am nächsten Zeilenende weitergelesen. Debugtext erhält einen getrennten Kanal oder einen eigenen JSON-Nachrichtentyp.

Baudrate, maximale Zeilenlänge, Puffer und Fristen sind vor der Umsetzung festzulegen. Die JSON-Zeilenlänge muss auch einen vollständig zusammengesetzten Bericht mit Gatewaymetadaten aufnehmen können; die Funkpaketgrenze ist dafür kein passender Ersatz.

### 3.2 Inhalte und Zuständigkeit

| Richtung | Inhalt | Verarbeitung |
|---|---|---|
| Backend → Master | `CONFIG_PREPARE`: Zieltopologie mit Knotenkonfigurationen | Backend liefert vollständigen geprüften Stand; Master verteilt den jeweils benötigten Ausschnitt. |
| Backend → Master | `CONFIG_ACTIVATE`: Bezug auf vorbereiteten Vorgang | Master koordiniert die Verteilung; Erfolg ergibt sich erst aus den Ergebnissen der Knoten. |
| Backend → Master | `MEASUREMENT_CONFIG`: Runde und Messplan | Master verteilt und berücksichtigt seinen eigenen Messanteil. |
| Backend → Master | Einstellungen/Ereignisse | Konkrete Nachrichtennamen noch offen; vorgeschlagene Ergänzungen siehe Abschnitt 4.4. |
| Master → Backend | `NODE_HELLO`, `NODE_REPORT`, `CONFIG_READY`, `CONFIG_RESULT`, `COMMAND_RESULT`, `FALLBACK_EVENT` | Ursprung und fachliche Inhalte bleiben zuordenbar; Funktransport wird in JSON umgesetzt. |
| Master → Backend | `MASTER_STATUS`, `PROTOCOL_ERROR` | Ergänzungsvorschlag: Startsitzung, Betriebsart, Protokollfähigkeiten, Puffer-/Parserfehler und Überlastung |

Für Antworten ist zwischen **vom Master angenommen**, **am Ziel empfangen**, **geprüft**, **vorbereitet** und **aktiviert** zu unterscheiden. Eine sofortige serielle Annahmeantwort darf keinen erfolgreichen Topologiewechsel behaupten.

**Vorgeschlagene JSON-Darstellung nach Empfang eines Netzberichts:** Die Felder des logischen Berichts bleiben auf oberster Ebene wie im Netzkonzept. Der Master ergänzt ein reserviertes Objekt `gateway`. Es enthält seine ID, den letzten direkten Sender, Empfangszeit, tatsächlichen Eingangsadapter und die Herkunft der Nutzdaten. Das Netz darf dieses Objekt nicht als vertrauenswürdige Gatewayangabe vorgeben.

Eigene Messberichte des Masters verwenden `source_id = "M"` und seine eigene Startsitzung. Sie dürfen nicht als Bericht eines Nachbarknotens auftreten.

## 4. Netzknoten ↔ Master im Detail

### 4.1 Direkter Funkkontakt und logischer Ursprung

Beispiel: `D → B → M`. D hat keine direkte Verbindung zum Master M. D erzeugt seinen Bericht und sendet ihn an B. B leitet ihn weiter. M empfängt unmittelbar von B, die Messdaten stammen weiterhin von D.

| Angabe | Wert im Beispiel | Bedeutung |
|---|---|---|
| `source_id` | `D` | Erzeuger der logischen Nachricht |
| `boot_id`, `sequence` | Startsitzung von D und dessen Sequenz | Gemeinsam mit D die Nachrichtenidentität |
| `destination_id` | `M` | Endziel |
| Nächster Hop bei D | `B` | Direkter Transportpartner auf dem Weg zum Ziel |
| Letzter Sender am Master | `B` | Empfangsmetadatum dieses Funkhops |
| RSSI des Empfangs bei M | Empfangspegel von `B → M` | Gehört zum letzten Hop; ersetzt keinen Messwert von D. |
| RSSI im Bericht von D für B | Empfangspegel von `B → D` | Von D im eigenen Messfenster erhoben |

Der Master bekommt keine vollständige Verbindungstabelle des gesamten Netzes von jedem Weiterleiter. Er bekommt einzeln identifizierbare Ursprungsberichte. Dass B erreichbar ist, beweist weder die Erreichbarkeit von D noch die Aktualität seines Berichts.

### 4.2 Gemeinsame Felder logischer Netznachrichten

Die folgenden Felder sind ein lesbarer Schemaentwurf, kein festgelegtes Speicherlayout. Die Tabellen beschreiben dekodierte Inhalte; im Funk werden sie als CBOR kodiert. Kurze direkte Messpakete dürfen ein eigenes kleineres Schema erhalten.

| Feld | Vorgeschlagener Typ | Bedeutung und Regel |
|---|---|---|
| `schema_version` | positive Ganzzahl | Version des Anwendungsprotokolls; unabhängig von Firmware-, Topologie- und CBOR-Version |
| `type` | festgelegter Textwert | Beispielsweise `NODE_REPORT` |
| `source_id` | begrenzter Text | Stabile logische ID; Zuordnung zu MAC-Adresse getrennt verwalten |
| `boot_id` | begrenzter Text | Neue, praktisch eindeutige Startsitzung je Neustart, auch beim Master |
| `sequence` | nichtnegative Ganzzahl | Innerhalb einer Startsitzung eindeutig; Überlauf vorab regeln |
| `destination_id` | begrenzter Text | Logisches Endziel; Verteilung an mehrere Ziele zunächst über getrennte Unicast-Aufträge vorschlagen |
| `hop_limit` | kleine positive Ganzzahl bei Erzeugung | Verbleibendes Weiterleitungsbudget; kein unbeschränktes Kreisen |
| `reply_to` | Objekt oder `null` | Bezug auf `{source_id, boot_id, sequence}` der auslösenden Nachricht |
| `transaction_id` | Text oder `null` | Bezug auf einen mehrstufigen Vorgang, etwa einen Konfigurationswechsel |
| `topology_id`, `config_version` | Text und Ganzzahl | Konfiguration, auf die sich die Nachricht bezieht |
| Typspezifische Felder | definierte Objekte/Listen | Beispielsweise `neighbors`, `measurement_round` oder Fehlerangaben |

Eine Wiederholung derselben Nachricht behält ihre Identität. Eine Antwort bekommt die Identität ihres eigenen Erzeugers und verweist über `reply_to` auf den Auftrag. Ein neuer fachlicher Auftrag erhält eine neue Identität. `transaction_id` allein ersetzt die Identität einzelner Nachrichten nicht.

Beim Weiterleiten bleiben Ursprung, Identität und Messinhalt erhalten; das verbleibende Hopbudget wird reduziert. Vorgeschlagene Regel: Ein Empfänger verarbeitet an ihn adressierte Pakete, wenn das eingegangene Budget mindestens 1 ist. Ein Zwischenknoten leitet nur bei einem Budget größer 1 weiter und zieht vor dem Weitersenden 1 ab. Das genaue Headerlayout kann Hopinformationen später vom unveränderten Ursprungsinhalt trennen.

### 4.3 Welche Nachrichten zum Master gelangen

| Nachricht | Erzeuger/Ziel | Wesentlicher Inhalt | Wann und welche Bedeutung |
|---|---|---|---|
| `NODE_HELLO` | Knoten → M | ID, Startsitzung, Fähigkeiten, unterstützte Protokollversionen, aktive und gespeicherte Rückfallkonfiguration | Nach Start/Neustart, sobald ein Weg besteht; Wiederholung bei Bedarf |
| `NODE_REPORT` | Knoten → M | Aktive Version, Messrunde/-fenster, bestätigte Nachbarn, Messwerte und Zähler, Masterpfadzustand, Rückfallstand | Periodischer Status; je Ursprung separat |
| `CONFIG_READY` | Knoten → M | Vorgang, geprüfte vorbereitete Version, Status oder Fehlergrund | Vollständige Konfiguration empfangen und geprüft; noch nicht aktiviert |
| `CONFIG_RESULT` | Knoten → M | Vorgang, tatsächlich aktive Version, bestätigte Nachbarn und Ergebnis der Masterpfadprüfung | Nach Aktivierungsversuch; Teilerfolg/Fehler explizit |
| `COMMAND_RESULT` | Zielknoten → Auftraggeber | Originalauftrag, Status, angewendete Einstellungen bzw. Fehler | Anwendungsantwort auf eine konkrete Aktion |
| `FALLBACK_EVENT` | Knoten → M | Ursache, vorherige und Rückfallversion, lokaler Ereigniszeitpunkt | Nach Rückfall, erst bei wieder möglicher Zustellung |
| `PONG` | Ziel → Initiator | Bezug auf `PING`, Messrunde und Messziel | Wenn der Master selbst einen Nachbarn oder einen Mehrsprungpfad prüft |

**Berichtsinhalt ist Beobachtung des Ursprungsknotens.** Die Behauptung eines Knotens, den Master erreichen zu können, muss auf einem definierten Prüfverfahren mit ausreichend aktuellem Ergebnis beruhen. Dass M einen Bericht empfängt, belegt zunächst den Hinweg zum Master; eine beidseitige Prüfung braucht eine Antwort.

### 4.4 Welche Nachrichten der Master in das Netz sendet

| Nachricht | Ziel | Wesentlicher Inhalt | Erwartete Reaktion |
|---|---|---|---|
| `CONFIG_PREPARE` | Jeder betroffene Knoten | Vorgang, neue Version, erlaubte Nachbarn, N, Routingtabelle und Konfigurationsrolle | `CONFIG_READY` nach vollständiger Prüfung; sonst begründete Ablehnung |
| `CONFIG_ACTIVATE` | Vorbereitete Knoten | Vorgang und exakt zu aktivierende Version | `CONFIG_RESULT`; erst nach Erprobung der neuen Beziehungen bewerten |
| `MEASUREMENT_CONFIG` | Teilnehmende Knoten | Runde, Fenster, Prüfpaketparameter, Sendeplanung und getrennte Intervalle | `COMMAND_RESULT`, später `NODE_REPORT` |
| `PING` | Direkter Nachbar oder entferntes Ziel | Anfrageidentität, Runde, Kennzeichnung `direct_link`/`master_path` | `PONG` vom bezeichneten Ziel |
| `LINK_REQUEST` / `LINK_CONFIRM` | Direkte vorgesehene Nachbarn | Beide IDs, Version, Bestätigungsbezug | Beidseitige Freigabe und Kapazitätsprüfung; keine globale Netzfreigabe allein durch Funkempfang |
| `PILOT` | Direkte freigegebene Nachbarn | Muster/Seed, rohe Musterbytes, Länge, Sequenz, Konfigurationsbezug | Empfang erfassen; noch keine belastbare Funk-BER |
| `OPERATING_LEASE` | Betroffene Knoten | Konfiguration, Gültigkeitsdauer und Erneuerungsbezug | Nur erforderlich, wenn das noch offene Lease-Rückfallverfahren übernommen wird |

Zusätzliche Vorschläge zur Schließung von Protokolllücken:

| Ergänzung | Zweck und Daten |
|---|---|
| `NODE_SETTINGS` | Sendeleistungsmodus, Sollwert bzw. Zufallsbereich, Änderungsintervall und Seed; Antwort nennt den tatsächlich angewendeten Konfigurationswert. |
| `EVENT_COMMAND` | Reale oder simulierte Aktion mit Ereignis-ID, Ziel, Dauer und Parametern. Ein simulierter Linkausfall wird von der Szenariosteuerung umgesetzt; ein physischer Knoten kann ihn nicht ohne passende Funktion herstellen. |
| `PROBE` | Nummeriertes gerichtetes Prüfpaket für RSSI und Zustellquote; Runde, Messstrom-ID, Paketindex und definierte Nutzdatenlänge. |
| `PROBE_SUMMARY` | Direkt zwischen Messpartnern: Anzahl tatsächlich gesendeter eindeutiger Prüfpakete je Strom/Fenster. Damit ist der Nenner der Zustellquote belegbar. Fehlt diese Zusammenfassung, bleibt dieser Nenner unbekannt. |

Diese Namen sind neu. Die Rollen können später auch durch eine Erweiterung bestehender Nachrichten erfüllt werden. Nachbarprüfungen zwischen zwei entfernten Knoten werden dort abgewickelt; M erhält deren Zusammenfassung, nicht automatisch jedes einzelne `PING`, `PROBE` oder `PILOT`.

### 4.5 Inhalt eines Knotenberichts

| Bereich | Vorgeschlagene Felder | Fachliche Bedeutung |
|---|---|---|
| Identität | Gemeinsamer Nachrichtenkopf | Bericht und Ursprung auch nach Weiterleitung/Neustart eindeutig |
| Konfiguration | `topology_id`, `config_version`, `fallback_topology_id`, `fallback_config_version` | Aktiver Stand und gespeichertes Rückfallziel getrennt |
| Zeitbezug | `measurement_round`, `window_start_uptime_ms`, `window_ms`, `report_uptime_ms` | Lokales Messfenster und Erzeugungszeit innerhalb derselben Startsitzung |
| Eigene Leistung | `tx_power_config_dbm`, `tx_power_mode` | Angewendete Leistungseinstellung, keine extern gemessene abgestrahlte Leistung |
| Pfadzustand | `master_reachability`, Alter der letzten erfolgreichen Prüfung | Beispielsweise `confirmed`, `unreachable` oder `unknown` |
| Beobachtete Nachbarn | `neighbors` | Bestätigte/ausgefallene Kontakte mit separaten Messdaten; leere Liste ist ein gültiger Bericht |
| Spätere Größen | `goodput_bps`, `ber` | In Version 1 ausdrücklich `null` |

Je Nachbareintrag:

| Feld | Einheit/Typ | Auslegung |
|---|---|---|
| `neighbor_id`, `state` | ID, Zustand | Zustand der von diesem Knoten beobachteten Nachbarschaft |
| `rx_rssi_mean_dbm`, `rx_rssi_samples` | dBm, Anzahl | Mittelwert der beim berichtenden Knoten empfangenen Prüfpakete dieses Nachbarn |
| `peer_tx_power_config_dbm` | dBm oder `null` | Leistungseinstellung des Nachbarn während dieses Empfangsfensters, soweit bekannt |
| `rx_planned` | Anzahl | Laut Messplan erwartete Prüfpakete; getrennt von tatsächlich gesendeten Paketen |
| `rx_expected`, `rx_expected_basis` | Anzahl oder `null`, Herkunft | Bestätigte tatsächlich gesendete eindeutige Prüfpakete; beispielsweise aus `PROBE_SUMMARY` |
| `rx_unique`, `rx_duplicates` | Anzahl | Empfangene eindeutige Prüfpakete und zusätzlich empfangene Duplikate |
| `probe_tx_unique` | Anzahl | Eigene tatsächlich gesendete eindeutige Prüfpakete in Gegenrichtung; keine Empfangsbestätigung |
| `rtt_attempts`, `rtt_success`, `rtt_timeouts` | Anzahlen | Eigene vollständige `PING`/`PONG`-Versuche; erfolgreiche und abgelaufene Versuche getrennt |
| `rtt_median_us`, `rtt_p95_us`, `rtt_samples` | µs, Anzahl | Statistik der erfolgreich abgeschlossenen RTT-Versuche; keine Einweglatenz |
| `goodput_bps`, `ber` | Zahl oder `null` | Linkbezogene spätere Größen; in Version 1 `null` |

Zustellquote = `rx_unique / rx_expected`, sofern der Nenner bekannt und größer 0 ist. Bei Nenner 0 oder unbekannt gibt es keinen Prozentwert. Geplante 100 Pakete bei tatsächlich nur 80 Sendungen dürfen nicht als 20 verlorene Pakete gezählt werden. Ein fehlendes Echo beweist ebenfalls keinen Verlust des Hinwegs.

RTT-Statistik und RSSI-Stichproben können unterschiedliche Anzahlen haben, da hier getrennte `PING`- und `PROBE`-Ströme vorgeschlagen werden. Bei abgeschlossenen RTT-Fenstern gilt `rtt_attempts = rtt_success + rtt_timeouts` und `rtt_samples = rtt_success`. Wird ein Fenster abgebrochen, müssen ausstehende/abgebrochene Versuche zusätzlich ausgewiesen werden.

Lokale Laufzeiten verschiedener Knoten bilden keine gemeinsame Uhr. Der Master ergänzt seinen Empfangszeitpunkt. Daraus entsteht ohne Synchronisierung keine exakte Einweglaufzeit oder globale Messzeit. Für die Anzeige sind lokale Messdauer, Zeit zwischen Fensterende und Berichtserzeugung sowie Alter seit Gatewayempfang getrennt nutzbar; unbekannte Transportalter bleiben unbekannt.

### 4.6 Beispiel: Bericht von D über B zum Master

Das folgende Objekt zeigt den **seriellen JSON-Ausgang des Masters**. Im Netz wird der fachliche Bericht als CBOR übertragen; `gateway` entsteht erst am Master. Topologie `T_A` und die Werte sind vorgeschlagene Simulationsbeispiele.

```json
{
  "schema_version": 1,
  "type": "NODE_REPORT",
  "source_id": "D",
  "boot_id": "D-start-7",
  "sequence": 42,
  "destination_id": "M",
  "hop_limit": 7,
  "topology_id": "T_A",
  "config_version": 1,
  "fallback_topology_id": "T_A",
  "fallback_config_version": 1,
  "measurement_round": 18,
  "window_start_uptime_ms": 85000,
  "window_ms": 5000,
  "report_uptime_ms": 90100,
  "tx_power_mode": "fixed",
  "tx_power_config_dbm": 10,
  "master_reachability": "confirmed",
  "master_check_age_ms": 300,
  "neighbors": [
    {
      "neighbor_id": "B",
      "state": "confirmed",
      "peer_tx_power_config_dbm": 14,
      "rx_rssi_mean_dbm": -67,
      "rx_rssi_samples": 96,
      "rx_planned": 100,
      "rx_expected": 100,
      "rx_expected_basis": "sender_summary",
      "rx_unique": 96,
      "rx_duplicates": 2,
      "probe_tx_unique": 100,
      "rtt_attempts": 100,
      "rtt_success": 94,
      "rtt_timeouts": 6,
      "rtt_median_us": 8400,
      "rtt_p95_us": 14300,
      "rtt_samples": 94,
      "goodput_bps": null,
      "ber": null
    }
  ],
  "goodput_bps": null,
  "ber": null,
  "gateway": {
    "master_id": "M",
    "master_boot_id": "M-start-2",
    "received_uptime_ms": 93218,
    "last_hop_id": "B",
    "last_hop_rx_rssi_dbm": -58,
    "ingress": "sim_adapter",
    "data_origin": "simulated",
    "simulation_run_id": "run-001"
  }
}
```

Interpretation: D empfing 96 von 100 tatsächlich von B gesendeten Prüfpaketen, also 96 %. Die 2 Duplikate erhöhen diese Quote nicht. Die RTT ist ein eigener Vorgang `D → B → D`. Die −58 dBm beim Master gehören zu `B → M`; die −67 dBm im Bericht gehören zu `B → D`. Beide RSSI-Werte sind in diesem Beispiel simuliert. Aus den beiden lokalen Uptime-Werten von D und M darf keine Transportdauer durch Subtraktion berechnet werden.

### 4.7 Konfiguration, Bestätigungen und Fehler

Der Backendauftrag enthält eine vollständige Topologie. Der Master verteilt pro Ziel die erlaubten Nachbarn, N, lokale Weiterleitungstabelle, Versionskennung und Rollenangabe. Eine Routingzeile ordnet `destination_id` einen `next_hop_id` zu. Der nächste Hop muss in der betreffenden Konfiguration ein erlaubter Nachbar sein. Für Befehle vom Master sind auch Routen zu entfernten Knoten erforderlich; ein Eintrag nur für das Ziel M reicht nicht.

Ein beispielhafter Inhalt von `CONFIG_PREPARE` für D in `T_A` lautet: `allowed_neighbors = ["B"]`, `max_neighbors = 2`, `routes = [{"destination_id":"M","next_hop_id":"B"}]`. Weitere Ziele benötigen weitere Einträge, falls sie adressiert werden sollen. Das feste Rückfallziel muss unabhängig von der laufenden Zielkonfiguration gespeichert bleiben.

```mermaid
sequenceDiagram
    participant B as Backend
    participant M as Master
    participant R as Zwischenknoten
    participant D as Zielknoten
    B->>M: CONFIG_PREPARE (Vorgang, neue Version)
    M->>R: Knotenkonfiguration für D
    R->>D: Weiterleitung mit Ursprung M
    D-->>R: CONFIG_READY oder Ablehnung
    R-->>M: Antwort von D weiterleiten
    M-->>B: Fortschritt mit Ursprung und Vorgang
    Note over B,D: Aktivierung erst nach vollständiger Bereitschaft aller erforderlichen Knoten
    M->>R: CONFIG_ACTIVATE
    R->>D: Weiterleitung
    D-->>M: CONFIG_RESULT über tatsächlich verfügbaren Pfad
    M-->>B: Ergebnis bzw. fehlende Bestätigung
```

Die Zeichnung beschreibt einen erfolgreichen Teilablauf, keine Garantie gleichzeitiger Aktivierung. Der genaue Wechsel mit alter/neuer Nachbarschaft, N-Grenze und Rückfallfristen ist noch offen. Gerade während des Umbaus können Antworten ausbleiben. Der Simulator muss diesen Zwischenzustand zulassen und darf Empfang oder Aktivierung nicht pauschal bestätigen.

Vorgeschlagene Fehlergründe: `UNSUPPORTED_VERSION`, `INVALID_CONFIG`, `NEIGHBOR_LIMIT`, `NO_ROUTE`, `PREPARE_TIMEOUT`, `ACTIVATION_TIMEOUT`, `REASSEMBLY_TIMEOUT`, `BUSY`. Eine Antwort enthält den ursprünglichen Bezug und einen maschinenlesbaren Grund. Falls der Antwortweg fehlt, erkennt der Auftraggeber zunächst nur den Timeout; er kennt dadurch noch nicht die konkrete Fehlerursache.

### 4.8 Funkrahmen, Fragmentierung und Gatewayverarbeitung

CBOR unterstützt unter anderem Maps, Ganzzahlen, Listen und Bytefolgen. Für Pilotdaten eignen sich Bytefolgen; im JSON-Diagnoseformat wäre dafür beispielsweise eine explizit als Base64 gekennzeichnete Darstellung nötig. Für normale Berichte sollten Typen und Werte auf beiden Seiten identisch definiert bleiben. Grundlage: [RFC 8949](https://www.rfc-editor.org/rfc/rfc8949.html).

Für einen möglichen ESP-NOW-Transport nennt Espressif je nach Version 250 bzw. 1470 Byte maximale Anwendungsdaten pro Übertragung. Die verwendete Hardware-/Firmwarekombination muss die konkrete Grenze unterstützen. Ein MAC-Sendeerfolg bestätigt keinen Empfang in der Zielanwendung. Siehe [ESP-NOW-Dokumentation: Frameformat und Senden](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/network/esp_now.html).

Vorschlag für die erste transportnahe Simulation: konfigurierbare Grenze, zunächst konservativ 250 Byte **einschließlich des eigenen Datagrammheaders**. Die Bytezahl wird am tatsächlich CBOR-kodierten Paket geprüft. Das große JSON-Beispiel oben passt nicht automatisch in ein einzelnes Funkpaket.

Größere logische Nachrichten brauchen ein Fragmentprotokoll oder einzeln auswertbare Teilberichte. Für den Fragmentvorschlag sind erforderlich:

| Information/Regel | Zweck |
|---|---|
| Nachrichtenidentität, Ziel, Fragmentindex und Fragmentanzahl | Fragmente dem richtigen Ursprung und Gesamtbericht zuordnen |
| Gesamtlänge und vereinbarte Maximalgröße | Pufferbedarf begrenzen; Überlängen vorab ablehnen |
| Hopbudget und nächster Hop | Weiterleitung auch fragmentierter Nachrichten begrenzen |
| Reassemblierungsfrist und begrenzte Zahl paralleler Nachrichten | Unvollständige Berichte können Speicher nicht unbegrenzt belegen. |
| Fragmentduplikate und unterschiedliche Empfangsreihenfolge | Wiederholungen erkennen; korrekt zusammensetzen |
| Prüfung nach vollständiger Zusammensetzung | Keine halben Nachbarlisten als vollständigen Bericht ausgeben |

Für den ersten Entwurf bietet sich Endpunkt-Reassemblierung an: Zwischenknoten leiten begrenzte Fragmente weiter, das Endziel setzt sie zusammen. Routinginformationen müssen dann im Datagrammheader zugänglich sein. Dieser Header und die Kodierung seiner Felder sind noch gesondert festzulegen. Die maximale Zahl erlaubter Fragmente ergibt sich erst aus Headergröße und zulässiger Gesamtgröße.

Der Master verarbeitet anschließend: empfangen → Größe/Header prüfen → Fragmente und Duplikate behandeln → CBOR dekodieren → Nachrichtenschema prüfen → Ursprung und Ziel prüfen → Gatewaymetadaten ergänzen → seriell weitergeben. Nachrichten an andere Ziele werden über den Router behandelt. Sender-/Empfangsadapter sollen begrenzte Warteschlangen besitzen; bei Überlast sind Abwürfe/Zähler sichtbar statt stillschweigend unbegrenzter Pufferung.

## 5. Wo die Netzsimulation angeschlossen wird

### 5.1 Empfohlene Grenze

**Empfehlung: Das übrige Netz unmittelbar unter dem Nachrichtenprotokoll des Masters ersetzen.** Ein Adapter liefert dem Master empfangene CBOR-Datagramme und Empfangskontext; Sendungen des Masters gehen an denselben Adapter zurück. Dadurch verarbeitet der Master weiterhin Berichte, Befehle, Antworten, Versionen und Fehler mit seinem regulären Protokoll.

Nur vorgefertigte JSON-Berichte direkt ins Backend einzuspeisen würde die Backend-/Frontend-Darstellung testen. Die Netzseite des Masters würde dabei nicht geprüft. Ein Generator von Tabellen ohne Rückkanal reicht außerdem nicht, um einen Topologiewechsel zu erproben.

| Variante | Aufbau | Was damit geprüft wird | Grenze |
|---|---|---|---|
| Software-Master auf dem PC | Simulator ↔ virtueller Datagrammadapter ↔ Masterlogik | Protokoll, Routing, Dekodierung, Zeitouts, Zustandswechsel; später Fragmentierung | Keine echte Funkhardware oder ESP32-Ressourcen |
| Echter ESP32-Master mit Testeingang | PC-Simulator ↔ zusätzlicher USB/UART-Testkanal ↔ virtueller Netzadapter im Master | Reale Masterfirmware einschließlich CBOR- und Ressourcenverarbeitung | Testeingang und dessen Rahmung müssen implementiert werden; keine reale Funkstrecke |
| Echter ESP32-Master mit Funk-Testgegenstelle | PC-Simulator ↔ zusätzliche ESP32-Gegenstelle ↔ Funk ↔ Master | Zusätzlich echter Empfangs-/Sendepfad auf dem letzten Hop | Eine Funkgegenstelle repräsentiert zunächst nur einen physischen Nachbarn. |

Bei einem echten Master bleibt die reguläre Backend-Verbindung erhalten. Ein Testeingang benötigt einen zusätzlichen Kanal oder eine explizite Multiplex-Rahmung; zwei unabhängige PC-Prozesse können nicht einfach denselben COM-Port als getrennte Leitungen verwenden. Für einen separaten Testkanal wäre JSON pro Zeile mit `payload_b64` für die CBOR-Bytes eine mögliche äußere Rahmung. Das wäre ausschließlich ein Testtransport, kein Ersatz des CBOR-Netzprotokolls.

Ein einzelner Funk-Testknoten kann Berichte verschiedener entfernter Ursprünge weiterleiten. Seine reale MAC-Adresse und sein gemessener RSSI machen daraus aber keine mehreren physischen Nachbarn des Masters. Für mehrere reale Nachbarn sind entsprechend mehrere Funkgegenstellen oder der virtuelle Empfangsadapter nötig. Falls der Testknoten reale Funkübertragung verwendet, sind der gemessene letzte Hop und simulierte entfernte Links getrennt als gemischte Herkunft auszuweisen.

### 5.2 Vertrag des virtuellen Netzadapters

Vorgeschlagene interne Schnittstelle, unabhängig von Programmiersprache:

| Übergabe | Daten |
|---|---|
| Master → Adapter: senden | `tx_id`, direkter Empfänger/Next Hop, tatsächliche CBOR-Datagrammbytes, Sendeoptionen |
| Adapter → Master: Sendeabschluss | `tx_id`, MAC-/Transportsendestatus; kein vorgetäuschtes Anwendungsergebnis |
| Adapter → Master: empfangen | Unveränderte CBOR-Datagrammbytes, letzter direkter Sender, zugehörige MAC/virtuelle Adresse, RSSI dieses Hops, lokaler Empfangszeitpunkt, Herkunft |
| Master ↔ Adapter: Fähigkeiten | Datagrammgrenze, Adressierung, Kanalmodell, aktivierter Testmodus |

Masterzeit und Simulatorzeit müssen zusammenpassen. Bei einem physischen Master läuft die Simulation in Echtzeit; künstlich beschleunigte Szenarien würden seine echten Zeitouts verfälschen. Ein Software-Master kann eine injizierte monotone Testuhr mit dem Simulator teilen. Empfangszeiten am Master stammen von dieser Masteruhr, nicht aus der Uptime des entfernten Ursprungsknotens.

Die Simulatorsteuerung kennt zusätzlich den vollständigen tatsächlichen Simulationszustand. Dieser Zustand dient als Referenz für die Auswertung und wird dem Master nicht als privilegierte vollständige Netzkenntnis zugespielt.

## 6. Wie realistische Daten entstehen

### 6.1 Protokolltreue vor Zahlenkosmetik

Der Simulator führt pro Knoten eine eigene Identität, Startsitzung, aktive/vorbereitete Konfiguration, Rückfallkonfiguration, Nachbarschaften, Routingtabelle, Messzähler und Timer. Ein Knoten erzeugt einen Bericht nur aus seinem lokalen Zustand. Der Bericht erreicht M ausschließlich über einen vorhandenen Weg mit erfolgreichen Übertragungen. Ein isolierter Knoten kann intern weiter messen, liefert jedoch keinen aktuellen Bericht beim Master ab.

Pro gerichteter Verbindung werden Empfangspegel, Verzögerung, Ausfall-/Verlustzustand und Warteschlange modelliert. `B → D` und `D → B` dürfen sich unterscheiden. Bei einem Sendeleistungswechsel verändert sich zunächst die vom Sender ausgehende Richtung. Für die erste Version bleibt die Einstellung während eines Messfensters konstant; ein Wechsel startet ein neues eindeutig zugeordnetes Fenster.

Paketereignisse erzeugen die Messwerte: geplante Sendung → tatsächliche Sendung → möglicher Empfang → mögliche Antwort → Zähler und Statistik. Die Zustellquote wird aus diesen Zählern berechnet, die RTT aus den abgeschlossenen Anfrage-/Antwortvorgängen. Eine Tabelle unabhängig voneinander zufällig ausgewürfelter RSSI-, RTT- und Prozentwerte wäre nicht konsistent.

### 6.2 Vorgeschlagene Startparameter

Die Zahlen sind **synthetische Startwerte eines vereinfachten Modells**, keine gemessenen ESP32-Kennlinien oder garantierten Hardwarewerte. Nach ersten Hardwaremessungen sind sie zu kalibrieren.

| Parameter | Startvorschlag | Zweck |
|---|---|---|
| Knotenzahl | M plus A, B, C und D | Direkte und entfernte Knoten bei übersichtlichem Testnetz |
| N | 2, im Test auch für M | Beide folgenden Testtopologien halten diese Grenze im stabilen Zustand ein. |
| Messfenster | 5 s | Auswertbare Zeiträume mit erkennbaren Veränderungen |
| Probes je Richtung/Fenster | 100, zeitlich verteilt | Zählerbasierte gerichtete Zustellquote; gemeinsame Kanalbelegung berücksichtigen |
| RTT-Prüfungen | Separater konfigurierbarer Strom | Anzahl, Größe und Timeout müssen im Messplan sichtbar sein. |
| RSSI-Profile | Beispielsweise −50, −67 und −82 dBm Mittelpegel | Unterschiedliche synthetische Empfangslagen ohne behauptete universelle Grenzwerte |
| RSSI-Verlauf | Langsam veränderlicher Linkzustand plus kleine paketweise Streuung | Zeitliche Korrelation; keine völlig unabhängigen Sprünge je Bericht |
| Laufzeitmodell | Positive Sende-/Warte-/Verarbeitungsdauer je Hop | RTT enthält beide Richtungen und Antwortverarbeitung. |
| Verlustmodell | Konfigurierbares Normal-/Schlecht-Zustandsmodell mit längeren Verlustphasen | Zusammenhängende Störungen und asymmetrische Links |
| Berichtsperiode | Ein Bericht nach jedem Fenster; versetzte Sendezeiten | Kein unrealistischer gleichzeitiger Netzschwall |
| Pilotintervall | 1 s als optionaler Beispielwert | Eigener Parameter; keine automatische Änderung der Lebenszeichenfrist |
| Seed und Ereignisplan | Im Laufprotokoll gespeichert | Reproduzierbare Versuche |

Eine kalibrierbare Kennlinie kann RSSI, Paketgröße und Störzustand auf eine Empfangswahrscheinlichkeit abbilden. Für den ersten Entwurf genügen benannte synthetische Linkprofile mit dokumentierter Verlustwahrscheinlichkeit. RSSI allein bestimmt Paketverluste nicht eindeutig. Ein expliziter Linkausfall setzt den betreffenden Übertragungsweg auf nicht verfügbar, statt nur einen beliebigen schlechten RSSI-Wert zu erzeugen.

Verzögerungen werden pro Übertragung und gegebenenfalls Warteschlange erzeugt. Ein Mehrsprungpfad verursacht zusätzliche Übertragungsereignisse; der Bericht darf nicht ohne diese Umwege direkt zum Master teleportiert werden. Funkwiederholungen, Anwendungswiederholungen und Duplikate werden separat behandelt. Ein abgebrochener Messzyklus darf keinen vollständigen Stichprobenumfang behaupten.

Für vergleichbare Simulationen sollten Seed, Modellversion, Ausgangskonfiguration und Ereignisse gespeichert werden. Gleicher Seed allein garantiert bei wechselnder Ereignisreihenfolge noch keine identischen Ergebnisse. Eine deterministische Ereignisreihenfolge und bei Bedarf eigene Zufallsströme je Link erleichtern den Vergleich.

### 6.3 Zwei vorgeschlagene vollständige Testtopologien

Diese Kanten sind Testvorschläge, keine bereits vereinbarte Hardwaretopologie. Alle Kanten sind beidseitig freigegeben; ihre Messwerte bleiben gerichtet.

| Topologie | Kanten | Wege von entfernten Knoten zum Master |
|---|---|---|
| `T_A`: Start- und festes Rückfallnetz | M–A, M–B, A–C, B–D | C → A → M; D → B → M |
| `T_B`: alternatives Betriebsnetz | M–A, A–B, B–C, C–D | B → A → M; C → B → A → M; D → C → B → A → M |

Beide enthalten sämtliche fünf Knoten und bleiben im stabilen Zustand bei höchstens zwei Partnern je Knoten. Die statischen Routen in Gegenrichtung folgen im Beispiel den umgekehrten Wegen. Der Master braucht in `T_A` beispielsweise für D den Next Hop B, in `T_B` den Next Hop A. Ein Backend kann die Routingtabellen aus diesen festen Testdefinitionen vorbereiten; ein Topologieoptimierer ist dafür noch nicht erforderlich.

Während des Wechsels können alte und neue Partner zusammen N überschreiten oder Steuerwege verloren gehen. Der Simulator muss eine explizite gewählte Übergangsregel anwenden. Die stabile Gültigkeit beider Topologien löst das Übergangsproblem nicht. Die Rückfalltopologie bleibt in Version 1 `T_A`, auch nach erfolgreichem Wechsel auf `T_B`.

### 6.4 Szenarien und erwartete Beobachtung beim Master

| Szenario | Simuliertes Verhalten | Erwartete sichtbare Folge |
|---|---|---|
| Normalbetrieb | Alle vorgesehenen Knoten senden über ihre Pfade. | Berichte von A–D mit korrektem Ursprung, Fenster, Version und letztem Hop |
| Einzelner Paketverlust | Eine konkrete Übertragung fällt aus. | Zähler/RTT-Timeout verändern sich; kein sofortiger kompletter Topologierückfall |
| Asymmetrische Verschlechterung | Nur B → D wird schlechter. | Empfangswerte von D für B verändern sich; Gegenrichtung wird getrennt beobachtet. |
| Dauerhafter Ausfall B–D | In `T_A` wird D isoliert. | Keine frischen Berichte von D; B meldet den lokal erkannten Kontaktverlust. M kennt Ds Innenzustand zunächst nicht. |
| Wiederkehr des Links | Freigegebener Kontakt wird wieder möglich. | Neue Bestätigung, danach wieder aktuelle Berichte; alte Fenster nicht als neu ausgeben |
| Neustart D | Neue Startsitzung, neue Sequenzfolge, definierter Wiederanlauf | `NODE_HELLO` und Berichte mit neuer `boot_id`; alte verspätete Berichte bleiben der alten Sitzung zugeordnet. |
| Erfolgreicher Topologiewechsel | Vorbereiten, bestätigen, nach gewählter Regel aktivieren, prüfen | Getrennte Bereitschaft und tatsächlicher Erfolg; beobachtete Topologie folgt dem Ablauf. |
| Fehlendes `CONFIG_READY` | Ein Ziel erhält/prüft die neue Konfiguration nicht rechtzeitig. | Timeout; keine behauptete Bereitschaft aller Knoten |
| Teilweise Aktivierung | Aktivierungsnachricht oder Rückweg fällt aus. | Unvollständige Ergebnisse, keine globale Erfolgsmeldung; definierter Rückfallablauf nötig |
| Rückfall | Gewählter lokaler Auslöser greift. | Gespeichertes `T_A` wird geladen; Ereignis erst bei erreichbarem Master zugestellt. Physischer Link bleibt ggf. defekt. |
| Vertauschte/duplizierte Nachrichten | Verzögerung und Wiederholung | Ein Bericht/Command wirkt nicht mehrfach; ältere Versionen ersetzen keine neueren. |
| Fehlendes Fragment | Ein Teil eines Berichts geht verloren. | Kein scheinbar vollständiger Bericht; Reassemblierungsfrist und Fehlerzähler |
| Backend vorübergehend getrennt | Master und Netz laufen weiter. | Begrenzte Puffer, sichtbare Abwürfe; Wiederanlauf mit aktuellen Zuständen statt unbegrenztem Nachliefern |

Bei Simulation der Masterfunktionen selbst darf der Simulator keine passende Antwort erfinden: Auf ein an einen virtuellen Knoten gerichtetes `PING` antwortet dieser virtuelle Zielknoten. Auf ein an den realen Master gerichtetes `PING` muss die Masterlogik selbst reagieren. Gleiches gilt für dessen Nachbarschaftsbestätigungen und eigenen Messbericht.

### 6.5 Nicht verfügbare Größen und Herkunft

`goodput_bps` und `ber` bleiben in der ersten Version `null`. Eine synthetische Paketverlustquote darf nicht als Funk-BER erscheinen. Ein späteres Bitfehlermodell gehört in ein ausdrücklich als Simulation gekennzeichnetes zusätzliches Ergebnis mit definierter Empfangsebene.

Die Gatewaymetadaten und der Laufkontext kennzeichnen simulierte Nutzdaten. Bei gemischtem Aufbau wird die Herkunft je Messbereich getrennt: Ein real gemessener letzter Hop kann neben synthetischen Messwerten entfernter Knoten stehen. Simulierte Empfangsmetadaten dürfen dann nicht unter einem Namen erscheinen, der eine reale Funkmessung behauptet.

## 7. Vorschlag für den nächsten Implementierungsschritt

1. Masterausführung festlegen: PC-Software oder echter ESP32. Davon hängt nur der konkrete Transportadapter ab; das logische Datenmodell bleibt gemeinsam.
2. Ein kleines verbindliches Nachrichtenprofil festschreiben: `NODE_HELLO`, `NODE_REPORT`, `MEASUREMENT_CONFIG`, `PING`/`PONG`, Konfigurationsvorgang und Antworten. Pflichtfelder, Typen, Grenzen, Versionen und Fehler kodieren; benötigte direkte Messnachrichten ergänzen.
3. Einen bidirektionalen virtuellen Datagrammadapter bauen und für dasselbe Profil JSON-/CBOR-Abbildung prüfen. Bei Hardwareanbindung die zusätzlichen Testkanäle festlegen.
4. `T_A` mit eigenen Zuständen und Timern für A–D simulieren. Zuerst Start, direkte/mehrsprungige Berichte und ein Linkausfall; danach Einstellungen, Wiederverbindung und Neustart.
5. `T_B` und den Konfigurationswechsel ergänzen, sobald Aktivierungsregel, N während des Übergangs und Rückfallauslöser/-fristen entschieden sind. Ausstehende Entscheidungen werden als Szenarioparameter dokumentiert.
6. Transportnahe Fehler ergänzen: Größenbegrenzung, Fragmentierung, Duplikate, Reihenfolge und Überlast. Eine frühe reine Simulation vollständiger Nachrichten ist als vereinfachter Modus zu kennzeichnen und deckt diese Fehler noch nicht ab.

Überprüfbare Ziele für den Simulator: Der Master sieht D als Ursprung und B als letzten Hop in `T_A`; D verschwindet bei einer Netztrennung aus den frischen Berichten; Zähler und Prozentwerte bleiben konsistent; Neustarts erhalten neue Identitäten; Konfigurationsbereitschaft wird von Aktivierung getrennt; Nachrichten erreichen ihr Ziel ausschließlich über simulierte gültige Wege. Mit identischem Laufkontext muss derselbe Ablauf wiederholbar sein.

## 8. Offene Festlegungen vor einer verbindlichen Implementierung

| Entscheidung | Warum sie benötigt wird |
|---|---|
| PC-Master oder echte Hardware, verfügbare Anschlüsse | Adapter und Echtzeitverhalten |
| Funkverfahren, IDF-/Hardwareversion, Nutzdatengrenze | Reales Datagrammformat und Fragmentierung |
| IDs/MAC-Zuordnung, Feldbreiten, CBOR-Schlüssel, Sequenzüberlauf | Bytegenaues, interoperables Protokoll |
| Globale/individuelle N-Grenze und Behandlung des Masters | Konfigurationsvalidierung |
| Aktivierungs- und Übergangsregel | Erreichbare Steuerwege und N bei Topologiewechsel |
| Rückfallauslöser, lokale Fristen und eventuelle Betriebsfreigaben | Verhalten auch abgetrennter Knoten |
| Paketgrößen, Anzahl, Intervalle, Fristen und Statistik | Vergleichbare Messwerte |
| Serielle Geschwindigkeit, Zeilenlänge und Warteschlangen | Verlässliche Übertragung unter Last |
| Endgültige HTTP-/WebSocket-API | Anschluss des Frontends |

Die noch offenen Hardwareentscheidungen verhindern nicht, das gemeinsame Datenmodell und reproduzierbare Testszenarien auszuarbeiten.

## 9. Grundlagen

- Projektanforderungen und bisherige Festlegungen: [NETZKONZEPT.md](NETZKONZEPT.md).
- JSON-Typen und UTF-8-Übertragung: [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html). Die Zeilenrahmung ist eine eigene Protokollvereinbarung.
- Binärdarstellung einschließlich Bytefolgen und JSON-Abbildung: [RFC 8949](https://www.rfc-editor.org/rfc/rfc8949.html).
- Möglicher Funktransport, Paketgrößen und Unterschied von MAC- und Anwendungsbestätigung: [Espressif ESP-NOW Programming Guide](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/network/esp_now.html). Die zum später verwendeten IDF-Stand passende Dokumentation ist maßgeblich.
