# Details

Back to the [README](../README.md) · [Deutsch](DETAILS.de.md)

The Windows program itself is German so far, so its labels are given in German with a translation. Texts of the integration follow the Home Assistant language.

## Requirements

- Home Assistant 2026.8.0 or newer.
- Poltergeist 0.4 or newer on the PC (Windows; 0.7 or newer for the update entity), with all add-ons updated. English function names need 0.4.1, and 0.5 is needed for live updates (the PC reports changes itself; older versions are polled). An add-on from an older version shows up without controls until it is updated.
- Home Assistant must be allowed to reach the PC (the Poltergeist setup asks for the address of Home Assistant and opens the firewall for it).

## Installation in detail

**Update the PC first:** bring Poltergeist and all add-ons to the current version (setup and the zip files of the add-ons).

Without the button, on Home Assistant 2026.11 or newer: Settings → Marketplace → "Add from link", enter `https://github.com/allmightychaos/poltergeist-ha` and select "Add". The Marketplace needs a GitHub connection for this and asks for it. Then open "Poltergeist" in the list, install it and restart Home Assistant if it asks you to.

Without the button, on Home Assistant 2026.8 to 2026.10 with HACS: in HACS open the menu (top right) and choose "Custom repositories", add `https://github.com/allmightychaos/poltergeist-ha` with type "Integration", search for "Poltergeist", download it and restart Home Assistant. When you update to 2026.11, the Marketplace takes over an integration installed with HACS.

Manually: copy the folder `custom_components/poltergeist` to the `custom_components` folder of your Home Assistant configuration, so that the result is exactly:

```
<config>/custom_components/poltergeist/manifest.json
<config>/custom_components/poltergeist/__init__.py
...
```

Then restart Home Assistant. For an installation by an AI agent see [INSTALL_FOR_AGENTS.md](INSTALL_FOR_AGENTS.md).

## Adding a PC

1. On the PC, open the Poltergeist tray menu (the ghost icon at the bottom right next to the clock) and choose "Copy connection code" (on a German Windows or with Poltergeist before 0.6: "Verbindungscode kopieren").
2. In Home Assistant: Settings → Devices & services → Add integration → "Poltergeist".
3. Enter the IP address of the PC and paste the connection code.
4. Tick the functions you want to use. The PC appears as a device with its entities.

When the PC is off, its controls are "unavailable" and only "Reachable" shows "off". That is normal and creates no log errors. A function you switched off on the PC (in the Poltergeist settings) is also unavailable for buttons and selects.

### Several PCs

Add the integration again with the values of the other PC. Every PC is its own entry with its own options.

## Changing the IP address

Open the entry, use the three dots → "Reconfigure" and enter the new IP address (the code only if it changed). The PC is recognised by its id (derived from the Windows installation, not from the Poltergeist settings file), not by the address; a different PC is refused. Home Assistant also adopts a new address by itself when DHCP shows that the known device (by its MAC address) got a new one. That only happens if the old address no longer answers and the new one reports the same id.

## Updating Poltergeist from Home Assistant

With Poltergeist 0.7 or newer every PC has an update entity ("Software"). The PC checks the GitHub releases once a day and reports the result with every poll; the entity shows the installed and the latest version and links the release notes. "Install" asks the PC to install the update (`POST /update/install`): it only installs a signed, higher version, replaces the program and the installed add-ons and restarts itself. This takes about a minute; "Reachable" turns off briefly and the entity shows "in progress" until the PC is back. If the new version does not start within 60 seconds, the PC puts the old one back (the entity then shows the old version again). A PC with a running action or update answers "busy" and nothing happens. A second click within 60 seconds is refused. Poltergeist never updates by itself.

## Options

Open the entry → gear icon "Configure" to tick the functions again. Deselected entities disappear. A function the PC gets later (for example a new add-on) is offered there but is not selected at first. If the description of the PC changes (add-on updated, new version), Home Assistant fetches it by itself and reloads the entry once.

## How it works

Integration and Poltergeist share the major and minor version (0.5.x belongs to 0.5.x); each side counts its patch versions on its own.

With Poltergeist 0.5 or newer the PC reports changes itself. At the first contact the integration subscribes at the PC (`POST /subscribe`, with a webhook of its own per entry); the PC then posts the events `changed` (locked, unlocked, signed in or out, started, woke up), `suspend` and `shutdown` to Home Assistant, always to the address the subscription came from. A report never carries state: Home Assistant asks `/status` afterwards. On `suspend`, "Reachable" turns off and Home Assistant asks only every 10 minutes as a fallback in case the report after waking up is lost, until the PC answers or reports again. Updating an entity by hand asks at once but never wakes the PC. On `shutdown` it keeps asking every 15 s. The PC repeats a lost report for about 5 minutes after start and wake-up. Home Assistant must be reachable from the PC at its usual port (the one the integration reads from the Home Assistant configuration); with Docker and a different published port the PC cannot report and stays polled. A PC reports to one Home Assistant instance only: the last one that subscribed. The webhook accepts requests from the local network only (`local_only`: the PC must reach Home Assistant over a private address); its 64-character id is the secret, so do not post it. Older Poltergeist versions have no `/subscribe` and stay polled. The PC reports over plain http only: if Home Assistant itself serves https (a certificate configured in its `http` settings), the integration does not subscribe and the PC stays polled. A reverse proxy in front is fine, since the Home Assistant port stays http.

Polling stays as the fallback (crash, power cut). Home Assistant asks the PC (`GET /status`) every 60 seconds while it answers, and every 15 seconds while it does not, so that "Reachable" turns on soon after the PC starts. After an action it asks again after 2, 5, 10, 20 and 30 seconds; actions are never retried automatically.

The description of the PC (`GET /info`) is fetched when you add it, at start and whenever its checksum in `/status` changes. Entity IDs and unique IDs do not depend on the language; the language only changes the displayed names (restart or reload the entry after changing the language of Home Assistant). If Home Assistant runs in English, entities are named in English (`binary_sensor.gaming_pc_reachable` and so on); existing entities keep their ID.

### Network cards and wake-up

Some network cards wake the PC from standby when certain packets arrive. On one test PC (S3 standby) polling every 15 seconds did not wake it during about 4 minutes of standby; other cards may behave differently. If yours wakes the PC: Device Manager → Network adapters → your card → Properties → Power Management → tick "Only allow a magic packet to wake the computer".

Every PC has a button "Power on" (`mdi:power`, belongs to the device, not to an add-on). It sends a Wake-on-LAN magic packet (UDP, port 9) to the MAC address(es) the PC reported in `/info`, as a broadcast to `255.255.255.255` and, if the address of the PC lies in a network of Home Assistant's host, also to that network's broadcast address. It is available while the PC is off (unavailable only if no MAC address is known) and is not an error if the PC already runs. After a press Home Assistant asks every 15 s, even out of the 10-minute wait in standby, so "Reachable" soon turns on. The BIOS/UEFI and the network card must allow Wake-on-LAN, and Home Assistant must be in the same network (a Docker network without host networking may not reach it). Existing Wake-on-LAN integrations keep working; the button can simply be ignored.

## Security in detail

- The connection between Home Assistant and the PC is plain HTTP inside your local network, not encrypted. Do not expose the PC's port to the internet.
- Every request carries a token. Anyone on your network who has the token can use the functions that need only the token (for example sleep or shut down).
- Unlocking needs more: the PC hands out a one-time challenge and the integration answers it with a value calculated from a secret, so the secret itself never travels. Each challenge works once and for 30 seconds. The PIN is stored on the PC only and never goes through Home Assistant.
- The connection code contains the token and the secret. Treat it like a password: do not post it, do not put it in screenshots.

### Replacing a leaked code

Tray → "Einstellungen…" (settings) → "Datei öffnen" (open file), change `token` and `secret` to `""` and save. Poltergeist creates new values at the next request, about a minute later at most. Then copy the new code and paste it when Home Assistant asks to re-authenticate.

## Troubleshooting

- **"The PC is not reachable" while adding:** check that the PC is on, that the IP address is right and that the PC allows the address of Home Assistant (the firewall rule from the Poltergeist setup).
- **"The PC rejected the connection code":** copy a fresh code from the tray.
- **"Poltergeist is too old":** update Poltergeist on the PC to 0.4 or newer.
- **An add-on shows no controls:** it is from an older version; update it on the PC.
- **Home Assistant asks to re-authenticate:** the PC has a new token (for example after a reinstall). Paste a fresh code; this works with the same entry as long as it is the same Windows installation.
- **"The PC rejected the answer" when unlocking:** only the secret changed. Copy a new code and paste it under "Reconfigure". No re-authentication is requested in this case.
- **"This is a different PC":** after reinstalling Windows the PC has a new id. Delete the entry and add the PC again.
- **"The PC is installing a Poltergeist update at the moment":** the PC installs an update and blocks actions for a short while. Wait about a minute.
- **"The PC is busy (an action or an update is running)":** the PC did not start the installation because something else is running. Try again in a moment.
- **"No update is available on the PC":** the PC knows no newer, installable version. It checks the releases once a day.
- **"The PC accepts this action only once in a while" when installing:** a second click within 60 seconds. Wait and try again.
- **Wrong names after changing the language:** reload the entry or restart Home Assistant.

## Removal

Settings → Devices & services → Poltergeist → three dots on the entry → "Delete". The PC does not notice. To remove the integration completely, also uninstall it in the Marketplace or in HACS (or delete the folder `custom_components/poltergeist`) and restart Home Assistant.

## Development

Tests (Python 3.14 or newer, best in a virtual environment outside the repository):

```
pip install -r requirements_test.txt
python -m pytest
```

`tests/fake_pc.py` simulates a PC with the contract of Poltergeist 0.5 to 0.7. `tests/test_e2e.py` (optional, Windows only) starts the real `Poltergeist.exe` as a host with its own data folder on a free localhost port; it is skipped when the executable is not built. On Windows the Home Assistant test package only runs with two placeholder modules `fcntl` and `resource` on the search path (`PYTHONPATH`); they are not used by the tests. On Linux this is not needed.

The icon for the Marketplace, HACS and Home Assistant is in `custom_components/poltergeist/brand/icon.png`.
