# Dynamisches ESP32-Netz: Effekte und physischer Betrieb

**Stand: 24.11.2026.** Grundlage ist [NETZKONZEPT.md](NETZKONZEPT.md). Diese Übersicht ergänzt den physischen Versuch; konkrete Betriebsverfahren und Beispielabläufe sind Vorschläge, keine bereits implementierten Funktionen.

## 1. Ziel des Versuchs

Die realen ESP32 stehen auf engem Raum und dürfen sich frei bewegen. Mit reduzierter bzw. wechselnder Sendeleistung, Bewegung, erzeugtem Datenverkehr und zeitweisen Ausfällen soll ein dynamisches Netz mit **unterschiedlichen Auslastungen und Verfügbarkeiten** nachgebildet werden. Untersucht wird, wie Messung, Mehrsprungweiterleitung, Topologiewechsel und Wiederverbindung darauf reagieren.

Dabei bleiben drei Ebenen getrennt: physisch erreichbare Funknachbarn, logisch freigegebene Partner mit höchstens N Nachbarn und die darüber verwendeten Routen. In Version 1 wird zwischen zwei gespeicherten Topologien gewechselt; automatische Topologieauswahl und anschließende Dijkstra-Pfadberechnung bleiben eine spätere Ausbaustufe.

## 2. Was reduzierte Sendeleistung nachbilden kann

Weniger Sendeleistung kann den Empfangspegel und die Verbindungsreserve verringern. Dadurch können schwache oder zeitweise nicht nutzbare Verbindungen entstehen. **Sie garantiert jedoch weder eine bestimmte Reichweite noch eine gewünschte Netztopologie.** Bei kleinen Abständen können auch bei der niedrigsten unterstützten Einstellung weiterhin alle Geräte einander hören. Die API setzt eine maximale Sendeleistung mit unterstützten Stufen; ein zurückgelesener Konfigurationswert ist keine Messung der abgestrahlten Leistung. Siehe [Espressif: Sendeleistungssteuerung](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32/api-reference/network/esp_wifi.html#_CPPv425esp_wifi_set_max_tx_power6int8_t).

Als reine Modellrechnung entspricht eine Verringerung um 6 dB ungefähr der zusätzlichen Freiraumdämpfung bei einer Verdopplung der Entfernung. Das folgt aus der Entfernungsabhängigkeit der [Freiraumdämpfung nach ITU-R P.525](https://www.itu.int/dms_pubrec/itu-r/rec/p/R-REC-P.525-3-201611-S%21%21PDF-E.pdf). Im Raum verhindern Reflexionen, Abschattung und Antenneneinflüsse eine allgemeine Umrechnung in Meter.

Die Einstellung eines Senders wirkt auf seine ausgehenden Funkübertragungen, nicht gezielt auf eine einzelne Nachbarbeziehung. Eine globale Leistungsänderung erzeugt deshalb keine beliebige Matrix unabhängiger Linkqualitäten. Ebenso verändert eine logische Partnersperre weder Funkhörbarkeit noch Kanalbelegung. Ein räumlich großes Netz mit unterschiedlichen Stör- und Wiederverwendungsbereichen lässt sich auf engem Raum nur eingeschränkt nachbilden.

## 3. Mögliche Effekte im Versuch

Die Effekte sind mögliche Beobachtungen und Prüfziele; ihr Auftreten hängt vom Aufbau und vom verwendeten Funkverfahren ab.

| Effekt | Ursache und kurze Erklärung | Woran er erkennbar wird |
|---|---|---|
| **Schwankende Empfangsqualität** | Bewegung, Drehung, Abschattung und Mehrwegeausbreitung verändern den Empfang; auch kleine Ortsänderungen können wirken. | Schwankender RSSI, zeitweise sinkende Zustellquote und wechselnde RTT. |
| **Asymmetrische Verbindungen** | Unterschiedliche Sendeleistungen oder Empfangsbedingungen machen A → B besser als B → A. | Berichte kommen an, Antworten oder Konfigurationsbefehle fehlen; beide Richtungen getrennt messen. |
| **Kurzzeitige Verbindungsabbrüche** | Eine Verbindung wird an ihrer Empfangsgrenze wiederholt nutzbar und unbrauchbar. | Zusammenhängende Verlustphasen, Timeouts und wiederkehrende Nachbarschaftsbestätigungen. |
| **Konkurrenz um den Funkkanal** | Mehrere Sender und Weiterleiter teilen sich Sendezeit. Mehr angebotene Last erzeugt daher nicht entsprechend mehr empfangene Nutzdaten. | Steigende RTT und Verluste; später messbarer Goodput stagniert oder sinkt. |
| **Versteckte bzw. unnötig wartende Sender** | Versteckte Sender hören einander nicht, erreichen aber denselben Empfänger und können dort kollidieren. Andere Sender warten möglicherweise, obwohl ihre Übertragung andernorts möglich wäre. | Lastabhängige Verluste oder geringe Parallelität trotz brauchbarer Einzelverbindungen; im kompakten Aufbau eventuell nicht gezielt herstellbar. |
| **Warteschlangen und Überlast** | Erzeugte oder weitergeleitete Pakete treffen schneller ein, als Funk, CPU oder serielle Schnittstelle sie abarbeiten. | Höhere RTT und deren Streuung, gefüllte Puffer, Paketabwürfe und verspätete Berichte. |
| **Engpass an Relais und Master** | Ein Zwischenknoten bündelt Verkehr mehrerer Quellen; zusätzliche Hops belegen denselben Kanal erneut. Der Master bündelt die Berichte und die serielle Ausgabe. | Entfernte Knoten reagieren stärker auf Last; ein gemeinsames Relais begrenzt mehrere Pfade. |
| **Netzpartition und indirekte Ausfälle** | Ein Relais oder eine Brückenverbindung fällt aus und trennt eine ganze Teilgruppe vom Master. | Mehrere Berichte fehlen gleichzeitig, obwohl die entfernten Knoten noch laufen und lokal kommunizieren können. |
| **Wiederkehr und Anlaufverkehr** | Nach Bewegung, Funkpause oder Neustart werden Nachbarschaften und Wege erneut aufgebaut. | Verzögerte Rückkehr aktueller Berichte und vorübergehend zusätzliche Prüf-, Bestätigungs- und Wiederholungspakete. |
| **Veraltetes Netzabbild** | Berichte fehlen oder erreichen das Backend verspätet. Der tatsächliche Zustand ändert sich schneller als der zentrale Regelkreis. | Solltopologie und beobachtete Topologie weichen ab; alte Messwerte beschreiben die aktuelle Lage nicht mehr. |
| **Häufige Routenwechsel** | Nahezu gleichwertige Pfade wechseln bei kleinen Messschwankungen ihre Bewertung. | Wiederholte Umschaltungen und zusätzlicher Steuerverkehr; relevant bei manuellen Wechseln oder späterer Automatik. |
| **Teilweise Konfigurationsaktivierung** | Während eines Wechsels bricht ein Steuerweg ab; nicht alle Knoten erhalten dieselben Nachrichten. | Unterschiedliche aktive Versionen, fehlende Bestätigungen und gegebenenfalls lokaler Rückfall. |
| **Duplikate und veränderte Reihenfolge** | Wiederholungen, unterschiedliche Wartezeiten und Routenwechsel lassen Nachrichten mehrfach oder verspätet eintreffen. | Gleiche Nachrichten-ID erscheint mehrfach; ältere Berichte treffen nach neueren ein. |
| **Scheinausfälle durch Last oder Schlaf** | Ein eingeschalteter Knoten antwortet wegen Überlast oder einer geplanten Schlafphase nicht rechtzeitig. | Lebenszeichen fehlen; aus Sicht des Masters ist die Ursache zunächst unbekannt. |
| **Verzerrte Messauswertung** | RSSI liegt nur für empfangene Pakete vor; RTT nur für beantwortete Anfragen. Messpakete belasten außerdem selbst das Netz. | Gute RSSI-/RTT-Werte können neben vielen Verlusten stehen. Stichprobenzahl, Timeouts und Messlast müssen mitbewertet werden. |

Die Kanal- und Nachbarschaftseffekte sind für gemeinsam genutzte Funkkanäle beschrieben; daraus folgt keine Garantie ihres Auftretens im konkreten ESP32-Aufbau. Siehe [Cisco: Hidden und Exposed Nodes in Funkmeshnetzen](https://www.cisco.com/c/en/us/td/docs/wireless/technology/mesh/8-2/b_mesh_82/Site_Preparation_and_Planning.html). Dass Einbau und Antennenumgebung die Funkleistung beeinflussen und am fertigen Gerät geprüft werden müssen, erläutern die [Espressif-Hardwarehinweise](https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32/pcb-layout-design.html#general-principles-of-pcb-layout-for-modules-positioning-a-module-on-a-base-board).

## 4. Wie dynamisches Verhalten im physischen Betrieb erzeugt wird

Freie Bewegung allein stellt weder wechselnde Last noch definierte Ausfälle sicher. Dafür braucht jeder Versuch gezielte, protokollierte Änderungen und eine Prüfung, ob diese tatsächlich wirksam wurden.

| Maßnahme | Umsetzung und kurze Erklärung |
|---|---|
| **Mobile Versorgung** | Bewegliche Knoten per Akku bzw. geeigneter Powerbank betreiben. Versorgung unter Funklast und bei geringer Last prüfen, damit unbeabsichtigte Abschaltungen den Versuch nicht verfälschen. Den seriellen Master zunächst stationär betreiben. |
| **Bewegung und Orientierung ändern** | Knoten frei tragen, drehen und hinter Hindernisse bewegen. Für vergleichbare Durchläufe zusätzlich markierte Positionen, Wege und Haltezeiten verwenden; Bewegung im Ereignisprotokoll festhalten. |
| **Sendeleistung zeitlich variieren** | Pro Knoten feste Stufen, Rampen oder begrenzte Zufallsverläufe vorsehen. Unterstützte Einstellungen setzen, Fehler prüfen und die Konfiguration zurücklesen. Für Grundmessungen je Fenster konstant halten; gezielte Wechsel innerhalb eines Fensters ausdrücklich markieren. |
| **Schwache Links vorab kalibrieren** | Bei geringer Last für mehrere Positionen und Leistungsstufen RSSI und Zustellquote je Richtung erfassen. Falls alle Links stabil bleiben, gezielt Abschattung oder geeignete HF-Dämpfung ergänzen; leitungsgebundene Dämpfung setzt passende Antennenanschlüsse voraus. |
| **Eigene Nutzlast erzeugen** | In der Firmware konfigurierbare Datenströme zwischen gewählten Quellen und Zielen bereitstellen: Paketgröße, Rate, Start, Dauer und Burst-/Pausenprofil. Tatsächlich empfangene Pakete müssen regulär verarbeitet bzw. weitergeleitet werden; reine Zufallswerte in der GUI erzeugen keine reale Last. |
| **Last ungleich verteilen** | Einzelne Quellen stärker senden lassen oder mehrere Ströme über dasselbe Relais führen. Einzelverkehr, gleichzeitigen Verkehr und Lastspitzen vergleichen; angebotene Last und tatsächliche Sendungen getrennt zählen. |
| **Verfügbarkeit gezielt wechseln** | Funk zeitweise deaktivieren, geplante Schlafphasen ausführen oder Knoten gezielt neu starten bzw. ausschalten. Nur die Weiterleitung anzuhalten bildet einen Relaisausfall auf Anwendungsebene nach; eine logische Linksperre bildet einen ausgewählten Pfadausfall nach. Diese Ereignisarten getrennt kennzeichnen. |
| **Ereignisse lokal vorausplanen** | Zeitplan und Parameter vorab an die Knoten verteilen und bestätigen lassen. Ein lokaler Timer führt Funkpause, Lastwechsel und Rückkehr auch ohne Masterpfad aus. Ein ausgeschalteter Knoten braucht zum Wiederanlauf externe Stromsteuerung oder manuelles Einschalten. |
| **Zufall mit zeitlichem Verlauf nutzen** | Seed, Grenzen, Haltezeiten und Änderungsintervalle speichern; beispielsweise längere Phasen geringer/hoher Last und verfügbar/nicht verfügbar erzeugen. Damit entstehen zusammenhängende Zustände statt unabhängiger Zufallszahlen je Bericht. Reale Funkbedingungen bleiben trotzdem nur begrenzt reproduzierbar. |
| **Wiederverbindung und Rückfall ermöglichen** | Lokale Lebenszeichenfristen, wiederholte Kontaktversuche mit Wartezeit und die gespeicherte Rückfallkonfiguration vorsehen. Diese Verfahren müssen auch bei unerreichbarem Backend lokal ablaufen können. Eine Rückfalltopologie stellt einen physisch ausgefallenen Link nicht wieder her; die konkreten Regeln aus Abschnitt J des Netzkonzepts bleiben festzulegen. |
| **Messung und Last koordinieren** | Messplan, Nutzlast und Steuerverkehr getrennt zählen. Grundmessungen zeitlich versetzen; gleichzeitige Sendungen für Belastungsversuche gezielt zulassen. Lastgeneratoren nicht durch blockierende Warteschleifen realisieren. Puffer begrenzen und Abwürfe sichtbar machen. |
| **Wirksamkeit und Herkunft nachweisen** | Geplanten Befehl, lokale Ausführung und beobachtete Folge getrennt protokollieren. Bei Isolation Ereignisse begrenzt lokal speichern und später mit ursprünglichem Zeitbezug nachreichen. Reale Funkmessung, physischer Eingriff und künstlicher Softwareverlust müssen unterscheidbar bleiben. |

Für ESP-NOW gelten zusätzliche praktische Bedingungen: Beteiligte Geräte brauchen eine passende gemeinsame Kanalkonfiguration; ein erfolgreicher MAC-Sendestatus beweist keinen Empfang in der Zielanwendung. Anwendungsempfang und Duplikate benötigen eigene Bestätigungen bzw. Sequenznummern. Diese Punkte sind in der [Espressif-Dokumentation zu ESP-NOW](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32/api-reference/network/esp_now.html#send-esp-now-data) beschrieben. Das Funkverfahren ist im Netzkonzept weiterhin offen.

## 5. Vorschlag für einen übersichtlichen Versuchslauf

Zunächst jede Einflussgröße einzeln untersuchen; anschließend einen kombinierten Lauf durchführen. Die folgenden Zeiten sind frei gewählte Startwerte und müssen zu Messfenstern und Ausfallfristen passen.

| Phase | Eingriff | Prüfziel |
|---|---|---|
| 1: Referenz, 60 s | Feste Positionen und Leistungen, geringe konstante Last. | Ausgangswerte und funktionierende Masterpfade erfassen. |
| 2: Leistung, 60 s | Bei einem Knoten zwischen kalibrierten Stufen wechseln, ansonsten Referenzbedingungen. | Gerichtete Änderungen und gegebenenfalls Linkausfälle erkennen. |
| 3: Bewegung, 60 s | Leistung wieder fest; einen äußeren Knoten auf einem markierten Weg bewegen und drehen. | Zeitverlauf der Nachbarschaften, Verluste und Wiederkehr beobachten. |
| 4: Last, 60 s | Positionen wieder fest; mehrere Quellen mit Bursts über ein gemeinsames Relais senden lassen. | Warteschlangen, RTT-Streuung, Abwürfe und Engpässe erfassen. |
| 5: Ausfall und Rückkehr | Ein Relais länger als die konfigurierte Ausfallfrist deaktivieren, danach lokal oder extern wieder aktivieren. | Indirekt abgetrennte Knoten, Ausfallerkennung und Wiederanlauf prüfen. |
| 6: Kombination | Bewegung, Lastphasen und vorgeplante Verfügbarkeitswechsel kombinieren; zwischen den zwei gespeicherten Topologien wechseln. | Verhalten des gesamten Regelkreises unter Dynamik beurteilen; keine automatische Optimierung für Version 1 voraussetzen. |

Vor jeder Einzelphase den Referenzzustand wiederherstellen. Ein zweiter Lauf mit gleichem Plan zeigt die Streuung des realen Aufbaus; identische Funkergebnisse sind auch bei gleichem Seed nicht zu erwarten.

## 6. Was für die Auswertung erfasst werden sollte

- **Versuchsbedingungen:** Hardware-/Firmwarestand, Kanal, Start- und Rückfalltopologie, N, Position bzw. Bewegungsphase, konfigurierte Sendeleistung, Lastprofil, Seed und geplante sowie tatsächlich ausgeführte Ereignisse.
- **Link und Pfad:** Gerichteter RSSI mit Stichprobenzahl, geplante und tatsächlich gesendete Pakete, eindeutige Empfänge, Verluste, Duplikate, RTT samt Streuung und Timeouts. Direkte Nachbarmessung und Messung zum Master über mehrere Hops trennen.
- **Last und Verfügbarkeit:** Erzeugte/weitergeleitete Pakete und Bytes, Pufferfüllstand und Abwurfgrund, letzte bestätigte Aktivität, Messwertalter, Neustartkennung und aktive Konfigurationsversion. Erkennungszeit und Wiederherstellungszeit nur mit nachvollziehbarem Zeitbezug auswerten.

Fehlende Berichte bedeuten zunächst **unbekannten bzw. veralteten Zustand**. Der Master kann daraus allein nicht sicher zwischen ausgeschaltetem Knoten, Funkstörung, unterbrochenem Relaispfad und Überlast unterscheiden. Lokale Aufzeichnungen helfen bei der späteren Ursachenklärung. Ohne Uhrensynchronisation dürfen Zeitstempel verschiedener ESP32 nicht direkt voneinander abgezogen werden.

Gemäß Netzkonzept bleiben **Durchsatz und BER in Version 1 nicht verfügbare Platzhalter**. Lastzähler sind bereits zur Versuchsdiagnose sinnvoll; eine spätere Goodput-Messung braucht einen definierten Empfänger und Zeitraum. Paketverluste dürfen nicht als BER ausgegeben werden.
