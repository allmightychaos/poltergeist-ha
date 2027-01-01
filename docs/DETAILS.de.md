# Details

Zurück zur [README](../README.de.md) · [English](DETAILS.md)

## Voraussetzungen

- Home Assistant 2026.8.0 oder neuer.
- Poltergeist ab 0.4 auf dem PC (Windows; die Update-Entität braucht 0.7), alle Add-ons aktuell. Englische Funktionsnamen brauchen 0.4.1, sofort aktuelle Anzeigen brauchen 0.5 (der PC meldet Änderungen selbst; ältere Fassungen werden abgefragt). Ein Add-on aus einer älteren Fassung zeigt Home Assistant ohne Bedienelemente, bis es aktualisiert ist.
- Home Assistant muss den PC erreichen dürfen (das Poltergeist-Setup fragt nach der Adresse von Home Assistant und öffnet dafür die Firewall).

## Installation im Detail

**Zuerst am PC:** Poltergeist und alle Add-ons auf die aktuelle Fassung bringen (Setup und die Zip-Dateien der Add-ons).

Ohne den Button, ab Home Assistant 2026.11: Einstellungen → Marketplace → "Über Link hinzufügen", `https://github.com/allmightychaos/poltergeist-ha` eintragen und hinzufügen. Der Marketplace braucht dafür eine Verbindung mit GitHub und fragt danach. Dann "Poltergeist" in der Liste öffnen, installieren und Home Assistant neu starten, wenn es dazu auffordert.

Ohne den Button, mit Home Assistant 2026.8 bis 2026.10 und HACS: in HACS oben rechts das Menü öffnen und "Benutzerdefinierte Repositories" wählen, `https://github.com/allmightychaos/poltergeist-ha` mit dem Typ "Integration" hinzufügen, nach "Poltergeist" suchen, herunterladen und Home Assistant neu starten. Beim Update auf 2026.11 übernimmt der Marketplace eine mit HACS installierte Integration.

Von Hand: Den Ordner `custom_components/poltergeist` in den Ordner `custom_components` deiner Home-Assistant-Konfiguration kopieren. Am Ende muss es genau so aussehen:

```
<config>/custom_components/poltergeist/manifest.json
<config>/custom_components/poltergeist/__init__.py
...
```

Danach Home Assistant neu starten. Für die Einrichtung durch einen KI-Agenten siehe [INSTALL_FOR_AGENTS.md](INSTALL_FOR_AGENTS.md) (englisch).

## PC hinzufügen

1. Am PC im Tray-Menü von Poltergeist (Geister-Symbol unten rechts neben der Uhr) "Verbindungscode kopieren" (auf englischem Windows: "Copy connection code") wählen.
2. In Home Assistant: Einstellungen → Geräte & Dienste → Integration hinzufügen → "Poltergeist".
3. IP-Adresse des PCs eintragen und den Verbindungscode einfügen.
4. Ankreuzen, welche Funktionen du nutzen willst. Der PC erscheint als Gerät mit seinen Entitäten.

Ist der PC aus, sind die Bedienelemente "nicht verfügbar"; nur "Erreichbar" zeigt "Aus". Das ist normal und erzeugt keine Fehler im Protokoll. Eine Funktion, die du am PC ausgeschaltet hast (in den Poltergeist-Einstellungen), ist für Buttons und Auswahl ebenfalls "nicht verfügbar".

### Mehrere PCs

Noch einmal "Integration hinzufügen" mit den Werten des anderen PCs. Jeder PC ist ein eigener Eintrag mit eigenen Optionen.

## IP-Adresse ändern

Eintrag → drei Punkte → "Neu konfigurieren" → neue IP eintragen (den Code nur, wenn er sich geändert hat). Wiedererkannt wird der PC an seiner Kennung (sie stammt aus der Windows-Installation, nicht aus der Poltergeist-Einstellungsdatei), nicht an der Adresse; ein anderer PC wird abgelehnt. Zusätzlich übernimmt Home Assistant eine neue Adresse selbst, wenn es per DHCP sieht, dass das bekannte Gerät (über seine MAC-Adresse) eine neue bekommen hat. Das geschieht nur, wenn die alte Adresse nicht mehr antwortet und die neue dieselbe Kennung meldet.

## Poltergeist von Home Assistant aus aktualisieren

Mit Poltergeist ab 0.7 hat jeder PC eine Update-Entität ("Programm"). Der PC prüft einmal am Tag die GitHub-Releases und meldet das Ergebnis bei jeder Abfrage; die Entität zeigt die installierte und die neueste Version und verlinkt die Versionshinweise. "Installieren" bittet den PC, das Update zu installieren (`POST /update/install`): Er installiert nur eine signierte, höhere Version, ersetzt das Programm und die installierten Add-ons und startet sich neu. Das dauert etwa eine Minute; "Erreichbar" geht kurz aus, und die Entität zeigt "wird installiert", bis der PC zurück ist. Startet die neue Version nicht binnen 60 Sekunden, stellt der PC die alte zurück (die Entität zeigt dann wieder die alte Version). Läuft am PC gerade eine Aktion oder ein Update, antwortet er "busy" und nichts passiert. Ein zweiter Klick innerhalb von 60 Sekunden wird abgelehnt. Poltergeist aktualisiert sich nie von selbst.

## Optionen

Eintrag → Zahnrad "Konfigurieren" → Funktionen neu ankreuzen. Abgewählte Entitäten verschwinden. Eine Funktion, die der PC neu bekommt (zum Beispiel ein neues Add-on), erscheint dort zum Ankreuzen, ist aber zunächst nicht ausgewählt. Ändert sich die Beschreibung am PC (Add-on aktualisiert, neue Version), holt Home Assistant sie von selbst neu und lädt den Eintrag einmal neu.

## So funktioniert es

Integration und Poltergeist haben dieselbe Haupt- und Nebenversion (0.5.x gehört zu 0.5.x); Patch-Versionen zählt jede Seite für sich.

Mit Poltergeist ab 0.5 meldet der PC Änderungen selbst. Beim ersten Kontakt meldet sich die Integration am PC an (`POST /subscribe`, mit einem eigenen Webhook je Eintrag); der PC schickt danach die Ereignisse `changed` (gesperrt, entsperrt, an- oder abgemeldet, gestartet, aufgewacht), `suspend` und `shutdown` an Home Assistant, immer an die Adresse, von der die Anmeldung kam. Eine Meldung enthält nie einen Zustand: Home Assistant fragt danach `/status`. Bei `suspend` geht "Erreichbar" aus und Home Assistant fragt nur noch alle 10 Minuten (als Rückfall, falls die Meldung nach dem Aufwachen verloren geht), bis der PC antwortet oder sich meldet. Eine von Hand ausgelöste Aktualisierung einer Entität fragt sofort nach, weckt den PC aber nie. Bei `shutdown` fragt es weiter alle 15 s. Eine verlorene Meldung wiederholt der PC nach Start und Aufwachen rund 5 Minuten lang. Home Assistant muss vom PC unter seinem üblichen Port erreichbar sein (dem, den die Integration aus der Home-Assistant-Konfiguration liest); bei Docker mit einem anderen veröffentlichten Port kann der PC nicht melden und wird nur abgefragt. Ein PC meldet nur an eine Home-Assistant-Instanz: die, die sich zuletzt angemeldet hat. Der Webhook nimmt nur Anfragen aus dem lokalen Netz an (`local_only`: der PC muss Home Assistant über eine private Adresse erreichen); seine 64-stellige Kennung ist das Geheimnis, also nicht posten. Ältere Poltergeist-Fassungen haben kein `/subscribe` und werden weiter abgefragt. Der PC meldet nur über Klartext-HTTP: Liefert Home Assistant selbst https aus (Zertifikat in der `http`-Konfiguration), meldet sich die Integration nicht an, und der PC wird weiter abgefragt. Ein Reverse Proxy davor ist kein Problem, der Port von Home Assistant bleibt HTTP.

Das Abfragen bleibt als Rückfall (Absturz, Stromausfall). Home Assistant fragt den PC (`GET /status`) alle 60 Sekunden, solange er antwortet, sonst alle 15 Sekunden, damit "Erreichbar" nach dem Einschalten bald auf "An" springt. Nach einer Aktion fragt es zusätzlich nach 2, 5, 10, 20 und 30 Sekunden nach; Aktionen werden nie automatisch wiederholt.

Die Beschreibung des PCs (`GET /info`) wird beim Hinzufügen, beim Start und immer dann geholt, wenn sich ihre Prüfsumme in `/status` ändert. Entitäts-Kennungen und eindeutige Kennungen hängen nicht von der Sprache ab; die Sprache ändert nur die angezeigten Namen (nach einem Sprachwechsel von Home Assistant den Eintrag neu laden oder neu starten). Läuft Home Assistant auf Englisch, heißen die Entitäten entsprechend englisch (`binary_sensor.gaming_pc_reachable` usw.); bestehende Entitäten behalten ihre Kennung.

### Netzwerkkarte und Aufwecken

Manche Netzwerkkarten wecken den PC aus dem Standby, wenn bestimmte Pakete eintreffen. Auf einem Test-PC (Standby S3) hat die Abfrage alle 15 Sekunden den PC in rund 4 Minuten Standby nicht geweckt; andere Karten können sich anders verhalten. Weckt deine Karte den PC doch: Geräte-Manager → Netzwerkadapter → deine Karte → Eigenschaften → Energieverwaltung → "Nur Magic Packet kann Computer aus dem Ruhezustand aktivieren" ankreuzen.

Jeder PC hat einen Button "Einschalten" (`mdi:power`, gehört zum Gerät, nicht zu einem Add-on). Er sendet ein Wake-on-LAN-Magic-Packet (UDP, Port 9) an die MAC-Adresse(n), die der PC in `/info` gemeldet hat, als Broadcast an `255.255.255.255` und, wenn die Adresse des PCs in einem Netz des Home-Assistant-Rechners liegt, auch an dessen Broadcast-Adresse. Er ist auch bei ausgeschaltetem PC verfügbar (nicht verfügbar nur, wenn keine MAC-Adresse bekannt ist) und kein Fehler, wenn der PC schon läuft. Nach dem Druck fragt Home Assistant alle 15 s, auch aus den 10 Minuten im Standby heraus, damit "Erreichbar" bald umspringt. BIOS/UEFI und Netzwerkkarte müssen Wake-on-LAN erlauben, und Home Assistant muss im selben Netz sein (ein Docker-Netz ohne Host-Netzwerk erreicht es unter Umständen nicht). Vorhandene Wake-on-LAN-Integrationen funktionieren weiter; den Button kann man einfach ignorieren.

## Sicherheit im Detail

- Die Verbindung zwischen Home Assistant und dem PC ist einfaches HTTP im lokalen Netz, nicht verschlüsselt. Gib den Port des PCs nicht ins Internet frei.
- Jede Anfrage trägt einen Token. Wer in deinem Netz den Token hat, kann die Funktionen nutzen, die nur den Token brauchen (zum Beispiel Energiesparmodus oder Herunterfahren).
- Entsperren braucht mehr: Der PC gibt eine Einmal-Aufgabe (Challenge) aus, und die Integration antwortet mit einem Wert, der aus einem Geheimnis berechnet wird; das Geheimnis selbst wird nie übertragen. Jede Aufgabe gilt einmal und 30 Sekunden. Die PIN liegt nur auf dem PC und geht nie durch Home Assistant.
- Der Verbindungscode enthält Token und Geheimnis. Behandle ihn wie ein Passwort: nicht posten, nicht auf Screenshots zeigen.

### Bekannt gewordenen Code ersetzen

Geister-Symbol → "Einstellungen…" → "Datei öffnen", bei `token` und `secret` den Wert auf `""` ändern und speichern. Poltergeist erzeugt bei der nächsten Anfrage neue Werte, also nach spätestens etwa einer Minute. Dann den neuen Code kopieren und einfügen, sobald Home Assistant nach der Anmeldung fragt.

## Fehlersuche

- **"Der PC ist nicht erreichbar" beim Hinzufügen:** Prüfe, ob er an ist, ob die IP-Adresse stimmt und ob der PC die Adresse von Home Assistant zulässt (Firewall-Regel aus dem Poltergeist-Setup).
- **"Der PC hat den Verbindungscode abgelehnt":** Frischen Code am Tray kopieren.
- **"Diese Poltergeist-Version ist zu alt":** Poltergeist am PC auf 0.4 oder neuer aktualisieren.
- **Ein Add-on ohne Bedienelemente:** Es stammt aus einer älteren Fassung; am PC aktualisieren.
- **Home Assistant verlangt "Neu verbinden":** Der PC hat einen neuen Token (zum Beispiel nach einer Neuinstallation). Frischen Code einfügen; das geht mit demselben Eintrag, solange es dieselbe Windows-Installation ist.
- **"Der PC hat die Antwort abgelehnt" beim Entsperren:** Nur das Geheimnis hat sich geändert. Neuen Code kopieren und unter "Neu konfigurieren" einfügen. Eine erneute Anmeldung wird dabei nicht verlangt.
- **"Das ist ein anderer PC":** Nach einer Windows-Neuinstallation hat der PC eine neue Kennung. Eintrag löschen und den PC neu hinzufügen.
- **"Der PC installiert gerade ein Update von Poltergeist":** Der PC installiert ein Update und sperrt Aktionen kurz. Etwa eine Minute warten.
- **"Der PC ist beschäftigt (eine Aktion oder ein Update läuft)":** Der PC hat die Installation nicht gestartet, weil gerade etwas anderes läuft. Gleich noch einmal versuchen.
- **"Auf dem PC ist kein Update verfügbar":** Der PC kennt keine neuere, installierbare Version. Er prüft die Releases einmal am Tag.
- **"Der PC nimmt diese Aktion nur selten an" beim Installieren:** ein zweiter Klick innerhalb von 60 Sekunden. Warten und erneut versuchen.
- **Falsche Namen nach einem Sprachwechsel:** Eintrag neu laden oder Home Assistant neu starten.

## Entfernen

Einstellungen → Geräte & Dienste → Poltergeist → drei Punkte am Eintrag → "Löschen". Der PC merkt davon nichts. Um die Integration ganz zu entfernen, auch im Marketplace oder in HACS deinstallieren (oder den Ordner `custom_components/poltergeist` löschen) und Home Assistant neu starten.

## Entwickeln

Tests (Python 3.14 oder neuer, am besten in einer virtuellen Umgebung außerhalb des Repos):

```
pip install -r requirements_test.txt
python -m pytest
```

`tests/fake_pc.py` stellt einen PC mit dem Vertrag von Poltergeist 0.5 bis 0.7 nach. `tests/test_e2e.py` (optional, nur Windows) startet die echte `Poltergeist.exe` als Host mit eigenem Datenordner auf einem freien localhost-Port; ohne gebaute exe wird es übersprungen. Unter Windows läuft das HA-Testpaket nur mit zwei Platzhaltermodulen `fcntl` und `resource` im Suchpfad (`PYTHONPATH`); sie werden von den Tests nicht benutzt. Auf Linux entfällt das.

Das Symbol für Marketplace, HACS und Home Assistant liegt in `custom_components/poltergeist/brand/icon.png`.
