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
| **Gute Verbindung führt zur Lastkonzentration** | Viele Knoten bevorzugen denselben Partner wegen seines guten RSSI. Seine begrenzte Weiterleitungskapazität wird dadurch überlastet, obwohl die Funkverbindungen zuverlässig bleiben. | Gute Empfangspegel bei zugleich wachsenden Warteschlangen und Abwürfen. Eine Verlagerung auf weniger belastete Partner kann den Gesamtdurchsatz erhöhen; siehe Testfall 5.1. |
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

### 5.1 Testfall: Guter Verbindungspartner wird zum Flaschenhals

**Ziel:** Verkehr von einem stark nachgefragten Relais auf andere Knoten verlagern, sodass insgesamt mehr eindeutige Nutzdaten am Ziel ankommen. Die Qualität einzelner Links darf dabei etwas geringer sein, solange die Verbindungen ausreichend zuverlässig sind. Der stärkste RSSI allein ist kein ausreichendes Optimierungsziel.

**Beispielaufbau:** Vier Quellen A–D senden zum Master M. Relais R besitzt besonders gute Verbindungen und wird zunächst von allen Quellen als direkter Partner genutzt. Relais S hat zu C und D ebenfalls brauchbare, aber schwächere Verbindungen und zunächst freie Kapazität. R und S erreichen M. Für diesen Test wird **N = 5** gewählt: R benötigt anfangs vier Quellen plus M als direkte Partner. Das Beispiel ist ein eigener Testaufbau und ersetzt nicht die bisherigen Fünf-Knoten-Topologien.

| Zustand | Aktive Kanten | Datenwege zum Master |
|---|---|---|
| Konzentration auf R | A–R, B–R, C–R, D–R, R–M, S–M | A–D jeweils über R → M; S trägt keinen Nutzlaststrom. |
| Lastverteilung | A–R, B–R, C–S, D–S, R–M, S–M | A und B über R → M; C und D über S → M. |

Beide Zustände halten N ein. Werden die alternativen Kanten bereits als Partner freigegeben, reicht eine Routenänderung. Im gezeigten Beispiel müssen C–S und D–S zunächst mit einem kontrollierten Topologiewechsel aktiviert werden. Ein Partnerwechsel und die Wahl eines neuen nächsten Hops sind getrennte Vorgänge.

1. **Vorbereiten:** Beide Wege bei geringer Last vermessen. Sicherstellen, dass S tatsächlich nutzbar ist und M einschließlich Backend-Anbindung Reserven für die aggregierte Last hat. Positionen, Leistungen, Paketgrößen und Quellenraten festhalten.
2. **Flaschenhals erzeugen:** Alle Quellen über R senden lassen und die angebotene Last steigern, bis R nachweisbar seine Weiterleitungskapazität erreicht. RSSI und Zustellqualität der Einzelverbindungen sollen dabei weiterhin brauchbar bleiben. Pufferfüllstand, weitergeleitete Bytes, Abwürfe und RTT erfassen. Falls nötig kann eine ausdrücklich als künstlich gekennzeichnete Weiterleitungsbegrenzung an R einen kontrollierten Engpass erzeugen.
3. **Vergleichsmessung:** Bei unveränderter angebotener Last den konzentrierten Zustand über ein festes Fenster messen. Zeigen bereits Funkkanal oder Master den dominierenden Engpass, muss der Aufbau angepasst werden, bevor der Relaisfall bewertet wird.
4. **Umrouten:** Zunächst den Strom von C, danach bei Bedarf den von D auf S verlagern. In Version 1 erfolgt dies über vorbereitete Konfigurationen; die automatische Auswertung von Lastmeldungen und Auswahl der Umleitung ist ein späterer Ausbau. Eine Mindesthaltezeit und eine Verbesserungsschwelle sollen ständiges Hin- und Herwechseln verhindern.
5. **Erneut messen:** Nach einer getrennt ausgewerteten Umschalt-/Einschwingphase mit denselben Quellenraten und derselben Fensterdauer messen. Referenz und Lastverteilung wiederholen, um die Streuung zu erkennen. Die Laufzeit der Umstellung und dabei verlorene Daten zusätzlich ausweisen.

**Erfolgskriterium:** Der aggregierte Goodput ist nach der Umleitung höher als davor, mit einer vorab festgelegten Verbesserungsschwelle oberhalb der beobachteten Messstreuung. Für jedes Fenster gilt: **Gesamtgoodput = 8 × Summe der am Master eindeutig empfangenen Nutzdatenbytes aller Quellen / Fensterdauer in Sekunden**. Wiederholungen, Header und Steuerverkehr zählen nicht als zusätzliche Nutzdaten. Zusätzlich Goodput pro Quelle, Zustellquote, RTT und Abwürfe vergleichen, damit eine Gesamtverbesserung nicht die Verdrängung einzelner Quellen verdeckt. Wird auch die Weitergabe zum Backend geprüft, dessen empfangenen Goodput separat ausweisen.

**Grenze und Gegenprobe:** Zwei Relais auf demselben Funkkanal schaffen keine doppelte Funkkapazität. Die Umleitung hilft nur, wenn sie den maßgeblichen Engpass tatsächlich entlastet und nicht einen ebenso großen neuen erzeugt. Als Gegenprobe denselben Ablauf bei bereits ausgelastetem gemeinsamen Kanal oder ausgelastetem S durchführen; hier darf die Auswertung keinen garantierten Durchsatzgewinn behaupten. Ohne belastbare Goodput-Messung kann der Test vorbereitet, aber noch nicht als bestanden gewertet werden.

### 5.2 Mehr Übertragungskapazität für den Master

**Festgelegtes Ziel:** Der Master soll mehr nutzbare Bandbreite als ein gewöhnliches Relais erhalten und im obigen Test die Summe der Datenströme aufnehmen können. Mit Bandbreite ist hier die nutzbare Übertragungskapazität in bit/s gemeint. Ein konkreter Faktor oder eine bestimmte Funkkanalbreite in MHz ist noch nicht festgelegt.

| Bereich | Vorschlag zur Umsetzung und Prüfung |
|---|---|
| **Software-Simulation** | Master-Verarbeitung, Empfangspuffer und Backend-Ausgabe mit eigener, höherer Servicekapazität modellieren. Die Reserve passend zur aggregierten Versuchslast einschließlich Protokollverkehr wählen. Linkraten und gemeinsam genutzte Kanalkapazität separat modellieren: Ein schneller Master erzeugt keine zusätzliche freie Sendezeit für seine Nachbarn. |
| **Funk im physischen Aufbau** | Für die letzten Hops zum Master höhere unterstützte Datenraten bei ausreichend guten Verbindungen prüfen. Dafür müssen auch die sendenden Relais die passende Rate verwenden; eine schnellere Empfangskonfiguration allein genügt nicht. Bei ESP-NOW ist eine Ratenkonfiguration je Peer vorgesehen, siehe [Espressif: ESP-NOW Rate](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32/api-reference/network/esp_now.html#config-esp-now-rate). Der tatsächlich erzielbare Goodput ist zu messen. |
| **Zusätzlicher Funkzugang bei Bedarf** | Falls ein gemeinsamer Funkzugang nicht ausreicht, mehrere getrennte Funkmodule/Gateways an einen logischen Master prüfen. Für parallele Kanäle braucht es passende Funkhardware und Zuordnung der Relais. Zwei Softwareinterfaces eines einzelnen ESP32 sind keine zwei unabhängigen Kanäle; im AP-/Stationsbetrieb teilen sie den Heimatkanal, siehe [Espressif: Home Channel](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32/api-guides/wifi-driver/overview.html#home-channel). Dies wäre eine gesonderte Hardwareausbaustufe. |
| **Verarbeitung und Backend-Anbindung** | Masteraufgaben ohne lange blockierende Verarbeitung ausführen, begrenzte Puffer und Abwurfzähler vorsehen. Die serielle Verbindung mit ausreichender realer Nutzdatenrate einschließlich JSON-Overhead dimensionieren; eine schnellere Baudrate erhöht ausschließlich diese Strecke. Reicht sie nicht, eine alternative Backend-Anbindung gesondert planen. |
| **Nachweis der Reserve** | R und S gleichzeitig mit der erwarteten aggregierten Last zum Master senden lassen. Empfangsverluste, Masterpuffer, Verarbeitung und Backend-Ausgabe gemeinsam beobachten. Nur wenn dieser Pfad die Last dauerhaft ohne wachsenden Rückstau abführt, eignet sich der Aufbau zur isolierten Untersuchung des Relaisengpasses. |

Die Masterkapazität bleibt zwischen Referenz und Lastverteilung unverändert. Ein höherer Gesamtgoodput soll durch die Umleitung entstehen; zusätzliche Masterkapazität wird vorher bereitgestellt und separat nachgewiesen. Höhere Sendeleistung oder eine größere Nachbargrenze allein erhöhen die verfügbare Übertragungskapazität nicht automatisch.

## 6. Was für die Auswertung erfasst werden sollte

- **Versuchsbedingungen:** Hardware-/Firmwarestand, Kanal, Start- und Rückfalltopologie, N, Position bzw. Bewegungsphase, konfigurierte Sendeleistung, Lastprofil, Seed und geplante sowie tatsächlich ausgeführte Ereignisse.
- **Link und Pfad:** Gerichteter RSSI mit Stichprobenzahl, geplante und tatsächlich gesendete Pakete, eindeutige Empfänge, Verluste, Duplikate, RTT samt Streuung und Timeouts. Direkte Nachbarmessung und Messung zum Master über mehrere Hops trennen.
- **Last und Verfügbarkeit:** Erzeugte/weitergeleitete Pakete und Bytes, Pufferfüllstand und Abwurfgrund, letzte bestätigte Aktivität, Messwertalter, Neustartkennung und aktive Konfigurationsversion. Erkennungszeit und Wiederherstellungszeit nur mit nachvollziehbarem Zeitbezug auswerten.

Fehlende Berichte bedeuten zunächst **unbekannten bzw. veralteten Zustand**. Der Master kann daraus allein nicht sicher zwischen ausgeschaltetem Knoten, Funkstörung, unterbrochenem Relaispfad und Überlast unterscheiden. Lokale Aufzeichnungen helfen bei der späteren Ursachenklärung. Ohne Uhrensynchronisation dürfen Zeitstempel verschiedener ESP32 nicht direkt voneinander abgezogen werden.

Gemäß Netzkonzept bleiben **Durchsatz und BER in der bisherigen Version 1 nicht verfügbare Platzhalter**. Für den ergänzten Lastverteilungstest ist eine Goodput-Messung mit definiertem Empfänger, Zeitfenster und Duplikaterkennung als zusätzliche Testfunktion erforderlich; aus Lastvorgaben oder RSSI wird kein gemessener Durchsatz abgeleitet. Die automatische lastabhängige Umleitung und die Masterkapazitätsmodellierung sind ebenfalls noch umzusetzen. Paketverluste dürfen nicht als BER ausgegeben werden.
