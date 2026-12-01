# Konzeptnotiz: zentral gesteuertes ESP32-Netz

**Stand: 24.11.2026 · Ideensammlung, keine Implementierungsspezifikation.**

**Konkretisierte erste Version:** [KONZEPT_VERSION_1.md](KONZEPT_VERSION_1.md) beschreibt den ausführbaren PC-Aufbau mit **zehn Netzknoten plus Software-Master**, zwei festen Topologien und **zwei bis drei direkten Nachbarn je Gerät**. Der gesamte Verkehr des dort definierten Profils wird als einzelne Datagramme simuliert. Das neue Frontend liegt unter `frontend/`, die API unter `backend/` und das simulierte Netz unter `simulated_network/`. Die V1-Spezifikation konkretisiert die Modellparameter und kennzeichnet simulierte BER ausdrücklich; Hardware- und spätere Optimierungsziele dieses Grundkonzepts bleiben erhalten.

Das bisherige Projekt soll perspektivisch durch den hier beschriebenen Ansatz ersetzt werden. Diese Datei hält zunächst nur die neue Idee fest. Ein Zurücksetzen, Überschreiben oder Umbauen des bestehenden Codes ist in diesem Schritt nicht vorgesehen. Die bisherigen Anleitungen beschreiben weiterhin den alten Zwei-Geräte-Aufbau.

Die Abschnitte **Vorgaben**, **eigene Interpretationen**, **Vorschläge** und **offene Punkte** sind bewusst getrennt. Interpretationen und Vorschläge sind noch keine beschlossenen Anforderungen. Die gemeinsam übernommene Richtung für Datenformate und Nachrichten ist in Abschnitt 5 dokumentiert; konkrete Feldgrößen und vollständige Schemas bleiben auszuarbeiten.

## 1. Vorgaben aus der beschriebenen Idee

### Drei Komponenten

| Komponente | Aufgabe |
|---|---|
| **Frontend** | Einstellungen und Ereignisse vorgeben; das vom Backend gemeldete Netz grafisch darstellen. |
| **Backend** | Knotentabellen empfangen, zu einer gemeinsamen Struktur zusammenführen und anhand wählbarer Kriterien neue Routen bzw. Netzverbindungen berechnen. |
| **Netz** | Teilweise verbundene ESP32 mit einem Master; Nachbarn vermessen und Ergebnisse auch über mehrere Zwischenknoten zum Master weiterleiten. |

### Netz

- Das Netz besteht aus ESP32, die **nicht alle direkt miteinander verbunden** sind.
- Ein **Master** kommuniziert im späteren Hardwareaufbau über die serielle Schnittstelle mit dem Backend. **Für den nächsten Schritt ist der Master zunächst PC-Software**; die übrigen Knoten und ihre Übertragungen werden ebenfalls simuliert. Die logische Master-/Netzschnittstelle bleibt dabei erhalten.
- **Höhere Masterkapazität:** Dem Master soll mehr nutzbare Übertragungskapazität als einem gewöhnlichen Relais zur Verfügung stehen, damit er im Lastverteilungstest die aggregierten Datenströme aufnehmen und an das Backend weitergeben kann. Funkzugang, Verarbeitung und Backend-Anbindung sind gemeinsam zu dimensionieren. Im Simulator wird dies explizit modelliert; die konkrete Hardwareumsetzung bleibt offen. Details und Nachweis: [Masterkapazität im physischen Versuch](PHYSISCHER_NETZBETRIEB_UND_EFFEKTE.md#52-mehr-übertragungskapazität-für-den-master).
- Jeder Knoten besitzt eine definierte Sendeleistung. Sie kann in der GUI festgelegt werden oder zufällig innerhalb eines vorgegebenen Bereichs schwanken.
- **Physischer Versuchsaufbau:** Die ESP32 befinden sich auf engem Raum, auch die äußeren Knoten des dargestellten Netzes. Größere Entfernungen bzw. schwächere Funkstrecken sollen unter anderem durch reduzierte Sendeleistung nachgebildet werden. Eine feste Umrechnung von Sendeleistung in Entfernung ist damit nicht vereinbart.
- **Beweglichkeit:** Die ESP32-Netzknoten sollen sich frei im Raum bewegen können. Der seriell angeschlossene Master kann dabei stationär bleiben; eine ebenfalls freie Bewegung des Masters erfordert eine passende Anbindung und Stromversorgung.
- **Dynamisches Versuchsziel:** Mit den physischen ESP32 soll ein Netz mit zeitlich veränderlicher Verbindungsqualität, unterschiedlichen Auslastungen und wechselnder Verfügbarkeit von Knoten und Verbindungen nachgebildet werden. Die [Übersicht zum physischen Netzbetrieb](PHYSISCHER_NETZBETRIEB_UND_EFFEKTE.md) beschreibt mögliche Effekte, Grenzen und Vorschläge zur Durchführung. Die konkreten Mechanismen und Parameter sind noch festzulegen.
- Jeder Knoten soll **mindestens einen direkten Partner haben, solange dies physikalisch möglich ist**, und darf **höchstens N direkte Nachbarn** haben. Für die automatische Auswahl werden die verbindungsstärksten verfügbaren Nachbarn **nach RSSI** bevorzugt. N begrenzt ausschließlich direkte aktive Partner, weder die Kettenlänge noch die Zahl der Einträge einer RSSI-Liste.
- Die Knoten stellen ihre vorgesehenen Nachbarschaftsbeziehungen **auf Aufforderung des Masters** her.
- Bereits bei der Initialisierung kennen sie ihre vorgesehenen Partner und einen Weg zum Master, gegebenenfalls über andere Knoten.
- In einem definierten Zeitraum prüfen alle Knoten die Verbindungsqualität zu ihren Nachbarn, soweit dies technisch möglich ist.
- Jeder Knoten meldet eine **vollständige lokale Verbindungsmessliste** (`link_measurements`): RSSI, RTT (Hin-und-zurück-Laufzeit), Zustellzähler, Messrichtung und Aktualität für alle erfassten ESP32, auch außerhalb zugewiesener Partnerschaften. Fehlende Einzelmetriken werden als nicht verfügbar gemeldet. Der Knoten trifft keine Topologie- oder Top-N-Auswahl; das Backend berechnet sie, der Master verteilt sie. Der nächste Hop zum Master stammt aus der zugewiesenen Routingtabelle. Die ID bezeichnet die Herkunft; eine kryptografische Signatur ist gesondert zu entscheiden.
- Knoten ohne direkte Master-Verbindung leiten ihre Tabellen über den bekannten Weg zum Master weiter.
- Der Master reicht die einzelnen JSON-Strukturen der Ursprungsknoten an das Backend weiter.
- Das Backend übermittelt dem Master seriell eine neue Routingtabelle. Format, Verteilung und Aktivierung werden noch ausgearbeitet.

### Backend

- Empfängt die den Ursprungsknoten zugeordneten Verbindungstabellen.
- Erstellt daraus eine einheitliche Netzstruktur und übermittelt diese an das Frontend.
- Speichert für die erste Testversion **zwei vollständige Topologien**, zwischen denen über das Frontend gewechselt werden kann. Später soll die Topologie anhand der Verbindungstabellen erstellt und anschließend **Dijkstra** für die Pfadberechnung eingesetzt werden.
- Berücksichtigt Kriterien, die im Frontend ausgewählt bzw. verändert werden können.
- Berücksichtigt bei der späteren Topologieauswahl zusätzlich **Verbindungsstabilität, abgeleitet aus der Ausfallrate**. Bewertungsfenster, Ausfalldefinition und Gewichtung werden noch festgelegt; die Übersicht der Kriterien steht unter „Bestätigte Kriterien und Auswertungsziele“.
- **Lastverteilung als zusätzliches Ziel:** Ein wegen guter Verbindungseigenschaften häufig gewählter Partner kann durch die gebündelte Last zum Flaschenhals werden. Verkehr soll dann auf andere ausreichend zuverlässige Knoten umgeroutet werden, um den insgesamt zugestellten Nutzdatendurchsatz zu erhöhen. Im lastverteilenden Betrieb darf dafür von der reinen RSSI-Präferenz abgewichen werden; N und die erforderliche Erreichbarkeit bleiben einzuhalten. Version 1 kann den Fall mit zwei vorbereiteten Topologien prüfen; die automatische lastabhängige Auswahl folgt später.

### Frontend

- Erlaubt die Eingabe von Ereignissen bzw. deren Simulation.
- Ermöglicht Einstellungen einzelner Knoten, insbesondere der Sendeleistung und ihres Zufallsbereichs.
- Ermöglicht die Vorgabe der Partneranzahl N.
- Zeigt das Netz anhand der vom Backend gelieferten Verbindungsstruktur grafisch an.
- Zeigt in der ersten Version **RTT, RSSI und Zustellquote** sowie Platzhalter für **Durchsatz und BER**. Später lassen sich Kriterien für die Topologieauswahl einstellen.
- Ermöglicht die Einstellung des Intervalls einer periodischen **Pilotsequenz zur geplanten BER-Erfassung**, beispielsweise einmal pro Sekunde. Das genaue BER-Messverfahren bleibt technisch zu prüfen.
- Zeigt die **zeitliche Knotenverfügbarkeit als gestapeltes Flächendiagramm**: Jeder verfügbare Knoten trägt 1 bei, jeder als nicht verfügbar erkannte Knoten 0. Die Oberkante zeigt die Anzahl verfügbarer Knoten, die Fläche die aufsummierte verfügbare Knotenzeit.
- Zeigt den **zeitlichen Nutzdatendurchsatz als gestapeltes Flächendiagramm**: Jeder Ursprungsknoten trägt seinen am Master empfangenen Nutzdatenstrom bei. Die Oberkante zeigt den Gesamtstrom, die Fläche die insgesamt empfangene Nutzdatenmenge. Ohne belastbare Durchsatzerfassung bleibt diese Darstellung nicht verfügbar.
- Verwendet in beiden Zeitdiagrammen **dieselbe Zeitachse, eine feste Knotenreihenfolge und dieselben Knotenfarben**. Die übernommene Darstellung und ihre Messbedeutung sind in Abschnitt 2 erläutert.
- Zeigt für **jeden vollständigen Ast vom Endknoten bis einschließlich Master** Durchsatz und BER pro Station als Balkendiagramme. Beide Größen erhalten getrennte Skalen; Farben und Messrichtungen bleiben eindeutig. Die bestätigte Vorschau und die Zuordnung von TX, RX und BER stehen ebenfalls in Abschnitt 2.
- **Unterer Diagrammbereich mit Tabs:** Die Grafik **„Gesamtgoodput im Zeitverlauf“** und die weiteren Auswertungen teilen sich einen Darstellungsbereich. Eine sichtbare Tab-Leiste nach dem Vorbild von Browser-Tabs schaltet zwischen den Ansichten um. Die Zuordnung und das Verhalten sind in Abschnitt 2 festgehalten.

### Bestätigte Kriterien und Auswertungsziele

Die folgenden Kriterien gehören zur späteren Topologieauswahl bzw. ihrer Bewertung. Der Nutzer soll im Frontend festlegen können, welche davon berücksichtigt werden. Die konkrete Zielfunktion, Prioritäten, Mindestanforderungen, Normalisierung und Gewichte sind weiterhin offen; die feste erste Testversion erhält dadurch keinen bereits implementierten Mehrkriterienoptimierer.

| Kriterium | Gewünschtes Ziel | Stand |
|---|---|---|
| **RTT** | Geringe Hin-und-zurück-Laufzeit. Direkte Link-RTT und Ende-zu-Ende-RTT getrennt behandeln. | Für Version 1 vorgesehen; Messparameter noch zu konkretisieren. |
| **RSSI** | Ausreichend starke Verbindungen; im reinen RSSI-Vergleichsmodus stärkere verfügbare Kandidaten bevorzugen. | Gerichtete Originalmesswerte erhalten; gemeinsame Linkbewertung noch festzulegen. |
| **Zustellquote** | Hoher Anteil eindeutig zugestellter Pakete. | Für Version 1 vorgesehen; Messfenster und Bezugszähler festlegen. |
| **Verbindungsstabilität** | Wenige Verbindungsabbrüche und kurze Ausfallzeiten. Die Bewertung wird aus der Ausfallrate abgeleitet. | Als zusätzliches Kriterium bestätigt; Ausfallverfahren, Beobachtungsfenster und Kostenabbildung offen. |
| **Nutzdatendurchsatz / Goodput** | Viele tatsächlich am Ziel zugestellte Nutzdaten pro Zeit. | Belastbare Erfassung folgt später; bis dahin nicht verfügbar. |
| **Lastverteilung** | Flaschenhälse entlasten und ausreichend zuverlässige Alternativen nutzen, um den Gesamtnutzdatendurchsatz zu verbessern. | Als Ziel aufgenommen; Lastmeldungen, Reserven und Umschaltschwellen offen. |
| **BER** | Geringer Anteil fehlerhafter Bits auf einer ausdrücklich definierten Empfangsebene. | Messverfahren und Zugriff auf fehlerhafte Bits offen; Anzeige bleibt bis dahin Platzhalter. |

**Einzuhaltende Bedingungen:** Höchstens N aktive direkte Partner pro Knoten, gültige Freigaben und geforderte Wege zum Master einschließlich der nötigen Rückwege. Mindestens ein Partner ist anzustreben, soweit physische Kandidaten und die Kapazitätsgrenzen beider Enden dies zulassen. Unlösbare Anforderungen werden gemeldet; N wird nicht still erhöht. Topologieauswahl und anschließende Pfadberechnung bleiben getrennte Schritte. Die zeitliche Netzverfügbarkeit aus Abschnitt 2 dient als zusätzliche Gesamtbewertung.

**Verbindlich ergänztes Kriterium, Auswertungsverfahren noch als Vorschlag:** Die Ausfallrate kann als **Zahl erkannter Verbindungsabbrüche / bekannte Beobachtungsdauer**, beispielsweise in Abbrüchen pro Minute, erfasst werden. Ergänzend sind Ausfallzeitanteil und Wiederherstellungsdauer zu betrachten: Ein einziger langer Ausfall darf nicht wegen seiner niedrigen Abbruchzahl als besonders stabil gelten. Ein einzelner verlorener Prüfdatensatz ist noch kein Verbindungsabbruch. Die noch festzulegende Ausfallerkennung muss zeitlich bestätigt sein und wiederholte erfolglose Prüfungen während desselben Ausfalls als einen Vorgang behandeln.

**Datengrundlage für Stabilität:** Bestätigte Linkzustände mit Zeit- und Richtungsbezug auswerten. Unbeobachtete Zeiträume bleiben unbekannt; eine neue oder kaum beobachtete Verbindung erhält nicht automatisch die beste Bewertung. Geplante Freigabeänderungen werden von ungeplanten Kontaktverlusten unterschieden, simulierte Fehler entsprechend gekennzeichnet. Das Backend kann die Statistik aus den Zustandsverläufen ableiten; zusätzliche Knoten-Zähler sind gegebenenfalls ein späterer Schemaentwurf. Die ESP32 wählen dadurch weiterhin keine eigenen Partner oder Topologien. Knotenerreichbarkeit über einen gesamten Pfad und Stabilität einer einzelnen Verbindung sind unterschiedliche Auswertungen.

### Ergaenzte Festlegungen aus der gemeinsamen Konzeptbesprechung

Die folgenden Punkte sind vom Nutzer bestätigt und beschreiben die erste Testversion sowie ausdrücklich bezeichnete spätere Ausbaustufen:

- **Nachbarzahl und Auswahl, präzisiert am 24.11.2026:** Mindestens ein direkter Partner, solange physikalisch möglich; höchstens **N direkte aktive Nachbarn**, bevorzugt die stärksten nach RSSI. N selbst ist keine geforderte Exaktzahl. Die RSSI-Liste darf mehr als N Geräte enthalten. Noch festzulegen ist, ob eine gerichtete Beziehung oder eine beidseitig bestätigte Verbindung als ein Nachbar zählt; empfohlen wird weiterhin die beidseitig bestätigte Verbindung.
- **Master als PC-Software:** Die nächste Netzsimulation verwendet zunächst einen Software-Master auf dem PC. Ein physischer ESP32-Master ist dafür nicht erforderlich; die Hardwareanbindung folgt später.
- **Zwei vollständige Topologien:** Das Backend speichert zwei komplette Topologien mit den vorgesehenen Nachbarschaften. Das Frontend wählt die Zieltopologie; der Master verteilt sie an die Knoten. Gemeint sind zwei Netzstrukturen, zwischen denen gewechselt wird. Periodische Statusmeldungen erfassen die tatsächlich bestätigten Nachbarschaften. Solltopologie und beobachtete Topologie werden getrennt geführt.
- **Wiederverbindung:** Ein Knoten ohne Netzverbindung versucht wiederholt, mindestens einen anderen Knoten zu erreichen. Welche Kontakte dafür freigegeben sind und wann ein Ausfall angenommen wird, wird in Abschnitt J als Vorschlag präzisiert.
- **Sicherer Wechsel und statischer Rückfall in Version 1:** Eine neue Konfiguration wird erst aktiv, wenn die betroffenen Knoten sie erhalten und bestätigt haben. Bei einem Fehler sollen alle Knoten auf eine fest gespeicherte Rückfalltopologie zurückfallen. Diese entspricht zunächst dem ursprünglichen Startnetz und wird im laufenden Versuch nicht automatisch neu ausgewählt. Rückfallfrist und Verhalten bei teilweise aktivierter Konfiguration müssen noch festgelegt werden.
- **Spätere Ausbaustufe des Rückfalls:** Die „beste“ Topologie soll in periodischen Zeitabständen als Rückfalltopologie bestimmt werden. Bewertungskriterien, Kandidatenmenge und Zeitintervall werden noch festgelegt. Dieser periodisch aktualisierte Rückfall ist für eine spätere Version vorgesehen.
- **Messwerte in Version 1:** Das Frontend stellt RTT, RSSI und Zustellquote dar. Durchsatz und BER erscheinen als ausdruecklich nicht verfuegbare Platzhalter, bis belastbare Messverfahren umgesetzt sind.
- **Pilotsequenz für BER:** Für die spätere BER-Erfassung soll periodisch eine bekannte Pilotsequenz gesendet werden. Das Intervall ist im Frontend variabel; **eine Sekunde** ist ein Beispielwert. Eine Pilotsequenz allein löst die Frage nach dem Zugriff auf fehlerhafte Empfangsbits noch nicht; siehe Abschnitt K.
- **Optimierung spaeter:** In einer spaeteren Ausbaustufe soll das Backend aus den Verbindungstabellen eine Topologie erstellen. Dijkstra ist danach fuer die Pfadberechnung vorgesehen; die Topologieauswahl ist ein eigener vorgelagerter Schritt.

**Klärung zur Initialisierung:** Gemeint ist ein festes Startnetz, das vor Beginn der Messungen bekannt ist. Die Knoten erhalten daraus ihre vorgesehenen Nachbarn und den Weg zum Master. In Version 1 dient diese fest gespeicherte Startkonfiguration zugleich als unverändertes Rückfallziel, auch wenn im Frontend auf die andere Betriebstopologie gewechselt wird. Erst in einer späteren Version wird das Rückfallziel periodisch anhand noch festzulegender Kriterien aktualisiert.

### Präzisierung: RSSI-Auswahl, Masterrichtung und Weiterleitung

**Zuständigkeit, verbindlich präzisiert:** Das Backend entscheidet anhand der vollständigen Messberichte über Partner und Topologie. Der Master verteilt die ausgewählte Konfiguration. Ein ESP32 misst und meldet, setzt zugewiesene Partner/Routen um und bestätigt ihren tatsächlichen Zustand. Er wählt weder eigene Top-N-Kandidaten noch verwirft er Messdaten wegen N. Eine lokale Prüfung der empfangenen Konfiguration auf technische Umsetzbarkeit ist keine eigenständige Nachbarauswahl. Die zentrale Berechnung des Browsermodells bildet diese Backendrolle ab, keine verteilte ESP32-Entscheidung.

**Messumfang:** Neben RSSI werden insbesondere direkte RTT sowie erwartete und eindeutig empfangene Prüfpakete zur Zustellquote erfasst. Das gilt auch für noch nicht als Betriebspartner zugewiesene Geräte, soweit beidseitige Messung möglich und vom Master geplant ist. Dafür werden kurze Messkontakte von aktiven Weiterleitungspartnerschaften getrennt. Aus einem nur einseitigen Empfang folgt keine RTT; der Wert bleibt dann `null` mit Grund. Durchsatz/Goodput und BER bleiben bis zur jeweiligen belastbaren Umsetzung ausdrücklich nicht verfügbar. N begrenzt die aktiven Betriebspartner, nicht die Messliste oder die zentral geplanten Messkontakte.

**Schlanker Messbericht:** `active_neighbors` entfällt als separates Pflichtfeld. Der Master kennt die von ihm verteilte Sollkonfiguration. Falls der tatsächliche Verbindungszustand gemeldet werden soll, erfolgt das getrennt als `link_status` bzw. in einer Konfigurationsantwort; daraus entsteht keine lokale Auswahlbefugnis. Die allgemeine Messliste heißt `link_measurements` statt der bisherigen engeren Bezeichnung `rssi_neighbors`.

**Bestätigt:** Die Nachbarzahl beschreibt direkte Verbindungen. Ein Netz mit N = 2 darf beispielsweise die Kette `M–A–B–C–D` bilden; innere Knoten haben je zwei direkte Partner. Die Kette wird durch N nicht auf zwei Sprünge begrenzt. `hop_limit` ist davon unabhängig eine vorgeschlagene Sicherung einzelner Nachrichten gegen endlose Weiterleitung bei Schleifen. Es ist keine Topologievorgabe und wird nicht aus N abgeleitet.

**Bestätigt:** Alle in der lokalen RSSI-Liste enthaltenen ESP32 werden mit ihren Empfangspegeln gemeldet. Ein nur hörbares Gerät belegt dadurch noch keinen aktiven Partnerplatz. Die Rangfolge ist absteigend: −50 dBm ist stärker als −80 dBm. Die vollständige Messliste bleibt von zugewiesenen Partnern und Routingvorgaben getrennt; tatsächliche Verbindungszustände werden bei Bedarf über `link_status` bzw. Konfigurationsantworten gemeldet. Ein zusätzliches Pflichtfeld `active_neighbors` wird dadurch nicht wieder eingeführt.

**Ergänztes Ziel zur Lastverteilung:** RSSI bleibt ein Qualitäts- und Auswahlkriterium. Für den Lastverteilungstest wird zusätzlich die Auslastung von Knoten und Pfaden berücksichtigt: Der stärkste Partner muss nicht den höchsten Gesamtdurchsatz ermöglichen. Der reine RSSI-Modus bleibt ein Vergleichsfall. Schwellwerte, zulässige Qualitätsuntergrenzen und Regeln für automatische Umleitungen sind noch festzulegen; der [konkrete Flaschenhalstest](PHYSISCHER_NETZBETRIEB_UND_EFFEKTE.md#51-testfall-guter-verbindungspartner-wird-zum-flaschenhals) beschreibt Aufbau und Erfolgskriterium.

**Vorschlag zur Umsetzung, noch nicht entschieden:** Bei gegenseitig bestätigten Partnerschaften müssen Kapazität und Freigabe beider Enden zusammenpassen. Für eine gemeinsame Bewertung bietet sich der schlechtere RSSI beider Richtungen an; die gerichteten Originalmesswerte bleiben gespeichert. Die Auswahl soll vermeidbare Isolation verhindern und die geforderte Master-Erreichbarkeit berücksichtigen, bevor verbleibende Plätze nach RSSI belegt werden. Unabhängig gewählte lokale Top-N-Listen garantieren diese Eigenschaften nicht. Auch ein physisch hörbarer Partner garantiert noch keine zulässige Lösung: Bei einem Stern aus drei Blättern und einem Zentrum mit N = 2 kann nicht jedes Blatt zugleich einen Partner bekommen. Ein solcher Konflikt muss gemeldet werden; N darf nicht still erhöht werden.

**Bestätigte Trennung der Betriebsarten:** Zwei feste Topologien bleiben wählbare reproduzierbare Testszenarien. Sie garantieren keine jederzeit stärkste Auswahl aus allen hörbaren Kandidaten. Daneben gilt für das automatisch gebildete RSSI-Netz die ergänzte Nachbaranforderung. Im Browsermodell gibt es dafür einen eigenen lokalen Modus; ein PC-Master mit echtem Nachrichtenprotokoll wird erst im nächsten Schritt erstellt.

**Berichtsstruktur als Entwurf:** Jeder Knoten erzeugt einen eigenständigen Ursprungsbericht. Er kennt seine aktiven Nachbarn und mindestens den konfigurierten nächsten Hop zum Master, sobald ein gültiger Pfad existiert. Der letzte Sender eines empfangenen Pakets ist eine getrennte Transportangabe. Einen Bericht des vorherigen Weiterleiters rekursiv einzubetten ist für die Weiterleitung nicht erforderlich und würde in verzweigten Netzen keine eindeutige Struktur bilden. Ein konkreter flacher Strukturvorschlag und ein Beispiel für Ursprung/Weiterleiter stehen in [Schnittstellen und Netzsimulation, Abschnitt 4.9](SCHNITTSTELLEN_UND_NETZSIMULATION.md#49-rssi-liste-nachbarn-und-berichtskette).

## 2. Grafische Übersicht

![Übersicht der drei Komponenten und des Regelkreises](images/netzkonzept.svg)

Die Knotenanzahl und die gezeichneten Kanten sind nur ein Beispiel. Grün zeigt die Meldung einer Tabelle über einen Zwischenknoten zum Master. Die Grafik legt weder konkrete Partner noch eine feste Knotenzahl oder ein Funkprotokoll fest. Die Rückverteilung neuer Routen zeigt den beabsichtigten Ablauf; das zugehörige Protokoll ist noch offen.

### Frontend: Unterer Diagrammbereich mit Tabs

**Als Darstellungsanforderung bestätigt:** Im unteren Bereich des Frontends wird jeweils eine Auswertungsansicht angezeigt. Die in der Dashboard-Vorschau gezeigte Grafik **„Gesamtgoodput im Zeitverlauf“** ist eine dieser Ansichten. Über eine dauerhaft sichtbare Tab-Leiste oberhalb des Bereichs lassen sich die anderen Darstellungen auf derselben Fläche öffnen, ähnlich dem Wechsel zwischen Browser-Tabs.

| Tab | Inhalt |
|---|---|
| **Gesamtgoodput** | Gesamtgoodput im Zeitverlauf mit Referenzphase, Umschaltphase und Lastverteilung; Kennzeichnung des Umleitungszeitpunkts. |
| **Verfügbarkeit & Nutzdaten** | Die beiden zusammengehörigen gestapelten Flächendiagramme für Knotenverfügbarkeit und Nutzdatendurchsatz mit derselben Zeitachse und Knotenfarbzuordnung. |
| **Astvergleich** | Durchsatz- und BER-Balkendiagramme entlang der vollständigen Äste bis zum Master; beide Messgrößen behalten ihre getrennten Skalen. |
| **Linkmetriken** | Die vorgesehenen Detaildarstellungen für RTT, RSSI und Zustellquote des ausgewählten Knotens bzw. Links. |

- Der aktive Tab ist eindeutig hervorgehoben. Die Tab-Leiste ist per Maus, Touch und Tastatur bedienbar; bei geringem Platz können die Tabs horizontal gescrollt werden.
- Ein Tab-Wechsel verändert ausschließlich die Darstellung. Er startet weder eine neue Messung noch einen Topologiewechsel und setzt den laufenden Versuch nicht zurück. Messdatenerfassung und Historien werden unabhängig vom sichtbaren Tab fortgeführt.
- Gewählter Zeitraum, Referenz-/Vergleichslauf und die jeweils passende Knoten-, Link- oder Astauswahl bleiben beim Wechsel erhalten. Gemeinsame Zeitfenster und Knotenfarben werden konsistent verwendet.
- Netztopologie, Versuchssteuerung und Ergebniskennzahlen außerhalb des unteren Diagrammbereichs bleiben sichtbar. Die vorhandenen Diagrammvorschauen zeigen die Inhalte der jeweiligen Tabs, nicht die Anforderung, alle Auswertungen gleichzeitig nebeneinander anzuzeigen.
- Nicht verfügbare Messgrößen bleiben im zugehörigen Tab mit Begründung erkennbar; fehlende Durchsatz- oder BER-Erfassung wird nicht durch Beispielwerte ersetzt.

### Frontend: Zeitdiagramme für Verfügbarkeit und Nutzdatendurchsatz

**Als Darstellungsanforderung übernommen am 24.11.2026:** Die beiden folgenden Zeitdiagramme gehören zum Frontend-Konzept. Die Grafik zeigt synthetische Beispieldaten und legt keine tatsächlichen Messwerte, feste Knotenzahl oder bereits implementierte Durchsatzerfassung fest.

![Frontend-Entwurf: zeitliche Knotenverfügbarkeit und Nutzdatendurchsatz als gestapelte Flächendiagramme mit gleichbleibenden Knotenfarben](images/verfuegbarkeit-datenverkehr-vorschau.png)

[Skalierbare Fassung der Zeitdiagramme](images/verfuegbarkeit-datenverkehr-vorschau.svg).

#### Zeitliche Knotenverfügbarkeit

- **X-Achse:** Zeit seit Versuchsbeginn in Sekunden; bei längeren Versuchen entsprechend passend beschriften.
- **Y-Achse:** Summe der verfügbaren Netzknoten. Jeder dargestellte Knoten hat einen binären Beitrag: **1 = Master erreichbar**, **0 = nach dem festgelegten Ausfallverfahren nicht verfügbar**. Eine lediglich lokale Nachbarschaft ohne nutzbaren Masterpfad genügt nicht für den Wert 1.
- **Knotenbeiträge:** Pro Knoten ein Farbbereich. Bei Verfügbarkeit beträgt seine Höhe genau 1; bei Nichtverfügbarkeit entfällt sein Beitrag. Die Farben stammen aus einer unterscheidbaren Farbskala und bleiben über die Zeit und zwischen beiden Diagrammen gleich zugeordnet.
- **Gesamtsumme:** Die obere Begrenzung der gestapelten Flächen zeigt die Zahl gleichzeitig verfügbarer Knoten. Zustandswechsel werden als Stufen dargestellt; zwischen 0 und 1 werden keine vermeintlichen Zwischenzustände interpoliert.
- **Fläche unter dem Graphen:** Summe der verfügbaren Zeiten aller dargestellten Knoten, in **Knoten·Sekunden**. Bei vollständig beobachteter, unveränderter Knotenmenge ergibt die Division durch Knotenzahl × Beobachtungsdauer die mittlere Netzverfügbarkeit im Zeitfenster.
- **Beobachtungsumfang:** Das genehmigte Beispiel zeigt neun Netzknoten; der Master dient als Bezugspunkt und wird nicht mitgestapelt. Die tatsächlich ausgewertete Knotenmenge und die Rolle des Masters müssen in der Darstellung benannt sein.

**Datenqualität:** Fehlende oder veraltete Berichte beweisen für sich allein keinen physischen Knotenausfall. Das Backend muss aus dem noch festzulegenden Ausfallverfahren einen Zustand ableiten. Bis dahin bzw. bei unzureichender Beobachtung bleibt der Zustand **unbekannt** und wird als solcher gekennzeichnet. Unbekannte Zeitabschnitte dürfen nicht stillschweigend als 0 oder 1 integriert werden; eine unvollständige Gesamtauswertung muss ihre Datenabdeckung kenntlich machen. Ausfallfrist und Abtastintervall bleiben festzulegen.

#### Zeitlicher Nutzdatendurchsatz

- **X-Achse:** Dieselbe Zeitachse und dasselbe ausgewählte Zeitfenster wie bei der Knotenverfügbarkeit.
- **Y-Achse:** Am Master empfangene Nutzdaten pro Zeit, beispielsweise in **kbit/s**. Die Einheit wird ausdrücklich angezeigt.
- **Knotenbeiträge:** Pro Ursprungsknoten der tatsächlich empfangene Nutzdatenstrom. Knotenfarben und Stapelreihenfolge entsprechen dem Verfügbarkeitsdiagramm. Ein verfügbarer Knoten darf auch einen Datenstrom von 0 haben, wenn er keine Nutzdaten sendet.
- **Gesamtsumme:** Die Oberkante zeigt die Summe aller dargestellten Ursprungsknotenströme. Der Verkehr wird dem ursprünglichen Sender zugeordnet; Zwischenknoten erzeugen durch Weiterleitung keinen weiteren Beitrag desselben Pakets.
- **Messdefinition:** Für dieses Diagramm werden eindeutig und vollständig empfangene Nutzdaten gezählt. Wiederholungen, Duplikate, Paketköpfe, Messproben, Pilotsequenzen und Steuerpakete zählen nicht erneut bzw. nicht als Anwendungsnutzdaten. Damit zeigt das Diagramm **Goodput**, nicht die gesamte Funkkanalbelegung oder die zusätzliche Weiterleitungslast eines Relais.
- **Fläche unter dem Graphen:** Insgesamt empfangene Nutzdatenmenge, bei einer Rate in kbit/s zunächst in kbit; eine Umrechnung in Mbit oder Byte muss mit passender Einheit erfolgen.
- **Nicht verfügbare Messung:** Solange Nutzdatenzähler, Messfenster und Erfassung nicht belastbar definiert und umgesetzt sind, bleibt die Durchsatzgrafik ein Platzhalter. Fehlende Daten werden als Lücke bzw. nicht verfügbar dargestellt. Der Wert 0 bezeichnet einen tatsächlich erfassten Nullstrom, nicht eine fehlende Messung. Synthetische Daten müssen als Simulation gekennzeichnet sein.

**Benötigte Daten für die spätere Umsetzung:** Das Backend liefert je Knoten den zeitbezogenen Verfügbarkeitszustand mit Datenqualität sowie die Zahl eindeutig am Master empfangener Nutzdatenbytes und die zugehörige Messdauer. Beide Zeitreihen erhalten Ursprungsknoten-ID, Zeit- bzw. Messfensterbezug und Datenherkunft. Der konkrete Nachrichtenvertrag, die Aktualisierungsintervalle und die Behandlung unvollständiger Fenster bleiben auszuarbeiten. Die erste Version mit RTT, RSSI und Zustellquote erhält dadurch keine vorgetäuschten Durchsatzmesswerte.

### Frontend: Durchsatz und BER je Knoten entlang vollständiger Äste

**Als Darstellungsanforderung bestätigt:** Die Astansicht ergänzt die beiden Zeitdiagramme. Für jeden vollständigen Ast werden die Knoten in der Reihenfolge **Endknoten → Zwischenknoten → Master** dargestellt. Durchsatz und BER erscheinen als nebeneinanderliegende Balkendiagramme mit eigenen Einheiten und Skalen. Die Knotenfarben entsprechen den Zeitdiagrammen; der in der Astansicht zusätzlich dargestellte Master erhält eine feste eigene Farbe.

![Bestätigter Frontend-Entwurf: Balkendiagramme für Nutzdatenstrom und BER je Knoten entlang dreier vollständiger Äste bis zum Master](images/ast-durchsatz-ber-vorschau.png)

[Skalierbare Fassung der Ast-Balkendiagramme](images/ast-durchsatz-ber-vorschau.svg).

Das Beispiel zeigt die drei Äste des festen Startbaums: **K7 → K4 → K1 → Master**, **K8 → K5 → K2 → Master** und **K9 → K6 → K3 → Master**. Knotenzahl und Werte sind Beispiele; insbesondere die BER-Werte sind synthetische Illustrationen, keine Funkmessungen oder aus Paketverlust berechneten Werte.

#### Zuordnung von Ast, Datenstrom und Messfenster

- Ein Ast bezeichnet hier einen vollständig zugewiesenen Pfad eines betrachteten Endknotens bis zum Master. Bei Querlinks wird der tatsächlich betrachtete Routingpfad benannt; es werden nicht ungeprüft alle theoretisch möglichen Wege als Äste aufgezählt.
- Ursprungsknoten, geordnete Knotenfolge, Konfigurations-/Routingversion und Messfenster werden gemeinsam angegeben. Bei einem Pfadwechsel sind Werte unterschiedlicher Pfade getrennt zuzuordnen.
- Pro Ast wird **derselbe Nutzdatenstrom des Endknotens** an den einzelnen Stationen verfolgt. Eigene Nutzdaten eines weiterleitenden Zwischenknotens werden nicht in diesen Ursprungsstrom gemischt.
- Ein gemeinsam genutzter Knoten, insbesondere der Master, darf in mehreren Astansichten erscheinen. Diese Darstellungen sind Vergleiche entlang von Pfaden; die Balken werden nicht zu einem vermeintlichen Gesamtnetzdurchsatz addiert.

#### Durchsatz-Balken

- **X-Achse:** Alle Stationen des Asts, einschließlich Endknoten und Master, in Weiterleitungsrichtung.
- **Y-Achse:** Nutzdatenstrom je Station, beispielsweise in kbit/s, bezogen auf das ausgewiesene Messfenster.
- **Endknoten:** Gesendeter Nutzdatenstrom des Ursprungsknotens, ausdrücklich als **TX / Start** beschriftet. Dieser angebotene Strom ist noch keine Bestätigung der Zielzustellung.
- **Zwischenknoten und Master:** Eindeutig empfangener Nutzdatenstrom desselben Ursprungs, jeweils mit **RX von Vorgängerknoten** beschriftet. Wiederholungen und Duplikate werden nicht erneut gezählt.
- Die Werte können zeigen, an welcher Stelle Nutzdaten verloren gehen oder sich zurückstauen. Für eine belastbare Interpretation müssen Messfenster, Pufferung und Bezugszähler bekannt sein. Die Beispielgrafik legt keine allgemeingültige Beziehung zwischen BER und Durchsatz und keine zwingend fallende Balkenfolge fest.

#### BER-Balken

- **X-Achse:** Dieselbe geordnete Stationsfolge wie beim Durchsatzdiagramm.
- **Y-Achse:** Fehlerhafte / verglichene Bits; die Skalierung wird angegeben, beispielsweise **×10⁻⁴**. Durchsatz und BER teilen sich keine gemeinsame Werteskala.
- Ein BER-Balken gehört zum **eingehenden Hop am jeweiligen Empfänger**. Beispiel: Bei K4 wird K7 → K4 bewertet; beim Master wird der jeweilige letzte Hop des betreffenden Asts bewertet.
- Der Endknoten erzeugt den betrachteten Strom und besitzt dafür keinen eingehenden Hop. An dieser Station steht daher **nicht verfügbar**, statt einen erfundenen Nullwert oder einen beliebigen Gegenrichtungswert anzuzeigen.
- Hop-BER-Werte werden weder aufaddiert noch als gemessene Ende-zu-Ende-BER ausgegeben. Empfangsebene, Pilot-/Musterkennung, verglichene Bitzahl, Fehlerzahl und Messfenster müssen zur Messung gehören.
- Ohne belastbares BER-Verfahren bleiben die Balken nicht verfügbar. Ein ausgefallenes Pilotpaket liefert keine bekannte Bitfehlerzahl und wird separat als Paketverlust erfasst. Die Grenzen der geplanten periodischen Pilotsequenz aus Abschnitt K gelten weiterhin.

**Benötigte Daten für die spätere Umsetzung:** Je Ast und Station werden Pfadzuordnung, Ursprung, eigener Knoten, Vorgängerknoten, TX-/RX-Rolle, eindeutige Nutzdatenzähler und Messdauer benötigt. Für BER kommen Empfangsrichtung, Referenzfolge und Bitvergleichszähler samt Empfangsebene hinzu. Das Backend führt die Berichte zusammen; das Frontend stellt die zugeordneten Werte dar. Die Bestätigung der Grafik entscheidet noch keine Feldgrößen, Transportdetails, Messintervalle oder ein technisches BER-Verfahren. Bis zur jeweiligen Umsetzung bleibt die erste Version bei den vereinbarten Platzhaltern.

## 3. Eigene Interpretationen und Herleitungen — noch nicht vereinbart

### Zentraler Regelkreis

**Interpretation:** Das System arbeitet in wiederkehrenden Runden:

1. **Initialisieren:** Vorgegebene Partner und erste Wege zum Master laden.
2. **Anfordern:** Master verteilt den Auftrag für eine Messrunde.
3. **Messen:** Knoten untersuchen ihre Nachbarschaft innerhalb des festgelegten Zeitraums.
4. **Melden:** Jeder Knoten sendet seine eigene Tabelle zum Master; dieser reicht sie weiter.
5. **Berechnen:** Backend aktualisiert den Graphen und berechnet anhand der GUI-Vorgaben neue Routen und gegebenenfalls Partner.
6. **Verteilen und aktivieren:** Backend sendet das Ergebnis zum Master; die betroffenen Knoten erhalten ihre Einstellungen.
7. **Wiederholen:** Nach Aktivierung folgt die nächste Messrunde.

**Herleitung:** Der bekannte Startweg löst das anfängliche Problem, dass Messberichte schon vor der ersten Optimierung zum Backend gelangen müssen. Nach einer Änderung muss dieser Steuerweg weiterhin nutzbar sein oder wiederhergestellt werden können.

### Drei unterschiedliche Arten von Beziehungen

**Interpretation:** Für ein eindeutiges Modell sind drei Ebenen nötig:

| Ebene | Bedeutung |
|---|---|
| **Hörbare bzw. messbare Nachbarn** | Knoten, von denen ein Gerät Funkpakete empfangen oder mit denen es Messungen durchführen kann. |
| **Erlaubte bzw. aktive Partner** | Die für den regulären Austausch freigegebenen Beziehungen; höchstens N aktive direkte Partner. |
| **Routing** | Die Auswahl, über welchen aktiven Partner eine Nachricht ihr Ziel erreichen soll. |

**Präzisierung:** Die RSSI-Liste umfasst alle darin erfassten hörbaren Geräte; nur aktive direkte Partner zählen gegen N. Ein hörbarer Knoten ist nicht automatisch ein erlaubter Weiterleitungspartner. Verfahren und Sendeplanung der Erkennung außerhalb bestehender Partnerschaften bleiben auszuarbeiten.

### Herkunft bleibt beim Weiterleiten erhalten

**Interpretation:** Eine Tabelle von Knoten C bleibt eine Tabelle von C, auch wenn A und der Master sie weiterleiten. Ursprungsknoten und letzter Weiterleiter sind unterschiedliche Angaben. Die Zuordnung per ID ist noch keine kryptografische Signatur.

### Messrichtung und Konfiguration gehören zusammen

**Herleitung:** Eine Messung von A nach B beschreibt zunächst diese Richtung. Die Gegenrichtung wird gesondert erfasst. Außerdem muss bekannt sein, welche Sendeleistung während der Messung galt; bei zufälligen Änderungen wären Messwerte sonst schwer vergleichbar.

### Dijkstra braucht einen bereits definierten Graphen

**Technische Einordnung:** Dijkstra bestimmt Pfade mit der kleinsten Summe von Kantengewichten in einem vorhandenen Graphen. Für den vorgesehenen Ansatz müssen daraus nichtnegative Kosten entstehen. Negative RSSI-Werte dürfen nicht unverändert als Dijkstra-Kosten verwendet werden. Die [NetworkX-Dokumentation zu Dijkstra](https://networkx.org/documentation/stable/reference/algorithms/generated/networkx.algorithms.shortest_paths.weighted.single_source_dijkstra.html) beschreibt die Pfadberechnung und ihre Gewichtung.

**Herleitung:** Die zusätzliche Aufgabe, aktive Partner unter einer N-Grenze auszuwählen und dabei die Erreichbarkeit des Masters zu erhalten, ist damit noch nicht definiert. „Bestes Netz“ braucht daher eine eigene Zielfunktion und eine Regel zur Auswahl der Kanten.

## 4. Vorschläge für die noch offenen Konzepte — nicht beschlossen

### A. Zunächst eine klare Grundvariante festlegen

**Teilweise inzwischen festgelegt:** N ist die maximale Zahl aktiver direkter Partner, mit mindestens einem Partner soweit physikalisch möglich und RSSI als Auswahlkriterium. Ob der Master dieselbe Grenze hat, ist ausdrücklich festzulegen. Eine neue Konfiguration soll nur übernommen werden, wenn die geforderten Wege zum Master bestehen. Nicht gleichzeitig erfüllbare Anforderungen werden als Konflikt gemeldet.

**Vorschlag für den Ablauf:** Erfasste RSSI-Kandidaten und aktive Partner getrennt sammeln, Kandidaten für die automatische Auswahl nach RSSI bewerten und anschließend die Routen in der gewählten Topologie festlegen. Die festen Testtopologien prüfen zunächst das Protokoll. Eine Umsetzung, die ausschließlich deren bereits erlaubte Partner meldet, erfüllt die ergänzte vollständige RSSI-Liste noch nicht.

### B. Messrunden koordinieren

**Vorschlag:** Der Master vergibt eine Messrunden-ID, Messdauer und aufeinanderfolgende Sendezeiten. Alle Knoten arbeiten innerhalb derselben Runde, senden aber nicht gleichzeitig sämtliche Prüfpakete. Dadurch lassen sich gegenseitige Belastung und fehlende Antworten besser einordnen.

**Vorschlag:** Beim Messen die Sendeleistung kurz konstant halten. Zufällige Leistungsänderungen zwischen den Runden ausführen und zu jeder Runde speichern: Bereich, gewählter Konfigurationswert, Änderungsintervall und Zufalls-Seed. Nur von der Hardware unterstützte Stufen verwenden. Ein Zufallswert ist eine Leistungsänderung; er erzeugt kein zusätzliches Störsignal. Die [Espressif-API zur Sendeleistung](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32/api-reference/network/esp_wifi.html#_CPPv425esp_wifi_set_max_tx_power6int8_t) beschreibt die Konfiguration des bisherigen Hardwareansatzes.

### C. Begriffe und Messwerte präzisieren

| Größe | Vorschlag |
|---|---|
| **Verbindungsstärke** | RSSI empfangener Prüfpakete in **dBm**; dB für Differenzen bzw. Verhältnisse. Mittelwert und Stichprobenzahl je Richtung speichern. |
| **Latenz** | Zunächst RTT einer Anfrage mit Antwort messen. Eine echte Einweglatenz erfordert ein zusätzliches Zeit-/Synchronisationskonzept. RTT/2 nicht als gemessene Einweglatenz ausgeben. |
| **Zustellung** | Sendungen, eindeutige Ziel-Empfänge und Antworten getrennt zählen; fehlende Rückantwort nicht automatisch als Verlust des Hinwegs behandeln. |
| **Durchsatz** | Zunächst gerichteten Goodput messen: eindeutig empfangene Nutzdatenbits pro Messdauer. Messungen einzelner Verbindungen und des gesamten Mehrsprungpfads getrennt betrachten. |
| **BER** | Bis zu einem belastbaren Messkonzept als **nicht verfügbar** führen; nicht aus Paketverlust schätzen. Eine Bitfehlersimulation gegebenenfalls als gesonderte Simulation kennzeichnen. |

Falls ESP-NOW beibehalten wird, bestätigt dessen MAC-Sendestatus keinen sicheren Empfang in der Zielanwendung. Die Empfangsschnittstelle stellt auch keinen vollständigen Strom beschädigter Funkbits zur BER-Auswertung bereit. Daraus folgt für diesen Ansatz: Eine echte Funk-BER ist über diesen Empfangspfad nicht belastbar ableitbar. Grundlage: [ESP-NOW-Sende- und Empfangsschnittstellen](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32/api-reference/network/esp_now.html).

### D. Routingkosten und Topologieauswahl getrennt entwickeln

**Vorschlag für die erste Routingversion:** Latenz als einziges Pfadkriterium verwenden. Eine Mindest-RSSI-Bedingung kann unbrauchbare Kanten ausschließen. Anschließend Dijkstra auf dem zulässigen Graphen ausführen.

**Ergänzung für das bestätigte Lastverteilungsziel:** Eine reine Latenz- oder RSSI-Auswahl genügt für den Flaschenhalstest nicht. Als späterer Ansatz kommen lastabhängige, nichtnegative Kosten und eine schrittweise Verlagerung einzelner Datenströme infrage; nach jeder Verlagerung wird die Last erneut bewertet. Dijkstra allein verteilt konkurrierende Ströme nicht automatisch kapazitätsgerecht und garantiert keine Maximierung des Gesamtdurchsatzes. Das konkrete Verfahren bleibt offen.

**Späterer Vorschlag:** Mehrere Kriterien zunächst auf vergleichbare, nichtnegative Kosten abbilden. Die GUI legt fest, ob ein Kriterium optimiert, nur als Mindestanforderung geprüft oder mit anderen gewichtet wird. Referenzwerte und Gewichte müssen sichtbar sein; fehlende Messwerte dürfen keine besonders guten Kosten erhalten.

**Offene Herleitung:** Der Engpass-Goodput eines Pfads ist keine Summe der Link-Goodputs. Auch „stärkster Pfad“ braucht eine Definition, etwa die Qualität der schwächsten Verbindung. Eine gewichtete Kostensumme wäre ein gewähltes Bewertungsmodell und kein Beweis für das global beste Netz. Dies gilt besonders bei zusätzlicher N-Grenze und gemeinsam genutztem Funkkanal.

**Vorschlag für die Graphenrichtung:** Für Knoten → Master und Master → Knoten getrennte Pfade berücksichtigen. Bei gerichteten Kanten kann die Sammlung von Wegen zum Master über eine Pfadberechnung vom Master im umgedrehten Graphen erfolgen. Der Rückweg folgt daraus nicht automatisch.

### E. Herkunft und Weiterleitung dokumentieren

**Vorschlag für einen späteren Bericht:** Mindestens `source_id`, `report_id`, `measurement_round`, Messzeitraum, Konfigurationsversion und Nachbarliste vorsehen. Je Nachbar Messrichtung, RSSI, RTT bzw. eindeutig benannte Latenzgröße, Stichprobenzahl und Erreichbarkeit angeben. Nicht erhobene Werte bleiben `null`; eine leere Liste ist von einem fehlenden Bericht zu unterscheiden.

**Vorschlag für Weiterleitung:** Ursprung und Inhalt erhalten; Weiterleitungsinformationen getrennt führen. Paket-ID, Duplikaterkennung und eine maximale Hopanzahl vorsehen. Bei Bedarf Nachrichten in kleinere Funkpakete zerlegen. Die übernommene Formatrichtung aus Abschnitt 5 verwendet CBOR über Funk und JSON an der seriellen Schnittstelle; das gemeinsame Datenmodell bleibt dabei erhalten.

**Falls Authentizität verlangt wird:** Die ursprüngliche Meldung zusätzlich authentifizieren oder digital signieren. Die genaue Bedeutung von „signiert“ und die Schlüsselverwaltung müssen dann gesondert festgelegt werden.

### F. Neue Routen kontrolliert aktivieren

**Vorschlag:** Jede Topologiekonfiguration erhält eine Version. Der Master verteilt sie zunächst über die bisher funktionierenden Wege. Die Knoten bestätigen den Empfang; danach folgt eine definierte Aktivierung und die Prüfung der neuen Nachbarschaften und Masterpfade. In Version 1 ist das Rückfallziel die **fest gespeicherte ursprüngliche Starttopologie**. In einer späteren Version soll eine periodisch ausgewählte „beste“ Topologie diese Rolle übernehmen. Das Rückfallverfahren und seine Fristen werden in Abschnitt J vorgeschlagen.

**Vorschlag:** Verbindungswerte über mehrere Runden glätten und eine Mindestverbesserung vor einem Wechsel verlangen. Dadurch kann verhindert werden, dass kleine Schwankungen ständig neue Routen auslösen. Fehlende bzw. zu alte Berichte erhalten einen eigenen Zustand; sie werden nicht als Messwert null interpretiert.

### G. Hardware- und Simulationsereignisse unterscheiden

**Vorschlag:** Die GUI benennt, ob ein Ereignis eine reale Änderung auslöst oder nur im Modell wirkt. Beispiele: unterstützte Sendeleistungsstufe setzen, Weiterleitung anhalten, eine Verbindung logisch sperren oder Paketverlust simulieren. Künstliche Verluste und künstliche Bitfehler bleiben im Ergebnis erkennbar.

### H. Geeignete Verfahren zur Topologieauswahl

**Einordnung:** Dijkstra loest die spaetere Pfadfrage innerhalb einer feststehenden Topologie. Fuer die Auswahl der Kanten bei einer Obergrenze N pro Knoten eignen sich mehrere Stufen:

1. **Erste Testversion - zwei gespeicherte Konfigurationen:** Die beiden festgelegten Topologien werden als versionierte Konfigurationen im Backend gespeichert und im Frontend auswaehlbar gemacht. Das ist reproduzierbar und erlaubt, Messung, Statusmeldung und sichere Aktivierung zu testen, bevor ein Optimierer hinzukommt.
2. **Einfacher automatischer Start - gewichteter Spannbaum mit Gradgrenze:** Fuer kleine Netze kann ein Minimum-Spanning-Tree-Ansatz eine zusammenhaengende Grundstruktur mit niedrigen Gesamtkosten liefern. Die Gradgrenze N muss dabei als Nebenbedingung eingehalten werden. Ein gewoehnlicher MST garantiert diese Grenze nicht; wenn keine zulaessige Loesung existiert, muss das Backend dies melden. Gradbegrenzte und ausfallsichere Topologieauswahl ist ein eigenes Optimierungsproblem, wie auch Arbeiten zu Funkmesh-Topologien mit Knotengradgrenzen zeigen ([Beispielstudie](https://doi.org/10.1177/1550147716668062)).
3. **Robustere Topologie - Redundanz als Nebenbedingung:** Falls ein einzelner Link- oder Knotenausfall das Netz nicht trennen soll, kann eine k-zusammenhaengende Topologie verlangt werden. Das braucht typischerweise mehr Nachbarschaften und kann bei kleinem N oder schlechter Funkreichweite unmoeglich sein.
4. **Mehrere Kriterien:** Fuer kleine Netze ist eine ganzzahlige Optimierung (z. B. ILP/CP-SAT) mit expliziten Variablen fuer ausgewaehlte Kanten, Gradgrenzen und Master-Erreichbarkeit gut nachvollziehbar. Fuer groessere Netze kann eine Heuristik Kanten schrittweise hinzufuegen oder tauschen und nach jedem Schritt Erreichbarkeit und N pruefen.

**Vorschlag fuer den spaeteren Optimierer:** Zuerst Bedingungen pruefen (Master-Erreichbarkeit, N, Mindest-RSSI, bestaetigte Kanten); danach unter den zulaessigen Topologien ein klares Ziel minimieren. Bei mehreren Zielen sind lexikografische Prioritaeten oft verstaendlicher als undokumentierte Gewichte: etwa zuerst alle Knoten anbinden, dann maximale RTT minimieren, danach Zustellquote verbessern. Gewichtete Summen brauchen Normalisierung und im Frontend sichtbare Gewichte.

Kein Verfahren kann eine Verbindung garantieren, wenn die Kandidatenkanten keine Topologie mit den Anforderungen zulassen. Das Backend sollte dann "keine zulaessige Topologie" samt verletzter Bedingung ausgeben.

### I. Erfassungsverfahren fuer spaetere Messgroessen

| Messgroesse | Verfahren | Darstellung und Grenze |
|---|---|---|
| **RTT** | Anfrage mit Sequenznummer senden; Empfaenger antwortet mit derselben Nummer; Zeit am Initiator messen. Fehlende Antwort nach Timeout als fehlgeschlagenen Versuch zaehlen. Pro Richtung und Messrunde mehrere Proben erfassen. | Median und optional p95 in ms; Probenzahl und Timeout-/Erfolgszahl. RTT enthaelt Funk-, Warteschlangen- und Antwortzeit und ist keine Einweglatenz. |
| **RSSI** | Empfangender Knoten liest den RSSI fuer jedes zuordenbare Pruefpaket und meldet ihn mit Sender-ID, Runde und Richtung. | dBm pro Empfangsrichtung; Median oder Mittelwert plus Stichprobenzahl und Streuung. RSSI ist Empfangspegel, keine direkte Masszahl fuer Paketzuverlaessigkeit. |
| **Zustellquote** | Sender uebermittelt nummerierte Pruefdatagramme. Empfaenger zaehlt eindeutige Sequenznummern; Duplikate separat. | Eindeutig empfangene / erwartete Pakete in Prozent, je Richtung und Messrunde. Genau angeben, ob MAC-Bestaetigungen oder Anwendungsbestaetigungen gezaehlt werden. ESP-NOW-MAC-Sendeerfolg garantiert keinen Empfang in der Zielanwendung. |
| **Durchsatz (Platzhalter)** | Spaeter nummerierte Nutzdatenpakete mit definierter Paketgroesse und Senderate ueber ein festes Zeitfenster senden. Am Empfaenger nur eindeutige, vollstaendige Nutzdaten zaehlen. | Zunaechst Goodput in bit/s: Nutzdatenbits am Ziel / Messdauer. Link-Goodput und Ende-zu-Ende-Goodput getrennt ausweisen; die Messlast beeinflusst das Funknetz. |
| **BER (Platzhalter)** | Periodische bekannte Pilotsequenz; Intervall im Frontend einstellbar, z. B. 1 s. Vergleich von erwarteter und empfangener Bitfolge auf einer ausdrücklich definierten Empfangsebene. | Fehlerhafte Bits / verglichene Bits samt Stichprobenumfang und Empfangsebene. Eine Funk-BER vor Fehlerkorrektur erfordert Zugriff auf die entsprechenden Bits. Der normale ESP-NOW-Anwendungsempfang liefert dafür keinen vollständigen fehlerhaften Bitstrom. Ausgefallene Pilotpakete werden separat als Verluste erfasst; siehe Abschnitt K. |

**Messrunden:** Alle Knoten sollten eine gemeinsame Runden-ID, Paketgroesse, Zahl der Pruefpakete und ein Zeitfenster erhalten. Sendeleistung und Topologiekonfiguration bleiben waehrend einer Runde konstant. Protokolliert werden Konfigurationsversion, Zeitpunkt, Richtung, Stichproben und fehlende oder abgelaufene Berichte.

**Quellenhinweise zu den Messverfahren:** ESP-NOW unterscheidet den MAC-Sendebericht von der Zustellung an die Anwendung und empfiehlt bei Bedarf ACKs und Sequenznummern ([ESP-IDF ESP-NOW-Dokumentation](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/network/esp_now.html)). Goodput zaehlt nuetzliche, am Ziel angekommene Daten und schliesst verlorene oder erneut gesendete Bits aus ([RFC 8238](https://www.rfc-editor.org/rfc/rfc8238.html)). Eine direkte BER-Messung setzt einen bekannten bzw. vergleichbaren Bitstrom voraus; die Anforderungen einer indirekten Schaetzung muessen als Annahmen dokumentiert werden ([ETSI EN 300 674-2-1, Anhang B.4.5](https://portal.etsi.org/Portals/0/TBpages/edithelp/Docs/Compared_versions/300500_300999/3006740201/EN%20300%20674-2-1v311_compared%20with%20previous%20version.pdf)).


### J. Wiederverbindung und Freigaberegel — Vorschlag, noch nicht beschlossen

**Begriff:** Bei einem möglichen ESP-NOW-Einsatz ist eine Verbindung eine von der Anwendung verwaltete und bestätigte Nachbarschaft. ESP-NOW selbst arbeitet verbindungslos. Wiederverbindung bedeutet hier, diese Nachbarschaft durch erneute Kontaktaufnahme und Bestätigung wieder als nutzbar einzustufen.

| Anlass | Vorgeschlagenes Verhalten |
|---|---|
| **Start oder Neustart eines Knotens** | Vorgesehene Nachbarn der gültigen Konfiguration kontaktieren. Beim Kaltstart ohne gültige aktuelle Konfiguration die gespeicherte Starttopologie verwenden. |
| **Bestätigter Nachbar antwortet nicht mehr** | Nach mehreren fehlenden Lebenszeichen bzw. einer Ausfallfrist die Kante als ausgefallen markieren und Kontaktversuche wiederholen. Ein einzelner Paketverlust löst noch keinen Topologierückfall aus. |
| **Keine bestätigte Nachbarschaft mehr** | Mit wiederholten, zeitlich versetzten Versuchen mindestens einen freigegebenen Nachbarn erreichen. Der andere Knoten muss selbst noch Kapazität nach N haben. |
| **Nachbarn erreichbar, aber kein Weg zum Master** | Zustand als „lokal verbunden, Master nicht erreichbar“ melden, soweit möglich. Zusätzlich den Masterpfad prüfen und reparieren; eine lokale Verbindung allein beweist keine Netzanbindung. Nach Ablauf einer festgelegten Frist das Rückfallverfahren auslösen. |
| **Wechsel zwischen den beiden Topologien** | Neue Beziehungen gezielt aufbauen und bestätigen. Das ist ein geplanter Konfigurationswechsel. Scheitern Verteilung, Aufbau oder Prüfung innerhalb der Frist, auf die ursprüngliche Starttopologie zurückfallen. |

**Ausfallerkennung:** Nachbarschaften über periodische Lebenszeichen oder bestätigte Prüfnachrichten überwachen. Beispiel für eine spätere Parametrisierung: Prüfung jede Sekunde, Ausfall nach drei aufeinanderfolgenden unbeantworteten Prüfungen. Diese Werte sind Vorschläge. Lokale Prüfungen und die Bestätigung der Master-Erreichbarkeit brauchen getrennte Fristen. Ein beim Backend fehlender Statusbericht ist zunächst „veraltet/unbekannt“ und beweist allein keinen Nachbarausfall.

**Freigaberegel bedeutet:** In der ersten Version enthält jede vollständige Topologie pro Knoten eine Liste erlaubter Nachbarn. Eine aktive Beziehung A–B darf nur entstehen, wenn beide Knoten sie in derselben Konfigurationsversion freigegeben haben, beide die Kontaktaufnahme bestätigen und die Nachbargrenze N eingehalten wird. Gleichzeitig laufende Kontaktversuche müssen freie Plätze reservieren, damit N nicht versehentlich überschritten wird. Eine Wiederverbindung zu einem bereits freigegebenen Nachbarn benötigt keine neue Einzelentscheidung des Backends: Die gespeicherte Topologie erteilt dafür bereits die Erlaubnis. Ein hörbarer fremder Knoten wird durch den Empfang einer Nachricht nicht automatisch Partner.

**Beispiel:** In Topologie A darf Knoten C nur mit A und D verbunden sein. C verliert beide Kontakte und versucht A und D erneut. Ein hörbarer Knoten B ist dadurch noch kein zulässiger Partner. Die Beziehung C–B darf erst nach einer vom Master verteilten und bestätigten Konfiguration entstehen, die sie für beide Enden erlaubt. So bleibt die im Frontend gewählte Topologie nachvollziehbar. Eine spätere automatische Notfallfreigabe wäre eine zusätzliche Betriebsart mit eigener Regelung.

**Wiederholungsstrategie:** Versuche mit begrenzter wachsender Wartezeit und kleinem Zufallsversatz wiederholen; nach Erreichen der maximalen Wartezeit weiter versuchen. Ein isolierter Knoten darf auf die bereits gespeicherten Freigaben zugreifen, da er für eine neue Genehmigung das Backend gerade nicht erreicht. Kann keiner dieser Nachbarn erreicht werden, bleibt er als isoliert gekennzeichnet. Eine physisch unterbrochene Funkstrecke wird durch wiederholte Kontaktversuche oder das Laden einer Topologie nicht garantiert wiederhergestellt.

**Rückfall aller Knoten in Version 1 — festes Ziel, vorgeschlagener Auslöser:** Die ursprüngliche Starttopologie muss auf jedem Knoten gespeichert und eindeutig als statisches Rückfallziel bezeichnet sein. Der Master kann erreichbare Knoten zum Rückfall auffordern. Damit auch abgetrennte Knoten zurückfallen können, braucht es zusätzlich einen lokalen Mechanismus, etwa eine befristete Freigabe für den Betrieb außerhalb der Starttopologie. Der Master erneuert diese Freigabe nur, solange alle erforderlichen Knoten ihre Teilnahme bestätigen; bei einem anhaltenden Fehler endet die Erneuerung für alle. Beim Ablauf wechseln die Knoten selbstständig zur gespeicherten Starttopologie. Dieser Vorschlag betrifft den Auslöser des Rückfalls; das Rückfallziel bleibt dabei statisch. Einen exakt gleichzeitigen Wechsel aller Geräte garantiert das Verfahren nicht. Ausfallfrist, Gültigkeitsdauer und Wiederaufnahme nach dem Rückfall bleiben festzulegen.

**Späterer Rückfall — bestätigte Zielrichtung:** Das Backend soll periodisch die nach noch festzulegenden Kriterien „beste“ Topologie als Rückfallziel bestimmen. Die Rückfalltopologie ist damit später ein regelmäßig aktualisierter gespeicherter Stand. Wie bewertet wird, welche Topologien zur Auswahl stehen und in welchem Intervall die Bewertung stattfindet, ist offen.

**Interpretation, noch nicht vereinbart:** Das periodische Intervall legt fest, wann das Rückfallziel neu bewertet wird. Der tatsächliche Rückfall wird weiterhin durch einen definierten Fehlerzustand ausgelöst. Ein automatischer Wechsel der laufenden Betriebstopologie bei jeder periodischen Bewertung ist daraus noch nicht abgeleitet.

**Vorschlag für die spätere Aktualisierung:** Eine neu ausgewählte Rückfalltopologie erhält eine eigene Version und wird über den Master an alle erforderlichen Knoten verteilt, geprüft, gespeichert und bestätigt. Erst danach wird sie gemeinsam als neues Rückfallziel freigegeben. Scheitert die Aktualisierung, bleibt das bisher bestätigte Rückfallziel gültig. Die im Betrieb aktive Topologie und die für einen Fehlerfall gespeicherte Rückfalltopologie werden getrennt geführt. So ist für einen Rückfall keine neue Berechnung und kein erreichbares Backend nötig. Ob die Topologie nach historischen oder aktuellen Messwerten bewertet und wie deren Alter berücksichtigt wird, bleibt zu entscheiden.

**Noch offen:** Während eines Topologiewechsels dürfen alte und neue Nachbarschaften zusammen die Grenze N nicht ungeklärt überschreiten. Es braucht entweder eine ausdrücklich genehmigte Übergangsregel oder einen Ablauf, der alte Kanten gezielt abbaut und neue aufbaut. Der Aufbau einer Prüfnachbarschaft, ihre Bestätigung und die Freigabe zur regulären Weiterleitung sind dabei unterschiedliche Schritte.

### K. Periodische Pilotsequenz für die geplante BER-Erfassung

**Festlegung des Nutzers:** Eine bekannte Pilotsequenz wird periodisch gesendet. Das Sendeintervall lässt sich im Frontend einstellen, beispielsweise auf **1 Sekunde**. In der ersten Version bleibt die BER-Anzeige ein Platzhalter, solange kein belastbares Messverfahren verfügbar ist.

**Vorschlag für den Ablauf:** Jeder teilnehmende Sender überträgt die Sequenz an seine freigegebenen Nachbarn. Zu jeder Übertragung gehören Sender-ID, Sequenznummer, Konfigurationsversion sowie eine Kennung für Muster oder PRBS-Seed und Länge. Der Empfänger erzeugt dieselbe Referenzfolge, richtet sie anhand der Kennung aus und vergleicht die verfügbaren Empfangsbits. Unterschiedliche Bitpositionen werden gezählt; über das Auswertefenster gilt **BER = fehlerhafte verglichene Bits / insgesamt verglichene Bits**. Empfangsrichtung, Sequenzlänge, Anzahl der Piloten und Auswertefenster werden mitgemeldet. Bei null vergleichbaren Bits bleibt der Wert nicht verfügbar.

**Technische Grenze:** Eine bekannte Folge ist Voraussetzung für einen Bitvergleich, schafft aber keinen Zugriff auf Funkbits, die der Empfänger oder Treiber bereits verworfen bzw. korrigiert hat. Der normale ESP-NOW-Empfang stellt Anwendungsdaten bereit; daraus lässt sich keine vollständige Funk-BER vor Fehlerkorrektur ableiten. Ein Vergleich ausschließlich erfolgreich zugestellter Nutzdaten beschreibt nur diese ausgewählte Menge auf Anwendungsebene. Ein fehlendes Pilotpaket ist ein Paketverlust mit unbekannter Zahl fehlerhafter Bits; es darf weder als null Bitfehler noch als vollständig fehlerhafte Bitfolge gezählt werden. Die konkrete Empfangsebene und eine geeignete Schnittstelle bzw. zusätzliche Messtechnik müssen deshalb vor der BER-Implementierung festgelegt werden. Siehe [ESP-NOW-Empfangsschnittstelle](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32/api-reference/network/esp_now.html#receiving-esp-now-data).

**Zeitplanung:** Pilotintervall, Lebenszeichenintervall, Statusmeldeintervall und BER-Auswertefenster sind getrennte Einstellungen. Eine Änderung des Pilotintervalls im Frontend verändert daher nicht automatisch die Ausfallerkennung. Pilotpakete der Knoten sollten zeitlich versetzt werden; Musterlänge und Intervall bestimmen die zusätzliche Messlast. Bei einer Konfigurationsänderung werden alte und neue Messfenster getrennt ausgewertet.

## 5. Datenformate, Nachrichten und gemeinsame Protokollregeln

Die folgende Formatrichtung und der Nachrichtenumfang wurden aus der gemeinsamen Besprechung übernommen. Nachrichtennamen sind Arbeitsnamen, das JSON-Beispiel veranschaulicht den Inhalt. Vollständige Schemas, Feldgrößen, Grenzwerte und der genaue Aktivierungsablauf sind noch festzulegen.

### Formate je Schnittstelle

**Grundentscheidung:** JSON zwischen Frontend, Backend und Master; CBOR für die Funkübertragung zwischen ESP32. Ein gemeinsames logisches Datenmodell beschreibt die Inhalte unabhängig von der Kodierung. Der Master setzt zwischen der Funkdarstellung und der seriellen JSON-Darstellung um. Die Herkunft einer Meldung bleibt beim Weiterleiten und Umkodieren erhalten.

| Format | Vorteile | Einschränkung | Einsatz im Konzept |
|---|---|---|---|
| **JSON** | Lesbar, gut protokollierbar und im Frontend einfach zu verarbeiten. | Feldnamen und Textdarstellung erhöhen die Nachrichtengröße; rohe Bytes benötigen eine vereinbarte Textdarstellung. | Frontend ↔ Backend sowie Backend ↔ Master. |
| **CBOR** | Kompakte Binärdarstellung strukturierter Daten, einschließlich roher Bytefolgen. | Zum Lesen ist ein Decoder nötig; Typen und Feldbedeutungen müssen trotz selbstbeschreibender Kodierung vereinbart werden. | Funknachrichten zwischen ESP32. |
| **Protocol Buffers** | Festes Schema, generierter Zugriffscode und Regeln zur Erweiterung von Nachrichten. | Zusätzliche Werkzeuge, Codegenerierung und Schemaorganisation. | Dokumentierte Alternative, falls das Protokoll später deutlich wächst. |
| **Eigenes Binärformat** | Genau kontrollierbare Feldgrößen und geringer Overhead bei kleinen, häufigen Nachrichten. | Feldgrößen, Byte-Reihenfolge, Erweiterungen und Validierung müssen selbst geregelt werden. Eine C-Struktur darf nicht ungeprüft als Speicherabbild verschickt werden. | Mögliche Alternative für besonders häufige Prüf- oder Pilotpakete; zunächst kein zweites allgemeines Funkformat erforderlich. |

JSON ist ein standardisiertes Textformat; CBOR unterstützt ein erweitertes JSON-artiges Datenmodell und wurde unter anderem für kompakte Implementierungen auf begrenzten Geräten entworfen. Protocol Buffers verwendet Schemas und generierten Code. Grundlagen: [JSON, RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html), [CBOR, RFC 8949](https://www.rfc-editor.org/rfc/rfc8949.html), [Protocol Buffers](https://protobuf.dev/overview/).

**Serielle Rahmung:** Ein kompaktes UTF-8-JSON-Objekt pro Zeile, abgeschlossen mit einem Zeilenumbruch. Maximal zulässige Nachrichtenlänge festlegen; unvollständige oder ungültige Zeilen verwerfen bzw. als Protokollfehler behandeln. Rohe Debugausgaben dürfen nicht mit Protokollnachrichten vermischt werden. Diagnosen erhalten einen eigenen Nachrichtentyp oder einen getrennten Ausgabekanal. Die Zeilenrahmung gilt für die serielle Schnittstelle; der Transport zwischen Frontend und Backend ist noch festzulegen.

**Funkgröße und Aufteilung:** Bei ESP-NOW hängt die maximale Nutzdatenlänge von der unterstützten Version ab; die Espressif-Dokumentation nennt 250 Byte für v1.0 und 1470 Byte für v2.0. Die Firmware muss eine auf den tatsächlich verwendeten Geräten und der IDF-Version unterstützte Grenze festlegen. Protokollkopf und optionale Sicherheitsinformationen verbrauchen einen Teil davon. Größere Berichte und Konfigurationen werden entweder in selbstständig auswertbare Teilmeldungen zerlegt oder mit Nachrichten-ID, Teilnummer und Gesamtzahl übertragen und vollständig zusammengesetzt. Maximale Gesamtgröße und Frist zur Zusammensetzung begrenzen den Speicherbedarf. CBOR allein garantiert nicht, dass jede Tabelle in ein Funkpaket passt. Grundlage: [ESP-NOW-Frameformat](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32/api-reference/network/esp_now.html#frame-format).

### Bereits vorgesehene Datenstrukturen

| Struktur | Weg | Inhalt |
|---|---|---|
| **Topologieauswahl** | Frontend → Backend | Kennung der gewünschten vollständigen Topologie A oder B. |
| **Topologiekonfiguration** | Backend → Master → Knoten | Topologiekennung, Konfigurationsversion, vorgesehene Nachbarn, Nachbargrenze und erforderliche Weiterleitungswege. Der Master kann daraus die jeweils benötigte Knotenkonfiguration verteilen. |
| **Knotenstatus und Verbindungstabelle** | Knoten → Master → Backend | Tatsächlich bestätigte Nachbarn, Messwerte, Zustand der Master-Erreichbarkeit und aktiver Konfigurationsstand. |
| **Netzdarstellung** | Backend → Frontend | Zusammengeführte Knoten und Kanten, Solltopologie, beobachtete Topologie, Messwerte, Aktualität und Erreichbarkeit. |
| **Zeitreihen für Verfügbarkeit und Nutzdatendurchsatz** | Backend → Frontend | Je Ursprungsknoten zeitbezogener Verfügbarkeitszustand einschließlich unbekannter Zustände, eindeutig am Master empfangene Nutzdatenbytes, Messdauer, Zeitfenster und Datenqualität. Daraus entstehen die beiden gestapelten Flächendiagramme aus Abschnitt 2; konkrete Feldnamen sind noch offen. |
| **Astmetriken für Durchsatz und BER** | Backend → Frontend | Ursprung, vollständiger zugewiesener Pfad, Konfigurations-/Routingversion, Messfenster und Stationswerte. Je Station TX-/RX-Zuordnung und Nutzdatenzähler; je Empfangshop bei verfügbarer BER-Erfassung Fehler- und Vergleichsbitzahl sowie Empfangsebene. |
| **Verbindungsstabilität** | Linkzustandsmeldungen → Backend; Auswertung → Frontend | Zeitbezogene bestätigte Kontaktverluste und Wiederherstellungen, bekannte Beobachtungsdauer, Ausfalldauer und Datenqualität. Konkrete Felder und Kostenabbildung sind noch festzulegen. |
| **Einstellungen und Ereignisse** | Frontend → Backend → Netz | Sendeleistung und Zufallsbereich, N, Messintervalle sowie konfigurierte reale oder simulierte Ereignisse. |
| **Pilotsequenz** | Knoten → freigegebene Nachbarn | Bekanntes Bitmuster mit Musterkennung bzw. Seed, Länge, Sequenznummer und Konfigurationszuordnung. |
| **Bestätigungen** | Zwischen beteiligten Komponenten | Empfang, Prüfung und tatsächlicher Erfolg einer Aktion; diese Zustände dürfen nicht gleichgesetzt werden. |

**Topologie und Routingtabelle:** Die Topologie definiert erlaubte direkte Nachbarschaften. Die Routingtabelle ordnet einem Ziel den nächsten Weiterleitungsknoten zu. Für Version 1 sollen die benötigten Wege zusammen mit den beiden festen Topologien vorgegeben werden. In einer späteren Version werden Topologieauswahl und anschließende Pfadberechnung getrennte Schritte im Backend.

### Zu ergänzende Nachrichtentypen

| Nachricht | Weg | Zweck und wesentliche Angaben |
|---|---|---|
| `NODE_HELLO` | Knoten → erreichbare freigegebene Nachbarn; weiter zum Master/Backend, sobald ein Weg besteht | Start oder Neustart melden: Knoten-ID, Startsitzung, unterstützte Protokollversion, Fähigkeiten, aktive Konfiguration und gespeicherte Rückfallversion. |
| `LINK_REQUEST` / `LINK_CONFIRM` | Zwischen vorgesehenen direkten Nachbarn | Nachbarschaft unter derselben Konfigurationsversion anfragen und bestätigen; Freigabeliste und N prüfen. |
| `PING` / `PONG` | Zwischen Nachbarn; bei eigener Messung auch über den Pfad zum Master | Erreichbarkeit und RTT prüfen; Anfragekennung und Messziel unterscheiden direkte Nachbarmessung von Messung über mehrere Sprünge. |
| `MEASUREMENT_CONFIG` | Backend → Master → Knoten | Messrunden-ID, Messdauer, Paketanzahl, Paketgröße, Zeitplanung, Intervalle und Pilotparameter verteilen. |
| `NODE_REPORT` | Knoten → Master → Backend | Periodischen Status und Verbindungstabelle mit Messfenster, Zählern und aktiver Konfiguration melden. |
| `CONFIG_PREPARE` / `CONFIG_READY` | Backend/Master → Knoten; Bestätigung zurück | Neue Konfiguration übertragen, prüfen und zunächst zwischenspeichern. `CONFIG_READY` bestätigt die Bereitschaft, nicht die erfolgreiche Aktivierung neuer Funkbeziehungen. |
| `CONFIG_ACTIVATE` / `CONFIG_RESULT` | Master → Knoten; Ergebnis zurück | Aktivierung einer vorbereiteten Konfiguration auslösen; aktive Version und Ergebnis der Nachbarschafts- und Masterpfadprüfung zurückmelden. |
| `FALLBACK_EVENT` | Knoten bzw. Master → Backend, sobald erreichbar | Rückfall mit Ursache, vorheriger Konfiguration und Zielversion melden. Das lokale Rückfallverfahren darf nicht von der Zustellung dieses Ereignisses abhängen. |
| `COMMAND_RESULT` | Empfänger eines Befehls → Auftraggeber | Ergebnis mit Bezug auf den ursprünglichen Befehl, Status und gegebenenfalls Fehlergrund melden. Spezifische Ergebnisse wie `CONFIG_RESULT` können diese gemeinsamen Angaben mitführen. |
| `PILOT` | Zwischen freigegebenen Nachbarn | Periodische bekannte Bytefolge zur geplanten BER-Erfassung übertragen; Kennung, Sequenz und Parameter mitführen. |

**Bedingte Ergänzung:** Falls der vorgeschlagene Rückfall über befristete Betriebsfreigaben aus Abschnitt J übernommen wird, ist eine Nachricht zur Erneuerung dieser Freigabe nötig, etwa `OPERATING_LEASE`. Sie enthält die betroffene Konfiguration und die Gültigkeitsdauer. Dieses Rückfallverfahren ist weiterhin ein Vorschlag. Für die spätere periodische Aktualisierung der Rückfalltopologie muss außerdem die Rolle einer Konfiguration als aktives Betriebsziel oder gespeichertes Rückfallziel eindeutig übermittelt werden.

**Bestätigungsebenen:** Empfang eines Pakets, vollständiger Empfang einer Konfiguration, erfolgreiche Prüfung, Bereitschaft zur Aktivierung und erfolgreiche Aktivierung sind unterschiedliche Zustände. Insbesondere beweist ein MAC-Sendebericht keinen Empfang in der Zielanwendung. Befehle brauchen deshalb eine eindeutige Zuordnung ihrer Anwendungsantworten; Wiederholungen dürfen denselben Befehl nicht mehrfach wirksam ausführen. Grundlage: [ESP-NOW-Senden und Anwendungsbestätigung](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32/api-reference/network/esp_now.html#send-esp-now-data).

### Gemeinsamer Nachrichtenkopf und Regeln

Die folgenden Angaben gehören abhängig vom Nachrichtentyp zum gemeinsamen Kopf oder zur jeweiligen Nutzlast. Kleine direkte Prüfnachrichten müssen nicht alle Felder eines vollständigen Berichts tragen; für jeden Typ wird später ein verbindliches Schema festgelegt.

| Angabe | Bedeutung |
|---|---|
| `schema_version`, `type` | Version des Nachrichtenprotokolls und Nachrichtentyp. |
| `source_id`, `boot_id`, `sequence` | Ursprungsknoten, eindeutige Startsitzung und Sequenznummer innerhalb dieser Sitzung. Gemeinsam identifizieren sie eine Nachricht auch über Neustarts hinweg. |
| `destination_id`, `hop_limit` | Endziel und unabhängiges Schleifenschutzbudget einer einzelnen Nachricht. Jeder Weiterleiter reduziert das Budget. Kein Bezug zur Nachbargrenze N und keine Vorgabe der Netzkettenlänge. |
| `reply_to` bzw. `transaction_id` | Bezug einer Antwort auf eine konkrete Nachricht bzw. einen mehrstufigen Konfigurationsvorgang. |
| `topology_id`, `config_version` | Kennung der Topologie und Version der zugehörigen Konfiguration. Die Protokollversion ist davon unabhängig. |
| `fallback_topology_id`, `fallback_config_version` | Separater Stand des lokal gespeicherten Rückfallziels, insbesondere im Statusbericht. |
| `measurement_round`, Messfenster und Zeitbezug | Zuordnung von Messwerten zu einer Runde und deren Zeitraum. Lokale Laufzeiten verschiedener Knoten sind ohne Synchronisation keine gemeinsame Uhr. |

**Weiterleitung und Herkunft:** Ursprung und ursprüngliche Messwerte bleiben erhalten. Der letzte Weiterleiter wird getrennt geführt oder aus den Empfangsmetadaten ermittelt. Wiederholungen werden anhand der Nachrichtenidentität erkannt. Die Zuordnung per ID ist weiterhin keine kryptografische Signatur; bei späterer Authentifizierung muss auch festgelegt werden, wie der authentifizierte Inhalt trotz Umkodierung unverändert überprüfbar bleibt.

**Messbedeutung und Einheiten:** RSSI in dBm, RTT mit ausdrücklich benannter Zeiteinheit und Angabe der Statistik, Zähler für erwartete und eindeutig empfangene Pakete sowie Stichprobenzahl und Messfenster übertragen. Empfangsrichtung und Messziel eindeutig kennzeichnen. Duplikate getrennt zählen. Nicht erhobene Größen sind `null` bzw. im Binärschema ausdrücklich nicht verfügbar; fehlende Messwerte werden nicht als null Messfehler oder perfekte Verbindung interpretiert. Fehlender Bericht, veralteter Bericht und empfangener Bericht mit leerer Nachbarliste sind unterschiedliche Zustände.

**Grenzen und Validierung:** Für jeden Typ zulässige Feldwerte, maximale Listenlängen und Nachrichtengrößen vereinbaren. Inkompatible Versionen oder ungültige Konfigurationen erhalten einen nachvollziehbaren Fehlerstatus. Konfigurations- und Befehlsantworten beziehen sich eindeutig auf den auslösenden Vorgang. Die genaue Kodierung von IDs, Sequenznummern, Ganzzahlen, optionalen Feldern und gegebenenfalls CBOR-Feldkennungen wird im späteren Schema festgelegt.

### Beispiel eines periodischen Knotenberichts

Die JSON-Darstellung veranschaulicht den Inhalt auf der seriellen Schnittstelle. Über Funk wird derselbe logische Inhalt in CBOR kodiert; abhängig von der festgelegten Paketgröße kann ein Bericht mehrere Teilmeldungen erfordern. Das Beispiel ist kein vollständiges verbindliches Schema.

```json
{
  "schema_version": 1,
  "type": "NODE_REPORT",
  "source_id": "C",
  "boot_id": "c-boot-17",
  "sequence": 42,
  "topology_id": "A",
  "config_version": 3,
  "measurement_round": 18,
  "window_ms": 5000,
  "link_status": [{"neighbor_id": "A", "state": "confirmed"}],
  "link_measurements": [
    {
      "neighbor_id": "A",
      "rx_rssi_mean_dbm": -67,
      "rtt_median_us": 8400,
      "rtt_samples": 94,
      "rx_expected": 100,
      "rx_unique": 96
    }
  ],
  "goodput_bps": null,
  "ber": null
}
```

Hier ist C der berichtende Empfänger: `rx_rssi_mean_dbm` beschreibt den Empfang bei C von A. Die Zustellquote dieser Richtung ist im Beispiel 96 / 100 = 96 %. Die erwartete Paketanzahl muss durch einen abgestimmten Messplan oder den Senderbericht belegt sein; geplante und tatsächlich gesendete Pakete sind bei Abweichungen getrennt zu behandeln. RTT beschreibt dagegen einen Hin-und-zurück-Vorgang, hier von C aus zu A und zurück. Die Angaben dürfen nicht als Einweglatenz der Richtung A → C interpretiert werden. Im vollständigen Schema sind unter anderem Zeitbezug, Sendeleistungszuordnung, Rückfallstand und Ergebniszähler der RTT-Messung zu ergänzen.

### Pilotdaten und Auswertung getrennt übertragen

Das bekannte Bitmuster wird im Funkpaket als **rohe Bytefolge** übertragen; CBOR unterstützt dafür einen Byte-String. Musterkennung oder PRBS-Seed, Länge und Sequenznummer gehören dazu. Später übermittelt der Knotenbericht die zugehörige Auswertung mit Messrichtung, Messfenster, Anzahl verglichener Bits, Fehlerzahl und Empfangsebene. Die vollständige Pilotfolge muss für diese Auswertung nicht zusätzlich bis zum Backend weitergereicht werden. Die technischen Einschränkungen aus Abschnitt K gelten weiterhin: Ein ausgefallenes Pilotpaket wird separat als Paketverlust erfasst und liefert keine bekannte Zahl fehlerhafter Bits.

## 6. Lücken und Unschlüssigkeiten, die vor der Umsetzung zu klären sind

| Punkt | Warum er noch offen ist |
|---|---|
| **Nachbargrenze N und Mindestanbindung** | Mindestens ein Partner soweit physikalisch möglich, höchstens N direkte aktive Partner und RSSI als Auswahlkriterium sind festgelegt. Noch offen sind Zählweise, globaler/individueller Grenzwert, Sonderregel für den Master und die verbindliche Behandlung nicht gleichzeitig erfüllbarer Mindestanbindung und Kapazitätsgrenzen. |
| **Erreichbarkeit bei kleinem N** | Manche Grenzen erlauben keine zusammenhängende Topologie. Bei gegenseitigen Verbindungen und maximal einem Partner pro Knoten lässt sich beispielsweise kein zusammenhängendes Netz mit mehr als zwei Knoten aufbauen. |
| **Alle RSSI-Einträge melden, nur N Partner nutzen** | Die vollständige vorhandene RSSI-Liste einschließlich nicht aktiver Kandidaten wird gemeldet und darf mehr als N Einträge enthalten. Erkennungs-/Messverfahren, Aktualitätsgrenzen und zusätzliche Funklast sind noch festzulegen. |
| **Starttopologie und Master-Auftrag** | Ein festes Startnetz ist vereinbart. Es braucht noch ein Verfahren, mit dem die Knoten dessen Nachbarschaften ohne bereits funktionierenden Masterpfad aufbauen und bestätigen. |
| **Routenänderung und N-Grenze** | Während eines Wechsels können alte und neue Partner zusammen mehr als N ergeben. Es fehlt die Entscheidung zwischen vorübergehender Ausnahme und einem Wechsel, der die Grenze durchgehend einhält. |
| **Feste Testtopologien und RSSI-Netz** | Zwei gespeicherte Testtopologien bleiben wählbar; ein eigener RSSI-Modus bildet Partner automatisch. Die zentrale, gegenseitig kapazitätsgeprüfte Aktivierung und die Prioritäten bei Zielkonflikten brauchen ein verbindliches Verfahren. |
| **„Bestes Netz“ und Dijkstra** | Die Kriterienübersicht umfasst RTT, RSSI, Zustellquote, Verbindungsstabilität, Goodput, Lastverteilung und später messbare BER. Offen bleiben Zielfunktion, Prioritäten, Gewichte und Kostenmodell; Topologieauswahl und anschließende Pfadberechnung sind getrennte Aufgaben. |
| **Verbindungsstabilität** | Die Ableitung aus der Ausfallrate ist bestätigt. Ausfallerkennung, Beobachtungsfenster, Mindestbeobachtung, Wiederherstellungsstatistik und Umrechnung in Bewertungskosten sind noch festzulegen. |
| **Rückweg vom Master** | Ein funktionierender Berichtsweg zum Master garantiert keine erfolgreiche Verteilung von Befehlen in Gegenrichtung. Beide Richtungen müssen berücksichtigt werden. |
| **RSSI-Auswertung** | Empfangspegel in dBm und die getrennte Erfassung beider Richtungen sind festgehalten. Mindestpegel, Aggregation über Messfenster und die gemeinsame Bewertung beider Richtungen bleiben festzulegen; Dämpfung in dB ist eine andere Größe. |
| **Authentifizierung** | Die Knoten-ID bezeichnet die Herkunft und ist keine kryptografische Signatur. Ob zusätzliche Authentifizierung benötigt wird und wie gegebenenfalls Schlüssel und authentifizierte Inhalte verwaltet werden, bleibt offen. |
| **RTT-Auswertung** | RTT ist festgelegt. Noch offen sind Paketgröße, Timeout, Stichprobenumfang und die getrennte Anzeige direkter Nachbar-RTT und der RTT zum Master über mehrere Sprünge. |
| **Zufällige Leistung** | Bereich, unterstützte Stufen, Verteilung, zeitlicher Verlauf und Verhalten während einer Messrunde fehlen. Außerdem ist offen, ob der Master ebenfalls schwanken darf. |
| **Dynamischer physischer Betrieb** | Bewegungsabläufe, mobile Stromversorgung, Lastprofile, Ausfall-/Rückkehrpläne und lokale Ereignisausführung bei fehlendem Masterpfad sind festzulegen. Vorversuche müssen zeigen, ob reduzierte Sendeleistung auf dem verfügbaren Raum tatsächlich schwache bzw. ausfallende Links erzeugt oder zusätzliche Dämpfung nötig ist. Siehe [Effektübersicht und Betriebsvorschläge](PHYSISCHER_NETZBETRIEB_UND_EFFEKTE.md). |
| **Lastverteilung und Masterkapazität** | Höherer Gesamtnutzdatendurchsatz durch Entlastung gut angebundener Flaschenhälse ist als Ziel ergänzt. Offen sind Auslastungsmeldungen, Umschaltschwellen, Stabilisierung und konkrete Kapazitätsreserven des Masters einschließlich Funk- und Backend-Anbindung. Der Nachweis braucht eine echte bzw. ereignisbasiert simulierte Goodput-Messung; RSSI allein reicht nicht. |
| **Durchsatz und BER** | Periodische Pilotsequenz mit im Frontend variablem Intervall ist für BER festgehalten. Empfangsebene, Zugriff auf fehlerhafte Bits, Sequenzlänge und Auswertefenster bleiben offen. Durchsatzmessung und spätere Pfadbewertung sind ebenfalls zu konkretisieren. |
| **Bestätigte Frontend-Diagramme** | Zeitliche Verfügbarkeit und Nutzdatendurchsatz sowie Ast-Balken für Durchsatz und BER sind als Darstellung aufgenommen. Konkrete Zeitfenster, Aktualisierung, Datenverträge und Erfassung der Stationsmetriken folgen; nicht verfügbare Werte bleiben als solche erkennbar. |
| **Wiederverbindung und Freigabe** | Abschnitt J schlägt die Beschränkung auf Nachbarn der gültigen Topologie vor. Ausfallfristen, Wiederholungszeiten und der Umgang mit Masterverlust bei noch bestehenden lokalen Kontakten müssen beschlossen werden. |
| **Rückfall aller Knoten** | Version 1 nutzt eine fest gespeicherte Starttopologie als statisches Rückfallziel. Die Auslöser und Fristen sind noch festzulegen; Abschnitt J enthält einen Vorschlag für abgetrennte Knoten. Exakte Gleichzeitigkeit und physische Wiederherstellung sind dadurch nicht garantiert. |
| **Spätere periodische Wahl des Rückfallziels** | Die „beste“ Topologie soll regelmäßig als Rückfallziel bestimmt werden. Kriterien, Kandidatenmenge, Bewertungsintervall und zulässiges Alter der Messwerte sind offen. Verteilung und gemeinsame Bestätigung einer neuen Rückfallversion sind in Abschnitt J vorgeschlagen. |
| **Ausfall und veraltete Tabellen** | Wiederholungen, Fristen, Teilberichte, Neustarts, Netztrennung und Rückkehr zum Ausgangszustand brauchen Regeln. |
| **Routingtabellen verteilen** | Unklar sind Format, Zustellweg, Bestätigungen und das Verhalten bei teilweise empfangenen bzw. aktivierten Versionen. |
| **Nachrichtenschemas und Paketgrenzen** | JSON/CBOR und der Nachrichtenumfang sind in Abschnitt 5 aufgenommen. Noch festzulegen sind vollständige Schemas, Feldgrößen, maximale Paket- und Listenlängen, Fragmentierung sowie Timeout- und Fehlerregeln. |
| **Funkprotokoll und „Scan“** | Die neue Idee legt das Funkverfahren noch nicht fest. Ein WLAN-AP-Scan und die Suche nach anwendungseigenen ESP32-Nachbarn sind unterschiedliche Vorgänge. |

**Einordnung für einen möglichen ESP-NOW-Ansatz:** ESP-NOW arbeitet verbindungslos; „verbinden“ müsste hier als Verwaltung zugelassener Partner und Nachrichtenwege definiert werden. Eine logische Partnersperre begrenzt nicht die physische Hörbarkeit des Funks. Für Nachbarerkennung kämen eigene Kennungs- und Prüfmeldungen infrage. Der normale Wi-Fi-Scan sucht Access Points. Siehe [ESP-NOW-Grundprinzip und Peerverwaltung](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32/api-reference/network/esp_now.html) sowie [Wi-Fi-Scan-API](https://docs.espressif.com/projects/esp-idf/en/v6.0.1/esp32/api-reference/network/esp_wifi.html#_CPPv418esp_wifi_scan_startPK18wifi_scan_config_tb).

Für die nächste Konzeptentscheidung bleiben die konkreten Kanten der beiden vollständigen Topologien, die Kennzeichnung des festen Rückfallziels für Version 1 und die Fristen für Wiederverbindung und Rückfall offen. Für spätere Versionen sind zusätzlich die Zielhierarchie des Topologieoptimierers sowie Kriterien und Intervall für die periodische Auswahl der Rückfalltopologie festzulegen. Für BER ist die technisch zugängliche Empfangsebene zu klären.
