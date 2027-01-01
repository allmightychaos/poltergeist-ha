<div align="center">

<img src="custom_components/poltergeist/brand/icon.png" width="120" alt="Poltergeist-Geistersymbol">

# Poltergeist für Home Assistant

**Steuere deinen Windows-PC aus Home Assistant: entsperren, sperren, Energiesparmodus, herunterfahren, Energieplan wechseln und Spiel starten.**

[English](README.md) · Deutsch

[![Marketplace: Custom](https://img.shields.io/badge/Marketplace-Custom-orange.svg)](https://www.home-assistant.io/integrations/marketplace/)
[![Home Assistant 2026.8+](https://img.shields.io/badge/Home%20Assistant-2026.8%2B-18bcf2.svg)](https://www.home-assistant.io)
[![Release](https://img.shields.io/github/v/release/allmightychaos/poltergeist-ha)](https://github.com/allmightychaos/poltergeist-ha/releases)
[![Validate](https://img.shields.io/github/actions/workflow/status/allmightychaos/poltergeist-ha/validate.yml?label=validate)](https://github.com/allmightychaos/poltergeist-ha/actions/workflows/validate.yml)
[![Lizenz: MIT](https://img.shields.io/github/license/allmightychaos/poltergeist-ha)](LICENSE)

</div>

![Poltergeist-Gerät in Home Assistant mit Buttons, Energieplan-Auswahl und Anzeigen](docs/images/device.png)

> Die Screenshots zeigen die englische Oberfläche.

## Funktionen

- Ein Eintrag je PC, beliebig viele PCs.
- Buttons (Entsperren, Sperren, Energiesparmodus, Herunterfahren, Abmelden, Spiel starten), Energieplan-Auswahl, Anzeigen (Gesperrt, Spiel läuft, Erreichbar) und eine Update-Entität ("Programm", Poltergeist ab 0.7) für Poltergeist-Updates am PC.
- Der PC beschreibt sich selbst: Neue Add-ons erscheinen ohne Update der Integration.
- Sofortige Statusmeldungen (Poltergeist ab 0.5): Der PC meldet Sperren, Entsperren, Standby und Start selbst.
- Bei ausgeschaltetem PC geht nur "Erreichbar" auf "Aus", ohne Fehler im Protokoll.
- IP-Adresse ändern, ohne Entitäten zu verlieren.

## Schnellstart

1. [Poltergeist](https://github.com/allmightychaos/poltergeist/releases/latest) am PC installieren oder samt Add-ons auf die aktuelle Fassung bringen.
2. [![Im Marketplace öffnen](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=allmightychaos&repository=poltergeist-ha&category=integration) Installieren und Home Assistant neu starten, wenn es dazu auffordert (mit HACS immer neu starten). Der Button öffnet den Marketplace (ab Home Assistant 2026.11) oder [HACS](https://hacs.xyz) (2026.8 bis 2026.10). Verlangt der Marketplace eine Verbindung mit GitHub, diese herstellen und den Button noch einmal anklicken.
3. Am PC das Tray-Menü öffnen (Geister-Symbol neben der Uhr) und "Verbindungscode kopieren" (auf englischem Windows: "Copy connection code") wählen.
4. [![Integration hinzufügen](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=poltergeist) IP-Adresse des PCs eintragen und den Code einfügen.
5. Funktionen ankreuzen.

| Adresse und Code eintragen | Funktionen wählen |
|---|---|
| ![Einrichtungsdialog mit IP-Adresse und Verbindungscode](docs/images/setup.png) | ![Optionen mit der Liste der Funktionen](docs/images/options.png) |

<details>
<summary>Von Hand installieren</summary>

Den Ordner `custom_components/poltergeist` in den Ordner `custom_components` deiner Home-Assistant-Konfiguration kopieren, sodass `<config>/custom_components/poltergeist/manifest.json` existiert. Home Assistant neu starten.

</details>

## Mit deinem KI-Agenten einrichten

Dein Agent braucht Zugriff auf dein Home Assistant. Füge das bei deinem Agenten ein (die Anleitung ist englisch):

```text
Install the Home Assistant integration "Poltergeist" for me. Read
https://raw.githubusercontent.com/allmightychaos/poltergeist-ha/main/docs/INSTALL_FOR_AGENTS.md
first and follow it exactly. Ask me before restarting Home Assistant. I will enter the
connection code myself in the Home Assistant dialog.
```

Dein Agent braucht den Verbindungscode nie. Er ist eine Zugangsberechtigung: Du kopierst ihn und fügst ihn selbst ein.

## Funktionen und Entitäten

| Funktion (Add-on) | Entitäten |
|---|---|
| Entsperren (`unlock`) | Button "Entsperren", Anzeige "Gesperrt" |
| Herunterfahren und Energiesparmodus (`power`) | Buttons "Herunterfahren", "Energiesparmodus", "Abmelden", "Sperren" |
| Energieplan (`powerplan`) | Auswahl "Energieplan" |
| Guild Wars 2 starten (`gw2`) | Button "Spiel starten", Anzeige "Spiel läuft" |

Jeder PC erhält außerdem "Erreichbar" und den Button "Einschalten". "Einschalten" sendet Wake-on-LAN an die vom PC gemeldete(n) MAC-Adresse(n) und funktioniert auch bei ausgeschaltetem PC; BIOS/UEFI und Netzwerkkarte müssen Wake-on-LAN erlauben, eine vorhandene Wake-on-LAN-Integration funktioniert weiter. Mit Poltergeist ab 0.7 erhält jeder PC zudem die Update-Entität "Programm" (installierte und neueste Version, Versionshinweise, "Installieren"); der PC installiert nur eine signierte, höhere Version und nur auf deinen Klick.

Entitäts-IDs beginnen mit dem Gerätenamen, zum Beispiel `button.gaming_pc_entsperren`. Die Liste richtet sich nach den Add-ons am PC.

<details>
<summary>Beispiel: aufwecken, entsperren, Spiel starten</summary>

Das Aufwecken macht der Button "Einschalten". Das Skript bricht ab, wenn der PC nicht kommt oder gesperrt bleibt. Das Entsperren wird nie automatisch wiederholt.

```yaml
script:
  pc_aufwecken_und_spiel:
    alias: PC aufwecken, entsperren und Spiel starten
    sequence:
      - action: button.press
        target: {entity_id: button.gaming_pc_einschalten}
      - wait_template: "{{ is_state('binary_sensor.gaming_pc_erreichbar', 'on') }}"
        timeout: "00:05:00"
        continue_on_timeout: false
      - action: button.press
        target: {entity_id: button.gaming_pc_entsperren}
      - wait_template: "{{ is_state('binary_sensor.gaming_pc_gesperrt', 'off') }}"
        timeout: "00:01:00"
        continue_on_timeout: false
      - delay: 10
      - action: button.press
        target: {entity_id: button.gaming_pc_spiel_starten}
```

</details>

## Probleme?

<details>
<summary>"Der PC ist nicht erreichbar" beim Hinzufügen</summary>

Prüfe, ob der PC an ist, die IP-Adresse stimmt und der PC die Adresse von Home Assistant zulässt (Firewall-Regel aus dem Poltergeist-Setup).

</details>

<details>
<summary>"Der PC hat den Verbindungscode abgelehnt"</summary>

Kopiere am Tray einen frischen Code und versuche es noch einmal.

</details>

<details>
<summary>"Diese Poltergeist-Version ist zu alt", oder ein Add-on ohne Bedienelemente</summary>

Poltergeist und alle Add-ons am PC auf 0.4 oder neuer aktualisieren.

</details>

Weitere Fälle (erneute Anmeldung, "anderer PC", falsche Namen): [docs/DETAILS.de.md](docs/DETAILS.de.md#fehlersuche). Mehr zu Abfrage, IP-Wechsel, Optionen und Entwicklung: [docs/DETAILS.de.md](docs/DETAILS.de.md).

## Sicherheit

> [!WARNING]
> Der Verbindungscode enthält Token und Geheimnis. Behandle ihn wie ein Passwort: nicht posten, nicht auf Screenshots zeigen.

- Die Verbindung zwischen Home Assistant und dem PC ist einfaches HTTP im lokalen Netz. Gib den Port des PCs nicht ins Internet frei.
- Die PIN bleibt auf dem PC und geht nie durch Home Assistant. Das Entsperren nutzt eine Einmal-Aufgabe, das Geheimnis wird nie übertragen.
- Code bekannt geworden? Siehe [Bekannt gewordenen Code ersetzen](docs/DETAILS.de.md#bekannt-gewordenen-code-ersetzen).

## Problem melden

[Problem melden](https://github.com/allmightychaos/poltergeist-ha/issues) auf GitHub. Poste niemals den Verbindungscode; entferne ihn vorher aus Protokollen und Screenshots.

## Lizenz

[MIT](LICENSE). Sie gilt nur für die Integration, nicht für das Windows-Programm Poltergeist. Dies ist ein unabhängiges Projekt und steht in keiner Verbindung zu Home Assistant oder Nabu Casa.
