<div align="center">

<img src="custom_components/poltergeist/brand/icon.png" width="120" alt="Poltergeist-Geistersymbol">

# Poltergeist für Home Assistant

**Steuere deinen Windows-PC aus Home Assistant: entsperren, sperren, Energiesparmodus, herunterfahren, Energieplan wechseln und Spiel starten.**

[English](README.md) · Deutsch

[![HACS: Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
[![Home Assistant 2026.8+](https://img.shields.io/badge/Home%20Assistant-2026.8%2B-18bcf2.svg)](https://www.home-assistant.io)
[![Release](https://img.shields.io/github/v/release/allmightychaos/poltergeist-ha)](https://github.com/allmightychaos/poltergeist-ha/releases)
[![Validate](https://img.shields.io/github/actions/workflow/status/allmightychaos/poltergeist-ha/validate.yml?label=validate)](https://github.com/allmightychaos/poltergeist-ha/actions/workflows/validate.yml)
[![Lizenz: MIT](https://img.shields.io/github/license/allmightychaos/poltergeist-ha)](LICENSE)

</div>

> [!IMPORTANT]
> Die Integration braucht das Windows-Programm **Poltergeist ab 0.4** auf deinem PC (ab 0.5 für sofort aktuelle Anzeigen; ältere Fassungen laufen weiter per Abfrage). Installiere Poltergeist von den Releases unter [github.com/allmightychaos/poltergeist](https://github.com/allmightychaos/poltergeist/releases).

> [!NOTE]
> Die Texte der Integration folgen der Sprache von Home Assistant (Deutsch oder Englisch). Das Windows-Programm selbst (Tray-Menü, Setup) folgt ab Poltergeist 0.6 der Sprache von Windows (davor nur Deutsch); diese README nennt die deutschen Beschriftungen und, wo nötig, die englischen.

![Poltergeist-Gerät in Home Assistant mit Buttons, Energieplan-Auswahl und Anzeigen](docs/images/device.png)

> Die Screenshots zeigen die englische Oberfläche.

## Funktionen

- Ein Eintrag je PC, beliebig viele PCs.
- Buttons (Entsperren, Sperren, Energiesparmodus, Herunterfahren, Abmelden, Spiel starten), eine Energieplan-Auswahl, Anzeigen (Gesperrt, Spiel läuft, Erreichbar) und mit Poltergeist ab 0.7 eine Update-Entität ("Programm"), die Poltergeist-Updates am PC installiert.
- Der PC beschreibt sich selbst: Neue Add-ons am PC erscheinen ohne Update der Integration.
- Mit Poltergeist ab 0.5 meldet der PC Sperren, Entsperren, Standby und Start selbst, die Entitäten sind sofort aktuell.
- Funktioniert bei ausgeschaltetem PC: Nur "Erreichbar" geht auf "Aus", es gibt keine Fehler im Protokoll.
- IP-Adresse ändern, ohne die Entitäten zu verlieren.

## Schnellstart

1. Poltergeist und seine Add-ons am PC auf die aktuelle Fassung bringen.
2. [![In HACS öffnen](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=allmightychaos&repository=poltergeist-ha&category=integration) Herunterladen und Home Assistant neu starten.
3. Am PC das Tray-Menü öffnen (Geister-Symbol neben der Uhr) und **"Verbindungscode kopieren"** (auf englischem Windows: "Copy connection code") wählen.
4. [![Integration hinzufügen](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=poltergeist) IP-Adresse des PCs eintragen und den Code einfügen.
5. Funktionen ankreuzen. Fertig.

| Adresse und Code eintragen | Funktionen wählen |
|---|---|
| ![Einrichtungsdialog mit IP-Adresse und Verbindungscode](docs/images/setup.png) | ![Optionen mit der Liste der Funktionen](docs/images/options.png) |

<details>
<summary>Von Hand installieren, ohne HACS</summary>

Den Ordner `custom_components/poltergeist` in den Ordner `custom_components` deiner Home-Assistant-Konfiguration kopieren, sodass `<config>/custom_components/poltergeist/manifest.json` existiert. Home Assistant neu starten.

</details>

## Mit deinem KI-Agenten einrichten

Lass deinen Agenten die Arbeit machen. Er braucht Zugriff auf dein Home Assistant. Füge das bei deinem Agenten ein (die Anleitung ist englisch, das ist so gewollt):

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

Mit Poltergeist ab 0.7 hat jeder PC außerdem eine Update-Entität "Programm" (installierte und neueste Version, Versionshinweise, "Installieren"; der PC installiert nur eine signierte, höhere Version und nur auf deinen Klick). Jeder PC bekommt außerdem "Erreichbar" und einen Button "Einschalten" (Wake-on-LAN an die MAC-Adresse(n), die der PC gemeldet hat; er geht auch bei ausgeschaltetem PC, dafür muss das BIOS/UEFI und die Netzwerkkarte Wake-on-LAN erlauben; eine vorhandene Wake-on-LAN-Integration funktioniert weiter). Entitäts-IDs beginnen mit dem Gerätenamen, zum Beispiel `button.gaming_pc_entsperren`. Die Liste richtet sich nach den Add-ons am PC.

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

- Die Verbindung zwischen Home Assistant und dem PC ist einfaches **HTTP im lokalen Netz**. Gib den Port des PCs nicht ins Internet frei.
- Die PIN bleibt auf dem PC und geht nie durch Home Assistant. Das Entsperren nutzt eine Einmal-Aufgabe, das Geheimnis wird nie übertragen.
- Code bekannt geworden? Siehe [Bekannt gewordenen Code ersetzen](docs/DETAILS.de.md#bekannt-gewordenen-code-ersetzen).

## Problem melden

**[Problem melden](https://github.com/allmightychaos/poltergeist-ha/issues)** auf GitHub. Poste bitte **niemals den Verbindungscode** (er enthält Token und Geheimnis); entferne ihn vorher aus Protokollen und Screenshots.

## Lizenz

[MIT](LICENSE). Sie gilt nur für die Integration, nicht für das Windows-Programm Poltergeist. Dies ist ein unabhängiges Projekt und steht in keiner Verbindung zu Home Assistant oder Nabu Casa.
