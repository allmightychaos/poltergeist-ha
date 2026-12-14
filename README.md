# Poltergeist for Home Assistant

[Deutsche Version](README.de.md)

Control your Windows PC from Home Assistant: unlock it, lock it, sleep, shut down, pick a power plan, start a game, and see whether it is locked or reachable. The PC describes itself, so the integration knows no fixed list of functions: whatever your PC offers shows up as buttons, selects and indicators.

> **Important:** This integration needs the Windows program **Poltergeist 0.4 or newer** on the PC. Its repository and downloads are **not public yet**, so you can only use this integration if you already have Poltergeist. The program's own interface (tray menu, setup, settings) is German so far; this README gives the German labels with a translation.
>
> This is an independent project and is not affiliated with or endorsed by Home Assistant or Nabu Casa.

## Features

- One config entry per PC; any number of PCs.
- Buttons for actions (for example Unlock, Lock, Sleep, Shut down, Log off, Start game), a select for the power plan, yes/no indicators (for example Locked, Game running) and a "Reachable" indicator.
- You choose which functions of a PC to use, in the setup and later in the options. New add-ons on the PC appear there without updating the integration.
- Names are shown in English, or in German when Home Assistant itself is set to German.
- Works while the PC is off: only "Reachable" shows "off", everything else becomes unavailable, and nothing is logged as an error.
- Change the IP address of a PC without losing its entities.

## Requirements

- Home Assistant 2026.8.0 or newer.
- Poltergeist 0.4 or newer on the PC (Windows), with all add-ons updated; English function names need 0.4.1. An add-on from an older version shows up without controls until it is updated.
- Home Assistant must be allowed to reach the PC (the Poltergeist setup asks for the address of Home Assistant and opens the firewall for it).

## Installation

**Update the PC first:** bring Poltergeist and all add-ons to the current version (setup and the zip files of the add-ons).

### With HACS (custom repository)

1. In HACS open the menu (top right) and choose "Custom repositories".
2. Add `https://github.com/allmightychaos/poltergeist-ha` with type "Integration".
3. Search for "Poltergeist" in HACS and download it.
4. Restart Home Assistant.

### Manually

Copy the folder `custom_components/poltergeist` from this repository to the `custom_components` folder of your Home Assistant configuration, so that the result is exactly:

```
<config>/custom_components/poltergeist/manifest.json
<config>/custom_components/poltergeist/__init__.py
...
```

Then restart Home Assistant.

## Adding a PC

1. On the PC, open the Poltergeist tray menu (the ghost icon at the bottom right next to the clock) and choose **"Verbindungscode kopieren"** ("Copy connection code").
2. In Home Assistant: Settings → Devices & services → Add integration → "Poltergeist".
3. Enter the IP address of the PC and paste the connection code.
4. Tick the functions you want to use. The PC appears as a device with its entities.

When the PC is off, its controls are "unavailable" and only "Reachable" shows "off". That is normal and creates no log errors. A function you switched off on the PC (in the Poltergeist settings) is also unavailable for buttons and selects.

### Several PCs

Add the integration again with the values of the other PC. Every PC is its own entry with its own options.

## Changing the IP address

Open the entry, use the three dots → "Reconfigure" and enter the new IP address (the code only if it changed). The PC is recognised by its id (derived from the Windows installation, not from the Poltergeist settings file), not by the address; a different PC is refused. Home Assistant also adopts a new address by itself when DHCP shows that the known device (by its MAC address) got a new one. That only happens if the old address no longer answers and the new one reports the same id.

## Options

Open the entry → gear icon "Configure" to tick the functions again. Deselected entities disappear. A function the PC gets later (for example a new add-on) is offered there but is not selected at first. If the description of the PC changes (add-on updated, new version), Home Assistant fetches it by itself and reloads the entry once.

## Supported functions

The list depends on the add-ons installed on the PC. The add-ons that ship with Poltergeist 0.4:

| Function (add-on) | Entities |
|---|---|
| Unlock (`unlock`) | Button "Unlock"; indicator "Locked" |
| Shut down and sleep (`power`) | Buttons "Shut down", "Sleep", "Log off", "Lock" |
| Power plan (`powerplan`) | Select "Power plan" (names as Windows reports them) |
| Start Guild Wars 2 (`gw2`) | Button "Start game"; indicator "Game running" |

Every PC also gets the indicator "Reachable". Entity names are prefixed with the device name, for example `button.gaming_pc_unlock`.

## How it works

Home Assistant asks the PC (`GET /status`) every **60 seconds** while it answers, and every **15 seconds** while it does not, so that "Reachable" turns on soon after the PC starts. After an action it asks again after 2, 5, 10, 20 and 30 seconds, without repeating the action. Actions are never retried automatically.

The description of the PC (`GET /info`) is fetched when you add it, at start and whenever its checksum in `/status` changes. Entity IDs and unique IDs do not depend on the language; the language only changes the displayed names (restart or reload the entry after changing the language of Home Assistant).

### Network cards and wake-up

Some network cards wake the PC from standby when certain packets arrive. On the developer's PC (Realtek 2.5GbE, S3 standby) polling every 15 seconds did **not** wake it during about 4 minutes of standby; other cards may behave differently. If yours wakes the PC: Device Manager → Network adapters → your card → Properties → Power Management → tick "Only allow a magic packet to wake the computer".

Waking the PC is not part of this integration. Use Wake-on-LAN (for example Home Assistant's `wake_on_lan` integration) with the MAC address of the PC.

## Security

- The connection between Home Assistant and the PC is plain **HTTP inside your local network**, not encrypted. Do not expose the PC's port to the internet.
- Every request carries a token. Anyone on your network who has the token can use the functions that need only the token (for example sleep or shut down).
- **Unlocking** needs more: the PC hands out a one-time challenge and the integration answers it with a value calculated from a secret, so the secret itself never travels. Each challenge works once and for 30 seconds. The PIN is stored on the PC only and never goes through Home Assistant.
- The **connection code** contains the token and the secret. Treat it like a password: do not post it, do not put it in screenshots.
- If a code leaked, replace the token and the secret: tray → "Einstellungen…" (settings) → "Datei öffnen" (open file), change `token` and `secret` to `""` and save. Poltergeist creates new values at the next request, about a minute later at most. Then copy the new code and paste it when Home Assistant asks to re-authenticate.

## Example: wake up, unlock, start the game

Entity names depend on the device name (here "Gaming PC"). Waking up uses your Wake-on-LAN integration (enter the MAC address of the PC). The script stops if the PC does not become reachable in time or stays locked. Unlocking is never repeated automatically.

```yaml
script:
  pc_wake_and_game:
    alias: Wake the PC, unlock it and start the game
    sequence:
      - action: wake_on_lan.send_magic_packet
        data: {mac: "02:00:00:00:00:01"}
      - wait_template: "{{ is_state('binary_sensor.gaming_pc_reachable', 'on') }}"
        timeout: "00:05:00"
        continue_on_timeout: false   # stop if the PC does not come up
      - action: button.press
        target: {entity_id: button.gaming_pc_unlock}
      - wait_template: "{{ is_state('binary_sensor.gaming_pc_locked', 'off') }}"
        timeout: "00:01:00"
        continue_on_timeout: false   # stop if the PC stays locked
      - delay: 10
      - action: button.press
        target: {entity_id: button.gaming_pc_start_game}
```

## Troubleshooting

- **"The PC is not reachable" while adding:** check that the PC is on, that the IP address is right and that the PC allows the address of Home Assistant (the firewall rule from the Poltergeist setup).
- **"The PC rejected the connection code":** copy a fresh code from the tray.
- **"Poltergeist is too old":** update Poltergeist on the PC to 0.4 or newer.
- **An add-on shows no controls:** it is from an older version; update it on the PC.
- **Home Assistant asks to re-authenticate:** the PC has a new token (for example after a reinstall). Paste a fresh code; this works with the same entry as long as it is the same Windows installation.
- **"The PC rejected the answer" when unlocking:** only the secret changed. Copy a new code and paste it under "Reconfigure". No re-authentication is requested in this case.
- **"This is a different PC":** after reinstalling Windows the PC has a new id. Delete the entry and add the PC again.
- **Wrong names after changing the language:** reload the entry or restart Home Assistant.

## Removal

Settings → Devices & services → Poltergeist → three dots on the entry → "Delete". The PC does not notice. To remove the integration completely, also remove it in HACS (or delete the folder `custom_components/poltergeist`) and restart Home Assistant.

## Development

Tests (Python 3.14 or newer, best in a virtual environment outside the repository):

```
pip install -r requirements_test.txt
python -m pytest
```

`tests/fake_pc.py` simulates a PC with the contract of Poltergeist 0.4. `tests/test_e2e.py` (optional, Windows only) starts the real `Poltergeist.exe` as a host with its own data folder on a free localhost port; it is skipped when the executable is not built. On Windows the Home Assistant test package only runs with two placeholder modules `fcntl` and `resource` on the search path (`PYTHONPATH`); they are not used by the tests. On Linux this is not needed.

The icon for HACS and Home Assistant is in `custom_components/poltergeist/brand/icon.png`.

## License

[MIT](LICENSE). This covers the integration only, not the Windows program Poltergeist.
