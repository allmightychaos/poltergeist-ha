# Poltergeist für Home Assistant

[English version](README.md)

Bediene deinen Windows-PC aus Home Assistant: entsperren, sperren, Energiesparmodus, herunterfahren, Energieplan wählen, ein Spiel starten und sehen, ob der PC gesperrt oder erreichbar ist. Der PC beschreibt sich selbst, die Integration kennt keine feste Liste von Funktionen: Was dein PC anbietet, erscheint als Buttons, Auswahl und Anzeigen.

> **Wichtig:** Die Integration braucht das Windows-Programm **Poltergeist ab 0.4** auf dem PC. Dessen Repository und Downloads sind **noch nicht öffentlich**; nutzen kann diese Integration also nur, wer Poltergeist schon hat. Die Oberfläche des Programms (Tray-Menü, Setup, Einstellungen) ist bisher Deutsch; die Beschriftungen stehen hier daher im Original.
>
> Dies ist ein unabhängiges Projekt und steht in keiner Verbindung zu Home Assistant oder Nabu Casa.

## Funktionen

- Ein Eintrag je PC, beliebig viele PCs.
- Buttons für Aktionen (zum Beispiel Entsperren, Sperren, Energiesparmodus, Herunterfahren, Abmelden, Spiel starten), eine Auswahl für den Energieplan, Ja/Nein-Anzeigen (zum Beispiel Gesperrt, Spiel läuft) und die Anzeige "Erreichbar".
- Du wählst, welche Funktionen eines PCs du nutzt, bei der Einrichtung und später in den Optionen. Neue Add-ons am PC erscheinen dort ohne Update der Integration.
- Die Namen erscheinen auf Deutsch, wenn Home Assistant auf Deutsch läuft, sonst auf Englisch.
- Funktioniert bei ausgeschaltetem PC: nur "Erreichbar" zeigt "Aus", alles andere ist "nicht verfügbar", und es gibt keine Fehler im Protokoll.
- Die IP-Adresse eines PCs lässt sich ändern, ohne die Entitäten zu verlieren.

## Voraussetzungen

- Home Assistant 2026.8.0 oder neuer.
- Poltergeist ab 0.4 auf dem PC (Windows), alle Add-ons aktuell. Ein Add-on aus einer älteren Fassung zeigt Home Assistant ohne Bedienelemente, bis es aktualisiert ist.
- Home Assistant muss den PC erreichen dürfen (das Poltergeist-Setup fragt nach der Adresse von Home Assistant und öffnet dafür die Firewall).

## Installation

**Zuerst am PC:** Poltergeist und alle Add-ons auf die aktuelle Fassung bringen (Setup und die Zip-Dateien der Add-ons).

### Mit HACS (benutzerdefiniertes Repository)

1. In HACS oben rechts das Menü öffnen und "Benutzerdefinierte Repositories" wählen.
2. `https://github.com/allmightychaos/poltergeist-ha` mit dem Typ "Integration" hinzufügen.
3. In HACS nach "Poltergeist" suchen und herunterladen.
4. Home Assistant neu starten.

### Von Hand

Den Ordner `custom_components/poltergeist` aus diesem Repository in den Ordner `custom_components` deiner Home-Assistant-Konfiguration kopieren. Am Ende muss es genau so aussehen:

```
<config>/custom_components/poltergeist/manifest.json
<config>/custom_components/poltergeist/__init__.py
...
```

Danach Home Assistant neu starten.

## PC hinzufügen

1. Am PC im Tray-Menü von Poltergeist (Geister-Symbol unten rechts neben der Uhr) **"Verbindungscode kopieren"** wählen.
2. In Home Assistant: Einstellungen → Geräte & Dienste → Integration hinzufügen → "Poltergeist".
3. IP-Adresse des PCs eintragen und den Verbindungscode einfügen.
4. Ankreuzen, welche Funktionen du nutzen willst. Der PC erscheint als Gerät mit seinen Entitäten.

Ist der PC aus, sind die Bedienelemente "nicht verfügbar"; nur "Erreichbar" zeigt "Aus". Das ist normal und erzeugt keine Fehler im Protokoll. Eine Funktion, die du am PC ausgeschaltet hast (in den Poltergeist-Einstellungen), ist für Buttons und Auswahl ebenfalls "nicht verfügbar".

### Mehrere PCs

Noch einmal "Integration hinzufügen" mit den Werten des anderen PCs. Jeder PC ist ein eigener Eintrag mit eigenen Optionen.

## IP-Adresse ändern

Eintrag → drei Punkte → "Neu konfigurieren" → neue IP eintragen (den Code nur, wenn er sich geändert hat). Wiedererkannt wird der PC an seiner Kennung (sie stammt aus der Windows-Installation, nicht aus der Poltergeist-Einstellungsdatei), nicht an der Adresse; ein anderer PC wird abgelehnt. Zusätzlich übernimmt Home Assistant eine neue Adresse selbst, wenn es per DHCP sieht, dass das bekannte Gerät (über seine MAC-Adresse) eine neue bekommen hat. Das geschieht nur, wenn die alte Adresse nicht mehr antwortet und die neue dieselbe Kennung meldet.

## Optionen

Eintrag → Zahnrad "Konfigurieren" → Funktionen neu ankreuzen. Abgewählte Entitäten verschwinden. Eine Funktion, die der PC neu bekommt (zum Beispiel ein neues Add-on), erscheint dort zum Ankreuzen, ist aber zunächst nicht ausgewählt. Ändert sich die Beschreibung am PC (Add-on aktualisiert, neue Version), holt Home Assistant sie von selbst neu und lädt den Eintrag einmal neu.

## Unterstützte Funktionen

Die Liste richtet sich nach den Add-ons am PC. Die Add-ons, die zu Poltergeist 0.4 gehören:

| Funktion (Add-on) | Entitäten |
|---|---|
| Entsperren (`unlock`) | Button "Entsperren"; Anzeige "Gesperrt" |
| Herunterfahren und Energiesparmodus (`power`) | Buttons "Herunterfahren", "Energiesparmodus", "Abmelden", "Sperren" |
| Energieplan (`powerplan`) | Auswahl "Energieplan" (Namen so, wie Windows sie meldet) |
| Guild Wars 2 starten (`gw2`) | Button "Spiel starten"; Anzeige "Spiel läuft" |

Jeder PC bekommt außerdem die Anzeige "Erreichbar". Die Namen der Entitäten beginnen mit dem Gerätenamen, zum Beispiel `button.gaming_pc_entsperren`.

## So funktioniert es

Home Assistant fragt den PC (`GET /status`) alle **60 Sekunden**, solange er antwortet, sonst alle **15 Sekunden**, damit "Erreichbar" nach dem Einschalten bald auf "An" springt. Nach einer Aktion fragt es zusätzlich nach 2, 5, 10, 20 und 30 Sekunden nach, ohne die Aktion zu wiederholen. Aktionen werden nie automatisch wiederholt.

Die Beschreibung des PCs (`GET /info`) wird beim Hinzufügen, beim Start und immer dann geholt, wenn sich ihre Prüfsumme in `/status` ändert. Entitäts-Kennungen und eindeutige Kennungen hängen nicht von der Sprache ab; die Sprache ändert nur die angezeigten Namen (nach einem Sprachwechsel von Home Assistant den Eintrag neu laden oder neu starten).

### Netzwerkkarte und Aufwecken

Manche Netzwerkkarten wecken den PC aus dem Standby, wenn bestimmte Pakete eintreffen. Auf dem PC des Entwicklers (Realtek 2.5GbE, Standby S3) hat die Abfrage alle 15 Sekunden den PC in rund 4 Minuten Standby **nicht** geweckt; andere Karten können sich anders verhalten. Weckt deine Karte den PC doch: Geräte-Manager → Netzwerkadapter → deine Karte → Eigenschaften → Energieverwaltung → "Nur Magic Packet kann Computer aus dem Ruhezustand aktivieren" ankreuzen.

Das Aufwecken selbst gehört nicht zu dieser Integration. Nimm Wake-on-LAN (zum Beispiel die Integration `wake_on_lan` von Home Assistant) mit der MAC-Adresse des PCs.

## Sicherheit

- Die Verbindung zwischen Home Assistant und dem PC ist einfaches **HTTP im lokalen Netz**, nicht verschlüsselt. Gib den Port des PCs nicht ins Internet frei.
- Jede Anfrage trägt einen Token. Wer in deinem Netz den Token hat, kann die Funktionen nutzen, die nur den Token brauchen (zum Beispiel Energiesparmodus oder Herunterfahren).
- **Entsperren** braucht mehr: Der PC gibt eine Einmal-Aufgabe (Challenge) aus, und die Integration antwortet mit einem Wert, der aus einem Geheimnis berechnet wird; das Geheimnis selbst wird nie übertragen. Jede Aufgabe gilt einmal und 30 Sekunden. Die PIN liegt nur auf dem PC und geht nie durch Home Assistant.
- Der **Verbindungscode** enthält Token und Geheimnis. Behandle ihn wie ein Passwort: nicht posten, nicht auf Screenshots zeigen.
- Ist ein Code bekannt geworden, ersetze Token und Geheimnis: Geister-Symbol → "Einstellungen…" → "Datei öffnen", bei `token` und `secret` den Wert auf `""` ändern und speichern. Poltergeist erzeugt bei der nächsten Anfrage neue Werte, also nach spätestens etwa einer Minute. Dann den neuen Code kopieren und einfügen, sobald Home Assistant nach der Anmeldung fragt.

## Beispiel: aufwecken, entsperren, Spiel starten

Die Namen der Entitäten richten sich nach dem Gerätenamen (hier "Gaming PC"). Das Aufwecken bringt deine Wake-on-LAN-Integration mit (MAC-Adresse des PCs eintragen). Das Skript bricht ab, wenn der PC nicht rechtzeitig erreichbar wird oder gesperrt bleibt. Das Entsperren wird nie automatisch wiederholt.

```yaml
script:
  pc_aufwecken_und_spiel:
    alias: PC aufwecken, entsperren und Spiel starten
    sequence:
      - action: wake_on_lan.send_magic_packet
        data: {mac: "02:00:00:00:00:01"}
      - wait_template: "{{ is_state('binary_sensor.gaming_pc_erreichbar', 'on') }}"
        timeout: "00:05:00"
        continue_on_timeout: false   # Abbruch, wenn der PC nicht kommt
      - action: button.press
        target: {entity_id: button.gaming_pc_entsperren}
      - wait_template: "{{ is_state('binary_sensor.gaming_pc_gesperrt', 'off') }}"
        timeout: "00:01:00"
        continue_on_timeout: false   # Abbruch, wenn der PC gesperrt bleibt
      - delay: 10
      - action: button.press
        target: {entity_id: button.gaming_pc_spiel_starten}
```

Läuft Home Assistant auf Englisch, heißen die Entitäten entsprechend englisch (`binary_sensor.gaming_pc_reachable` usw.); bestehende Entitäten behalten ihre Kennung.

## Fehlersuche

- **"Der PC ist nicht erreichbar" beim Hinzufügen:** Prüfe, ob er an ist, ob die IP-Adresse stimmt und ob der PC die Adresse von Home Assistant zulässt (Firewall-Regel aus dem Poltergeist-Setup).
- **"Der PC hat den Verbindungscode abgelehnt":** Frischen Code am Tray kopieren.
- **"Diese Poltergeist-Version ist zu alt":** Poltergeist am PC auf 0.4 oder neuer aktualisieren.
- **Ein Add-on ohne Bedienelemente:** Es stammt aus einer älteren Fassung; am PC aktualisieren.
- **Home Assistant verlangt "Neu verbinden":** Der PC hat einen neuen Token (zum Beispiel nach einer Neuinstallation). Frischen Code einfügen; das geht mit demselben Eintrag, solange es dieselbe Windows-Installation ist.
- **"Der PC hat die Antwort abgelehnt" beim Entsperren:** Nur das Geheimnis hat sich geändert. Neuen Code kopieren und unter "Neu konfigurieren" einfügen. Eine erneute Anmeldung wird dabei nicht verlangt.
- **"Das ist ein anderer PC":** Nach einer Windows-Neuinstallation hat der PC eine neue Kennung. Eintrag löschen und den PC neu hinzufügen.
- **Falsche Namen nach einem Sprachwechsel:** Eintrag neu laden oder Home Assistant neu starten.

## Entfernen

Einstellungen → Geräte & Dienste → Poltergeist → drei Punkte am Eintrag → "Löschen". Der PC merkt davon nichts. Um die Integration ganz zu entfernen, auch in HACS entfernen (oder den Ordner `custom_components/poltergeist` löschen) und Home Assistant neu starten.

## Entwickeln

Tests (Python 3.14 oder neuer, am besten in einer virtuellen Umgebung außerhalb des Repos):

```
pip install -r requirements_test.txt
python -m pytest
```

`tests/fake_pc.py` stellt einen PC mit dem Vertrag von Poltergeist 0.4 nach. `tests/test_e2e.py` (optional, nur Windows) startet die echte `Poltergeist.exe` als Host mit eigenem Datenordner auf einem freien localhost-Port; ohne gebaute exe wird es übersprungen. Unter Windows läuft das HA-Testpaket nur mit zwei Platzhaltermodulen `fcntl` und `resource` im Suchpfad (`PYTHONPATH`); sie werden von den Tests nicht benutzt. Auf Linux entfällt das.

Das Symbol für HACS und Home Assistant liegt in `custom_components/poltergeist/brand/icon.png`.

## Lizenz

[MIT](LICENSE). Sie gilt nur für die Integration, nicht für das Windows-Programm Poltergeist.
