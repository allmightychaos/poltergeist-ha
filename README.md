<div align="center">

<img src="custom_components/poltergeist/brand/icon.png" width="120" alt="Poltergeist ghost icon">

# Poltergeist for Home Assistant

**Unlock, lock, sleep and shut down your Windows PC, switch its power plan and start a game, all from Home Assistant.**

English · [Deutsch](README.de.md)

[![HACS: Custom](https://img.shields.io/badge/HACS-Custom-orange.svg)](https://hacs.xyz)
[![Home Assistant 2026.8+](https://img.shields.io/badge/Home%20Assistant-2026.8%2B-18bcf2.svg)](https://www.home-assistant.io)
[![Release](https://img.shields.io/github/v/release/allmightychaos/poltergeist-ha)](https://github.com/allmightychaos/poltergeist-ha/releases)
[![Validate](https://img.shields.io/github/actions/workflow/status/allmightychaos/poltergeist-ha/validate.yml?label=validate)](https://github.com/allmightychaos/poltergeist-ha/actions/workflows/validate.yml)
[![License: MIT](https://img.shields.io/github/license/allmightychaos/poltergeist-ha)](LICENSE)

</div>

> [!IMPORTANT]
> This integration needs the Windows program **Poltergeist 0.4 or newer** on your PC (0.5 or newer for live updates; older versions keep working by polling). Install Poltergeist from the releases at [github.com/allmightychaos/poltergeist](https://github.com/allmightychaos/poltergeist/releases).

> [!NOTE]
> Texts of this integration follow the Home Assistant language (German or English). The Windows program itself follows the language of Windows from Poltergeist 0.6 on (before that it is German only); this README gives the English labels and, where needed, the German ones.

![Poltergeist device in Home Assistant with buttons, a power plan select and indicators](docs/images/device.png)

## Features

- One entry per PC, any number of PCs.
- Buttons (Unlock, Lock, Sleep, Shut down, Log off, Start game), a power plan select, indicators (Locked, Game running, Reachable) and, with Poltergeist 0.7 or newer, an update entity ("Software") that installs Poltergeist updates on the PC.
- The PC describes itself: new add-ons on the PC show up without updating the integration.
- With Poltergeist 0.5 or newer the PC reports locking, unlocking, sleep and start itself, so the entities are up to date at once.
- Works while the PC is off: only "Reachable" turns off, nothing is logged as an error.
- Change the IP address without losing the entities.

## Quick start

1. Update Poltergeist and its add-ons on the PC to the current version.
2. [![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=allmightychaos&repository=poltergeist-ha&category=integration) Download it and restart Home Assistant.
3. On the PC, open the tray menu (ghost icon next to the clock) and choose **"Copy connection code"** (on a German Windows or with Poltergeist before 0.6: "Verbindungscode kopieren").
4. [![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=poltergeist) Enter the IP address of the PC and paste the code.
5. Tick the functions you want. Done.

| Enter address and code | Choose functions |
|---|---|
| ![Setup dialog with IP address and connection code](docs/images/setup.png) | ![Options dialog with the list of functions](docs/images/options.png) |

<details>
<summary>Manual install without HACS</summary>

Copy `custom_components/poltergeist` into the `custom_components` folder of your Home Assistant configuration, so that `<config>/custom_components/poltergeist/manifest.json` exists. Restart Home Assistant.

</details>

## Set it up with your AI agent

Let your agent do the work. It must have access to your Home Assistant. Paste this into your agent:

```text
Install the Home Assistant integration "Poltergeist" for me. Read
https://raw.githubusercontent.com/allmightychaos/poltergeist-ha/main/docs/INSTALL_FOR_AGENTS.md
first and follow it exactly. Ask me before restarting Home Assistant. I will enter the
connection code myself in the Home Assistant dialog.
```

Your agent never needs the connection code. It is a credential: you copy it and paste it yourself.

## Functions and entities

| Function (add-on) | Entities |
|---|---|
| Unlock (`unlock`) | Button "Unlock", indicator "Locked" |
| Shut down and sleep (`power`) | Buttons "Shut down", "Sleep", "Log off", "Lock" |
| Power plan (`powerplan`) | Select "Power plan" |
| Start Guild Wars 2 (`gw2`) | Button "Start game", indicator "Game running" |

With Poltergeist 0.7 or newer every PC also has an update entity "Software" (installed and latest version, release notes, "Install"; the PC only installs a signed, higher version, and only on your click). Every PC also gets "Reachable" and a button "Power on" (Wake-on-LAN to the MAC address(es) the PC reported; it works while the PC is off, so the BIOS/UEFI and the network card must allow Wake-on-LAN; an existing Wake-on-LAN integration keeps working too). Entity IDs start with the device name, for example `button.gaming_pc_unlock`. The list depends on the add-ons installed on the PC.

<details>
<summary>Example: wake up, unlock, start the game</summary>

Waking up uses the "Power on" button. The script stops if the PC does not come up or stays locked. Unlocking is never repeated automatically.

```yaml
script:
  pc_wake_and_game:
    alias: Wake the PC, unlock it and start the game
    sequence:
      - action: button.press
        target: {entity_id: button.gaming_pc_power_on}
      - wait_template: "{{ is_state('binary_sensor.gaming_pc_reachable', 'on') }}"
        timeout: "00:05:00"
        continue_on_timeout: false
      - action: button.press
        target: {entity_id: button.gaming_pc_unlock}
      - wait_template: "{{ is_state('binary_sensor.gaming_pc_locked', 'off') }}"
        timeout: "00:01:00"
        continue_on_timeout: false
      - delay: 10
      - action: button.press
        target: {entity_id: button.gaming_pc_start_game}
```

</details>

## Problems?

<details>
<summary>"The PC is not reachable" while adding</summary>

Check that the PC is on, the IP address is right and the PC allows the address of Home Assistant (firewall rule from the Poltergeist setup).

</details>

<details>
<summary>"The PC rejected the connection code"</summary>

Copy a fresh code from the tray and try again.

</details>

<details>
<summary>"Poltergeist is too old", or an add-on shows no controls</summary>

Update Poltergeist and all add-ons on the PC to 0.4 or newer.

</details>

More cases (re-authentication, "different PC", wrong names): [docs/DETAILS.md](docs/DETAILS.md#troubleshooting). More about polling, IP changes, options and development: [docs/DETAILS.md](docs/DETAILS.md).

## Security

> [!WARNING]
> The connection code contains the token and the secret. Treat it like a password: do not post it and keep it out of screenshots.

- The connection between Home Assistant and the PC is plain **HTTP inside your local network**. Do not expose the port of the PC to the internet.
- The PIN stays on the PC and never goes through Home Assistant. Unlocking uses a one-time challenge, so the secret never travels.
- Code leaked? See [replacing a leaked code](docs/DETAILS.md#replacing-a-leaked-code).

## Report a problem

**[Report a problem](https://github.com/allmightychaos/poltergeist-ha/issues)** on GitHub. Please **never post the connection code** (it contains the token and the secret); remove it from logs and screenshots first.

## License

[MIT](LICENSE). It covers the integration only, not the Windows program Poltergeist. This is an independent project, not affiliated with Home Assistant or Nabu Casa.
