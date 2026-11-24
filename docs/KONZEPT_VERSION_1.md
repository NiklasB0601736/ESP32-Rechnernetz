# Version 1: vollständig simuliertes ESP32-Netz

Stand: **24.11.2026**. Grundlage: [Netzkonzept](NETZKONZEPT.md) und [Schnittstellen und Netzsimulation](SCHNITTSTELLEN_UND_NETZSIMULATION.md). Diese Datei konkretisiert die erste ausführbare Version. Ihre engeren Vorgaben gelten für V1; spätere Hardware- und Optimierungsziele bleiben im Grundkonzept bestehen.

## 1. Verbindlicher Umfang

- **Zehn Netzknoten K1–K10 und zusätzlich ein Software-Master M0:** insgesamt elf simulierte Geräte, keine ESP32-Hardware erforderlich.
- **Zwei feste vollständige Topologien A und B**, im Frontend auswählbar. In jeder Sollkonfiguration hat jedes Gerät einschließlich Master **zwei bis drei direkte Nachbarn**.
- Der gesamte Verkehr des beschriebenen Anwendungsprotokolls wird als einzelne virtuelle Datagramme ausgeführt: Nutzdaten, Weiterleitungen, Bestätigungen, Wiederholungen, Messaufträge, Pilotsequenzen, Berichte und Konfigurationswechsel.
- Die Linkgrößen hängen von den **fest gespeicherten virtuellen Abständen der Topologie** ab. Das Modell schwankt geringfügig; Zufallszahlen stammen aus einem einstellbaren Seed.
- Das Frontend zeigt vom Backend gelieferte Zustände und Messergebnisse. Es erzeugt keine eigenen Zufallsmetriken und entscheidet nicht selbst über die Netzstruktur.
- Rückfallziel ist unverändert die **fest gespeicherte Topologie A**. Eine automatische Wahl der besten Rückfalltopologie und ein Mehrkriterienoptimierer folgen später.

**Implementierungsentscheidungen für V1:** Python-Standardbibliothek für Backend und Simulator, HTTP/JSON zum Browser, ein gemeinsamer Prozess mit getrennten Modulen und einer virtuellen Simulationsuhr. Diese Entscheidungen konkretisieren den bislang offenen PC-Transport. Der spätere serielle Hardwareadapter ist nicht erforderlich, um diese Version auszuführen.

## 2. Komponenten und Ordner

```text
Rechnernetze/
  frontend/                    Aktuelle V1-Oberfläche, CSS, Diagramme
  backend/                     HTTP-API, Befehlsvalidierung, Simulationsuhr
  simulated_network/           Software-Master, Netzknoten und Datagrammverkehr
    engine.py                  Ereignisbasierte Simulation
    codec.py                   Begrenztes CBOR-Profil
    topology.py                Prüfung und Vorgabe der Wege
    topologies/
      topology_a.json          Erste vollständige Solltopologie / Rückfallziel
      topology_b.json          Zweite vollständige Solltopologie
  docs/                        Grundkonzept und diese V1-Spezifikation
  tests/                       Modell-, API- und Browserprüfungen
```

```mermaid
flowchart LR
    F[Frontend] <-->|HTTP / JSON| B[Backend]
    B <-->|PC-Adapter / JSON-Inhalte| M[Software-Master M0]
    M <-->|Virtuelle CBOR-Datagramme| N[10 simulierte Netzknoten]
    N <-->|Weiterleitung über zugewiesene Partner| N
```

Backend und Software-Master laufen zunächst im selben Prozess. Die Module trennen ihre Zuständigkeiten. Am Gateway werden Ursprungsnachrichten tatsächlich als JSON-Zeilen kodiert und dekodiert; Bytezahlen und letzter Hop bleiben nachvollziehbar. Es gibt keinen echten COM-Port und keine reale Funkübertragung. Der Browser ruft regelmäßig einen vollständigen Zustand ab; der Anzeigewechsel eines Tabs verändert die Simulation nicht.

Der ältere Prototyp unter `docs/frontend/` bleibt als Entwicklungsstand erhalten. Die ausführbare V1-Oberfläche liegt jetzt unter `frontend/` und wird durch das Backend ausgeliefert.

## 3. Zwei vollständige Topologien

Die vollständigen Nachbarschaftslisten entstehen aus den versionierten JSON-Dateien. Beide Netze sind zusammenhängende Ringe mit jeweils vier zusätzlichen Querverbindungen. Diese Schleifen sind erforderlich: Ein Baum mit mehreren Knoten hätte Endknoten mit nur einem direkten Nachbarn und würde die neue Mindestzahl zwei verletzen.

| Eigenschaft | Topologie A | Topologie B |
|---|---|---|
| Geräte | M0, K1–K10 | M0, K1–K10 |
| Ringreihenfolge | 0–1–2–3–4–5–6–7–8–9–10–0 | 0–2–4–6–8–10–1–3–5–7–9–0 |
| Zusätzliche Kanten | 0–5, 1–6, 2–8, 3–9 | 0–6, 2–10, 4–1, 8–5 |
| Grad pro Gerät | 2 oder 3 | 2 oder 3 |
| Ungerichtete Kanten | 15 | 15 |
| Rolle | Start- und Rückfalltopologie | Vergleichstopologie |

Jede Kante enthält eine virtuelle Entfernung in Metern. Diese entspricht dem euklidischen Abstand ihrer gespeicherten Knotenkoordinaten. Die Positionen sind Modellkoordinaten, keine vermessene Hardwareumgebung und keine garantierte Umrechnung von Sendeleistung in reale Entfernung.

**Routing in V1:** Pro Topologie wird für jedes Gerät eine feste Tabelle kürzester Hopwege über Breitensuche vorgegeben; Gleichstände werden über die sortierte Knoten-ID aufgelöst. Ein Einzelausfall erfindet keine neue Route. Wiederkehrende freigegebene Kontakte können den vorhandenen Weg wieder nutzbar machen. Automatische Topologieoptimierung und Dijkstra nach variablen Metriken gehören zur späteren Version.

Die Gradbedingung beschreibt die Sollkonfiguration. Bei abgeschalteten Geräten oder blockierten Links kann die Zahl tatsächlich nutzbarer Nachbarn vorübergehend kleiner sein. Die Ansicht unterscheidet diese Fälle von einer ungültigen Solltopologie.

## 4. Verkehr als einzelne Datagramme

Jeder Knoten hat einen eigenen Onlinezustand, eine Startsitzung, Sendeleistung, Warteschlange und lokale Messwerte. Der Simulator verarbeitet zeitlich geordnete Ereignisse für Senden, Empfang, Antworten und Fristen.

### Nutzdaten und Weiterleitung

- Standardlast: **5 Anwendungspakete/s je Netzknoten**, jeweils **256 Nutzdatenbytes**. Im Frontend sind 1, 5, 10, 20 oder 40 Pakete/s einstellbar.
- Jeder Ursprung erzeugt identifizierbare Daten. Das Paket läuft über seinen zugewiesenen Pfad bis M0. Ein Zwischenknoten sendet es tatsächlich über den nächsten simulierten Hop weiter.
- Eine logische Nachricht wird in CBOR kodiert und bei Bedarf fragmentiert. Das V1-Profil begrenzt ein virtuelles Funkdatagramm auf **250 Byte**, einschließlich des Simulationskopfs. Teilstücke enthalten Nachrichtenidentität, Ursprung, Ziel, Version, Teilnummer, Gesamtzahl und ein unabhängiges Hoplimit.
- Referenznutzdaten werden auch an Zwischenstationen zusammengesetzt, damit der empfangene Ursprungsstrom pro Station gezählt werden kann. Die normale Weiterleitung bleibt fragmentweise. Unvollständige Zusammenstellungen verfallen nach fünf Sekunden.
- Ein bereits empfangenes Fragment erzeugt eine weitere Bestätigung, aber keine doppelte Weiterleitung oder zusätzliche Nutzdatenzählung. Duplikatmerker bleiben acht Sekunden erhalten.
- Das Hoplimit ist 16 und wird pro Weiterleitung reduziert. Es ist unabhängig von der direkten Nachbarzahl.

### Linkbestätigung und Wiederholung

- Reguläre Daten- und Kontrollfragmente erhalten ein eigenes **Hop-ACK** in Gegenrichtung; ACK-Datagramme werden nicht erneut bestätigt.
- Nach 120 ms ohne ACK folgen höchstens zwei Wiederholungen. Ein erfolgreiches Hop-ACK bestätigt nicht automatisch die Ende-zu-Ende-Zustellung.
- Offlinezustand, blockierte Kanten, fehlender erlaubter Hop, veraltete Konfigurationsversion, Bitfehler oder eine volle Warteschlange können den Transport scheitern lassen.
- Warteschlangen sind auf 64 vorgemerkte Sendeframes je Gerät begrenzt. Ein verworfenes Paket zählt als Verlust bzw. Fehler und nicht als erfolgreich empfangene Nutzlast.

### Weitere Nachrichten

| Familie | Tatsächliche Funktion im Simulator |
|---|---|
| `NODE_HELLO` | Start bzw. neue Startsitzung melden; der Master übermittelt die aktuellen Last-/Messparameter. |
| `PING` / `PONG` | Direkte Nachbar-RTT und zusätzlich Ende-zu-Ende-RTT zum Master bestimmen. |
| `NODE_REPORT` | Lokale Linkmesswerte über die bekannten Wege an M0 liefern. Ein nicht angekommener Bericht aktualisiert die Backendansicht nicht. |
| `TRAFFIC_CONFIG`, `MEASUREMENT_CONFIG`, `NODE_CONFIG` | Last, Pilotintervall und Knoteneinstellungen über M0 und das Netz übertragen. |
| `COMMAND_RESULT` | Empfangene Einstellungen nach Anwendung bestätigen. API-Annahme und Wirksamkeit sind unterschiedliche Zeitpunkte. |
| `CONFIG_PREPARE`, `CONFIG_READY` | Neue Konfiguration auf den alten Wegen verteilen und Bereitschaft sammeln. |
| `CONFIG_ACTIVATE`, `CONFIG_SCHEDULED`, `CONFIG_RESULT` | Aktivierung zustellen, den gemeinsamen virtuellen Wechsel vorbereiten und den tatsächlich aktivierten Stand auf neuen Wegen bestätigen. |
| `LINK_REQUEST`, `LINK_CONFIRM` | Direkte Kontaktaufnahme nach dem Konfigurationswechsel simulieren. |
| `PILOT` | Bekannte Bytefolge über jeden gerichteten direkten Link senden; keine Hop-ACKs für diese Messpakete. |
| `FALLBACK_EVENT` | Statischen Rückfall mit Grund melden, soweit der Rückweg funktioniert. |

Physische Ereignisse wie Abschalten eines Geräts oder Unterbrechen einer Verbindung werden als externe Szenarioeingriffe ausgeführt. Diese Eingriffe brauchen keinen bereits funktionierenden Netzpfad. Sendeleistungs- und Lastbefehle werden dagegen als Netzverkehr zugestellt.

## 5. Abstand, Kanal und Messgrößen

**Ausdrückliche V1-Modellparameter:** Die folgenden Formeln sind ein einfaches, nachvollziehbares Abstandsmodell und keine Kalibrierung eines ESP32-Funkkanals. Sie können in späteren Versuchen ersetzt werden.

| Größe | Modell bzw. Erfassung |
|---|---|
| **RX-RSSI** | `−38 − 20·log10(max(d,1)/5) + (TX−15)` dBm, d in virtuellen Metern. Pro Empfang zusätzlich gleichverteilte kleine Schwankung, standardmäßig ±1 dB, im Frontend 0–2 dB. Richtungen werden getrennt erfasst. |
| **Übertragungsdauer** | Tatsächliche kodierte Bytezahl / verfügbare Modellkapazität plus 0,2 ms Verarbeitung. Gewöhnliche Geräte haben einen halbduplex reservierten Übertragungsslot mit 1 Mbit/s; M0 besitzt zwei virtuelle Slots für höhere aggregierte Kapazität. Ein einzelner Hop bleibt vom schwächeren Partner begrenzt. |
| **Hopverzögerung** | `2 ms + 0,12 ms·d`, mit ±4 % Variation; Warteschlangen- und Serialisierungszeiten kommen hinzu. |
| **RTT** | Zeit zwischen versendeter Anfrage und zugehöriger Antwort im Ereignismodell. Direkte Link-RTT und RTT zum Master werden getrennt gespeichert. Längere Wege enthalten mehr Hops; Last kann zusätzliche Wartezeit verursachen. |
| **Zustellquote** | Eindeutig empfangene reguläre Fragmente / ursprünglich versendete reguläre Fragmente je Richtung. Wiederholungen zählen nicht als neue Originale. Im UI ausdrücklich Datagrammzustellquote; Byte-Goodput ist eine andere Größe. |
| **Virtuelle Bitfehlerwahrscheinlichkeit** | `min(0,08; (2·10⁻⁶ + 2·10⁻⁵·(d/35)²) · 10^((15−TX)/15))`. Größerer Abstand bzw. geringere Sendeleistung verschlechtern den Modellkanal. |
| **Goodput** | Eindeutig und vollständig empfangene Anwendungspayload-Bits / tatsächliches einsekündiges Messfenster. Ursprungs-ID bleibt erhalten; Kontrollverkehr und wiederholte Frames werden nicht hinzugerechnet. |
| **Stabilität** | Erkannte Wechsel nutzbar → ausgefallen und deren Dauer, je Link und aktueller Konfigurationsphase. Geplante Konfigurationswechsel setzen die Linkphase zurück. Dies ist Szenariowissen des Simulators, kein Hardware-Ausfallnachweis. |

Die kleinen Schwankungen betreffen das Kanalmodell. Diskrete Empfangszähler und BER-Schätzungen aus endlichen Bitstichproben können stärker schwanken; sie werden nicht durch erfundene glatte Messwerte ersetzt. Sendeleistung und Streuung sind Modellparameter, keine Zusage tatsächlich verfügbarer Hardware-Leistungsstufen.

**Funkmodell:** Ressourcen werden zwischen Sender und Empfänger reserviert; nicht überlappende Links können parallel arbeiten. CRC-Verwerfung regulärer fehlerhafter Datagramme wird probabilistisch nach der Bitfehlerwahrscheinlichkeit modelliert. Funkwellen, echte 802.11-MAC-/PHY-Frames, FEC und Hidden-Node-Kollisionen werden nicht nachgebildet. „Gesamter Datenverkehr“ bezeichnet sämtliche Datagramme des hier definierten Profils einschließlich Overhead und Antworten, keine vollständige WLAN-Emulation.

## 6. Pilotsequenz und BER im Simulator

- Standardintervall **eine Sekunde**, im Frontend 0,5 / 1 / 2 / 5 Sekunden. Die Einstellungen gelangen als Messkonfiguration zu den Geräten.
- Pro Sender und direktem Partner eine bekannte **64-Byte-Folge**. Der virtuelle Kanal kann einzelne Bits kippen. Der Empfänger vergleicht die zugängliche Folge tatsächlich mit der Referenz und zählt unterschiedliche Bitpositionen.
- Die Pilotkopfzuordnung gilt im Modell als lesbar; die BER-Auswertung erhält idealisierten Zugriff auf die Pilotnutzbits **vor einer CRC-Verwerfung**. Physisch unterbrochene Links liefern keine Vergleichsbits.
- `BER_sim = gezählte fehlerhafte Bits / tatsächlich verglichene Bits`. Ohne Vergleichsbits ist der Wert nicht verfügbar. Ein verlorenes Paket wird nicht in eine erfundene Bitfehlerzahl umgerechnet.
- Diese idealisierte Zugriffsmöglichkeit ist eine **bewusst definierte Simulationseigenschaft**. Sie bedeutet nicht, dass die normale ESP-NOW-Anwendungsschnittstelle später entsprechende fehlerhafte Funkbits liefert.

Damit kann V1 die bestätigte BER-Ansicht mit echten Zählergebnissen **des Simulators** füllen. Für reale ESP32 bleibt BER bis zu einem geeigneten Messverfahren nicht verfügbar. Das Frontend benennt die angezeigte Größe ausdrücklich als simulierte BER.

## 7. Periodische Berichte, Zeit und Historie

| Vorgang | V1-Takt |
|---|---|
| Verkehrserzeugung | 1–40 Pakete/s je Knoten, Standard 5 |
| Direkte RTT-/Masterprüfung | Einmal pro Sekunde, zwischen Geräten zeitlich versetzt |
| Knotenbericht | Alle zwei Sekunden, zwischen Geräten zeitlich versetzt |
| Pilotfolge | Individuell zugestelltes Intervall, Standard eine Sekunde |
| Messfenster für Diagramme | Eine Sekunde |
| UI-Zustandsabruf | Alle 500 ms; keine Auswirkung auf virtuelle Ereignisse |
| Sichtbare Historie | Letzte 120 Messfenster |

Die virtuelle Uhr kann pausiert, schrittweise vorgerückt und mit 0,5× / 1× / 2× / 5× abgespielt werden. Die Wiedergabegeschwindigkeit verändert nicht die Modellformeln. Gleicher Seed und dieselbe Folge von Eingriffen zu denselben **virtuellen Zeitpunkten** erzeugen denselben Ablauf; Klicks zu unterschiedlichen virtuellen Zeitpunkten sind unterschiedliche Versuche.

Vor dem ersten bestätigten Master-PONG ist die Erreichbarkeit zunächst unbekannt. Nach drei Sekunden ohne aktuelle Bestätigung wird sie im V1-Modell als nicht verfügbar bewertet. Ein ausgeschalteter Knoten ist als Szenarioeingriff sofort bekannt. Backendberichte, ihr Alter und simulatorseitig beobachtete Erreichbarkeit werden getrennt ausgewiesen.

Fenster, in denen die Konfiguration wechselt, werden als gemischt markiert. Der Astvergleich verwendet erst wieder ein vollständig zur aktuellen Konfiguration gehörendes Fenster. Einzelne Linkmetriken unterschiedlicher Konfigurationsphasen werden nicht zu einer kontinuierlichen aktuellen Linkmessung verbunden.

## 8. Topologiewechsel und statischer Rückfall

1. Das Frontend fordert A oder B an. Das Backend prüft die Kennung und lässt nur einen laufenden Konfigurationsvorgang zu.
2. M0 sendet `CONFIG_PREPARE` über die bisherigen Wege; Knoten antworten mit `CONFIG_READY`. Die aktive Topologie bleibt zunächst unverändert.
3. Nach vollständiger Bereitschaft werden Aktivierungsnachrichten verteilt und deren Zustellung mit `CONFIG_SCHEDULED` beantwortet.
4. Nach diesen Bestätigungen setzt der Simulator einen **gemeinsamen virtuellen Aktivierungszeitpunkt** 100 ms später. Das ist eine konkrete Vereinfachung für V1, kein ungelöstes Synchronisationsversprechen für Hardware.
5. Neue Nachbarschaften werden durch direkte Anfragen bestätigt; `CONFIG_RESULT` läuft auf den neuen Wegen zurück. Während dieser Prüfphase werden keine neuen Anwendungspakete erzeugt. Erst vollständige Knotenergebnisse **und alle direkten Nachbarschaftsbestätigungen** beenden den Vorgang erfolgreich; danach läuft die Anwendungslast weiter. Die gespeicherte Start-/Rückfallkonfiguration wird als bekannte Ausgangskonfiguration geladen, ihre physische Nutzbarkeit bleibt unabhängig davon zu prüfen.
6. Fehlen notwendige Antworten nach acht Sekunden virtueller Zeit, wird die gespeicherte Topologie A geladen. Zusätzlich ist ein manueller Rückfall möglich.
7. Bei einem dauerhaften Masterpfadverlust in B greift ein statischer Rückfall nach zehn Sekunden fehlender vollständiger Erreichbarkeit. Bei Pause vergehen keine virtuellen Fristen.

Der Rückfall ist in V1 eine koordinierte Operation des Ereignissimulators und noch kein verteiltes Lease-Protokoll. Er entfernt keine Fehlerursachen: Abgeschaltete Geräte und blockierte Links bleiben bestehen. Eine Blockade einer Kante, die in A nicht vorkommt, bleibt gespeichert und wirkt bei einer späteren Rückkehr zu einer Topologie mit dieser Kante wieder.

## 9. Frontend

- Sichtbare Kennzeichnung **vollständig simuliert** und tatsächlicher Backend-Verbindungsstatus. Bei Verbindungsfehlern werden keine neuen Ersatzwerte erzeugt.
- Nur die beiden festen Topologien in der V1-Auswahl; kein freier Topologieeditor und kein vorgetäuschter Optimierer. Die Nachbargrenzen sind aus den gespeicherten Konfigurationen bekannt.
- Netzansicht für M0 und K1–K10, virtuelle Linkabstände, Auswahl eines Knotens/Links und Hervorhebung des zugewiesenen Wegs zum Master.
- Knoteninspektor mit Zustand, Nachbarn, RTT, Warteschlange, Reportalter und lokal gemeldeten Linkgrößen. Sendeleistung und kleine RSSI-Streuung sind steuerbar. Knoten und Links können als Fehlerereignis ausfallen und zurückkehren.
- Protokollansicht mit Zeit, Hop, Nachrichtentyp, tatsächlicher CBOR-Bytezahl und Wiederholungsversuch; Ereignisse für Konfigurationswechsel und Rückfall.
- **Untere Tabs:** Gesamtgoodput; Verfügbarkeit & Nutzdaten; Astvergleich; Linkmetriken. Ein Tabwechsel verändert nur die Ansicht und weder Historie noch Simulationszeit.
- Verfügbarkeit: je Knoten 0/1 bzw. unbekannt; zehn gestapelte Beiträge, Master separat. Die integrierte Knotenzeit wird aus sekündlichen Abtastungen angenähert und mit Datenabdeckung benannt.
- Nutzdatendurchsatz: zehn gleich eingefärbte gestapelte Ursprungsströme am Master; Fläche = empfangene Datenmenge. Weiterleitung wird nicht mehrfach gezählt.
- Astvergleich: vollständiger zugewiesener Pfad eines Blatts des aktuellen Routingbaums. Der zugrunde liegende Netzgraph darf Schleifen haben. Am Endknoten angebotener TX-Strom, danach RX desselben Ursprungsstroms. BER gehört zum jeweils eingehenden Hop; am Endknoten ist sie nicht verfügbar.
- Linkmetriken: direkte RTT, gerichteter RX-RSSI und Datagrammzustellquote. Ein Master besitzt keinen nächsten Hop zu sich selbst; diese Detailkurven bleiben dafür leer.

Die im Grundkonzept bestätigten Neun-Knoten-Grafiken bleiben Designbeispiele. Die laufende V1 wendet ihre Darstellung auf **zehn** Netzknoten an.

## 10. API und Betrieb

Start im Repositoryverzeichnis:

```powershell
python -m backend
```

Dann **http://127.0.0.1:8000** öffnen. Optional: `python -m backend --port 8001 --seed 17`. Python 3.10 oder neuer; keine zusätzlichen Python-Laufzeitpakete erforderlich. Chart.js liegt versioniert und mit Lizenz lokal im Frontend.

| Zugriff | Inhalt |
|---|---|
| `GET /api/health` | Bereitschaft des Backends und Geräteanzahl |
| `GET /api/state` | Versionierter Zustand einschließlich Topologie, Berichten, Historie und Verkehrszählern |
| `POST /api/commands` | JSON-Befehl mit eindeutiger `request_id` |
| `GET /` | Aktuelles Frontend |

Befehlstypen: `set_topology`, `set_running`, `step`, `set_speed`, `set_load`, `set_pilot`, `set_ack`, `set_node`, `set_link`, `fallback`, `reset`. Ungültige Werte werden mit HTTP 400 und einer Fehlermeldung abgewiesen. Wiederholungen derselben `request_id` mit demselben Inhalt werden innerhalb des begrenzten Befehlszwischenspeichers nicht doppelt ausgeführt. Dieselbe ID mit anderem Inhalt ist ein Fehler. API-Annahme ist keine erfolgreiche Netzaktivierung.

## 11. Abgrenzung zur späteren Version

Später folgen automatische Topologieauswahl aus vollständigen Kandidatenmesslisten, variable N-Grenzen, Lastverteilung, gewichtete Auswahl nach RTT/RSSI/Zustellung/Stabilität/Goodput/BER und periodische Aktualisierung des besten Rückfallziels. Hardwareadapter, Funkkalibrierung, verteilte Uhr-/Aktivierungsverfahren und reale BER-Erfassung bleiben eigenständige Aufgaben. V1 simuliert nur die freigegebenen direkten Kanten und die beschriebenen Modelle; sie ist keine versteckte Hardwareimplementierung.

## 12. Prüfungen

```powershell
python -m unittest discover -s tests -p "test_v1*.py" -v
python -m pip install -r tests/requirements.txt
python tests/v1_browser_check.py
```

Die Modell-/API-Prüfungen verwenden nur die Standardbibliothek. Die Browserprüfung benötigt Chrome unter Windows und `websocket-client`. Sie startet Backend und einen getrennten Browser im Hintergrund und beendet beide wieder. Prüfungen und Artefakte werden unter `tests/` bzw. `.codex-tmp/` dokumentiert. Die alten Browser-/RSSI-Prüfungen gelten weiterhin für den Prototyp unter `docs/frontend/`, nicht als Nachweis der neuen V1.

**Prüfstand 24.11.2026:** 14 Modell-/API-Tests und 30 Prüfungen mit echtem Chrome bestanden. Geprüft wurden insbesondere beide vollständigen Topologien und Gradgrenzen, tatsächliche Weiterleitung und Zähler, CBOR-Testvektoren und MTU, reproduzierbare Ereignisse, Pilot-Bitvergleich, Netzübertragung von Einstellungen, Pause/Einzelschritt, Bestätigung aller neuen Nachbarschaften, Rückfall ohne Reparieren von Fehlerursachen sowie Desktop-/Mobilansicht und Diagramm-Tabs. Externe HTTPS-Ressourcen waren im Browsertest blockiert; es gab keine unbehandelten JavaScript-Ausnahmen. Die Prüfungen betreffen den virtuellen V1-Aufbau und keine reale Funkhardware.
