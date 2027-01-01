# Installing Poltergeist: guide for AI agents

Setup guide for the Home Assistant integration Poltergeist, which controls a Windows PC (unlock, lock, sleep, shut down, power plan, start a game, update Poltergeist). Read this entire file before starting, follow the steps in order, and do not skip checks.

## Rules (read first)

1. **The connection code is a credential.** The user copies it from the PC and enters it **themselves** in the Home Assistant dialog. Never ask for it in chat. Never print, log or store it (no file, no shell history, no note, no API call from you). If the user pastes it to you anyway, do not repeat it, and tell them to replace it afterwards (see [Replacing a leaked code](DETAILS.md#replacing-a-leaked-code)).
2. **Sign-ins, approvals, warnings and the PIN are for the user only.** This covers Windows admin prompts, the GitHub connection and the warnings of the Marketplace. Never enter a PIN or a password. Never create antivirus or firewall exceptions on the PC.
3. **Never press Power on, Unlock, Lock, Log off, Sleep, Shut down or install the update ("Install" on the update entity) without asking the user first, not even as a test.** They affect a real PC (it may be in use); Power on wakes it, and the update restarts the Poltergeist program on the PC.
4. **Never retry Unlock automatically.** Wrong attempts can lock Windows Hello. If an unlock fails, stop and report.
5. **Do not expose the port of the PC (default 8766) to the internet.** The connection is plain HTTP for the local network only. No port forwarding, no reverse proxy.
6. **Ask before restarting Home Assistant.** A restart interrupts automations.
7. Change nothing outside this task. Do not edit other integrations or the Home Assistant configuration beyond the folder `custom_components/poltergeist`.

## Preconditions (check each, report the result)

| # | Precondition | How to check | Expected |
|---|---|---|---|
| 1 | Home Assistant 2026.8.0 or newer | `ha core info` (HAOS/Supervised), or `GET /api/config` and read `version`, or Settings → About | version >= 2026.8.0. If older: stop, tell the user to update Home Assistant. |
| 2 | You can write to the `custom_components` folder | Locate the config folder (`/config` on Home Assistant OS, the folder containing `configuration.yaml` elsewhere). List `<config>/custom_components/` (create it if missing). | Folder exists and is writable. |
| 3 | The Windows program Poltergeist 0.4 or newer runs on the PC | Ask the user: "Is Poltergeist 0.4 or newer installed on the PC, with the add-ons you want?" It is available from the releases at https://github.com/allmightychaos/poltergeist/releases; the user installs it (it needs admin approval on the PC), you cannot do it for them. | User says yes. If not, stop. |
| 4 | The PC is on and Home Assistant can reach it | From the Home Assistant host (not your own machine, the PC only allows Home Assistant's address): `curl -s -o /dev/null -w "%{http_code}" http://<pc-ip>:8766/status` | `403` (answered, token missing) or `200`. No answer or timeout: PC off, wrong IP, or firewall. Ask the user to check. Do not send any token. |
| 5 | Marketplace or HACS is available (only for route A) | Home Assistant 2026.11 or newer: `components` in `GET /api/config` contains `marketplace`, or Settings → Marketplace exists (built in, but the user may have disabled it). 2026.8 to 2026.10: Settings → Devices & services shows "HACS", or `<config>/custom_components/hacs/` exists. | Present. Otherwise use the manual route. Do not install HACS on 2026.11 or newer, Home Assistant blocks it. |

The port is normally 8766 but is part of the connection code; ask the user for the IP address of the PC, not for the code.

## Step 1: install the files

### Route A: Marketplace or HACS (preferred)

1. Give the user this link (they open it while logged in to their Home Assistant as an administrator):
   `https://my.home-assistant.io/redirect/marketplace_repository/?owner=allmightychaos&repository=poltergeist-ha&category=integration`
   It opens the Marketplace on 2026.11 or newer and HACS on older versions.
2. Marketplace: on first use the user accepts its warning. If it asks to connect GitHub, the user does so (Home Assistant shows a code to enter on GitHub) and opens the link again. Then the user confirms adding the custom repository. Without the link: Settings → Marketplace → "Add from link", enter `https://github.com/allmightychaos/poltergeist-ha`, select "Add", then open "Poltergeist" in the list.
   HACS: if the repository is not in the list, add `https://github.com/allmightychaos/poltergeist-ha` in HACS → menu (top right) → Custom repositories, type "Integration".
3. The user selects "Install" and confirms the dialog (in HACS: "Download").
4. Expected result: `<config>/custom_components/poltergeist/manifest.json` exists and contains `"domain": "poltergeist"`.

### Route B: manual

1. Get the repository `https://github.com/allmightychaos/poltergeist-ha` (release archive or `git clone`).
2. Copy only the folder `custom_components/poltergeist` to `<config>/custom_components/poltergeist`.
3. Expected result: `<config>/custom_components/poltergeist/manifest.json` and `__init__.py` exist directly in that folder (not one folder deeper).

## Step 2: restart Home Assistant if needed (ask first)

A restart is needed after the manual route, after HACS, and when the Marketplace asks for it (Settings → System → Repairs). Otherwise Home Assistant 2026.11 or newer has loaded the integration and opens its setup dialog: continue with step 3.

If a restart is needed, say: "Poltergeist is installed. Home Assistant needs a restart to load it. May I restart it now?" Wait for a clear yes. Then restart (Settings → System → Restart, `ha core restart`, or the API service `homeassistant.restart`).

Expected result: Settings → Devices & services → Add integration lists "Poltergeist". Check the Home Assistant log for errors mentioning `poltergeist`; there should be none.

## Step 3: add the PC (the user does the entry)

1. Tell the user to open this link (or Settings → Devices & services → Add integration → "Poltergeist"):
   `https://my.home-assistant.io/redirect/config_flow_start/?domain=poltergeist`
2. Tell the user to get the code on the PC: tray menu (ghost icon next to the clock) → "Copy connection code" (on a German Windows or with Poltergeist before 0.6: "Verbindungscode kopieren"). Windows may ask for admin approval; that is theirs to confirm. The code starts with `PG1.`.
3. The dialog has these fields:

| Field | Content |
|---|---|
| IP address of the PC | The address of the PC, for example `192.0.2.10`. You may help the user find it. |
| Connection code | **Only the user** pastes it. Do not type, read or store it. |

4. Next step in the dialog: "Choose functions". Ask the user which functions they want (Unlock, Shut down and sleep, Power plan, Start Guild Wars 2; the list depends on the add-ons on the PC). They tick them and submit.

Expected result: a device with the PC's name appears under Settings → Devices & services → Poltergeist.

## Step 4: verify (read only)

- Entities exist. With `GET /api/states` or Developer tools → States, look for entity IDs starting with the device name, for example `binary_sensor.gaming_pc_reachable`, `binary_sensor.gaming_pc_locked`, `button.gaming_pc_unlock`, `select.gaming_pc_power_plan`, and with Poltergeist 0.7 or newer `update.gaming_pc_software` (German: "Programm"). Names follow the Home Assistant language (for example `button.gaming_pc_entsperren` in German).
- "Reachable" (`binary_sensor.<device>_reachable`) is `on` while the PC is on. When the PC is off it is `off` and all other entities are `unavailable`. That is normal.
- Do **not** press any button or the update's "Install" to test (see rule 3). If the user wants a test, ask which one and wait for a yes.

## Optional: example script

Waking up uses the PC's "Power on" button (Wake-on-LAN; the BIOS and network card must allow it). Replace the entity IDs with the real ones, and ask before adding it.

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

The script stops if the PC does not come up or stays locked, and it never repeats the unlock. Keep it that way.

## Troubleshooting

| Message or symptom | Cause | Fix |
|---|---|---|
| "The PC is not reachable." | PC off, wrong IP, or the PC does not allow Home Assistant's address (firewall rule from the Poltergeist setup). | Repeat precondition 4 from the Home Assistant host. Ask the user to check the PC, the IP address and the address entered in the Poltergeist setup. Never open the firewall yourself. |
| "The connection code is not valid." | The code was not copied completely. | User copies it again completely (starts with `PG1.`). |
| "The PC rejected the connection code." | Old or wrong code. | User copies a fresh code from the tray. |
| "This version of Poltergeist is too old." | Poltergeist older than 0.4. | User updates Poltergeist on the PC. |
| "This is not a valid IP address or name." | Typo in the address field. | Correct the address. |
| Add-on shows no controls | The add-on is from an older version. | User updates the add-on on the PC. |
| "Connect again" appears | The PC has a new token (for example after a reinstall). | User pastes a fresh code in that dialog. |
| "The PC rejected the answer." when unlocking | The secret changed. | User copies a new code and enters it under the entry's three dots → "Reconfigure". Do not retry the unlock. |
| "The PC accepts this action only once in a while." | Rate limit on the PC. When installing the update: a second click within 60 seconds. | Wait and let the user try again. Do not loop. |
| "The PC is installing a Poltergeist update at the moment." (`updating`) | The PC installs an update and blocks actions for a short while. | Wait about a minute. Do not retry in a loop. |
| "The PC is busy (an action or an update is running)." (`update_busy`) | The PC runs an action or an update, so it does not start the installation. | Wait a moment and let the user try again. |
| "No update is available on the PC." (`no_update`) | The PC knows no newer, installable version. | Nothing to do; the PC checks the releases once a day. |
| "This is a different PC." | After a Windows reinstall the PC has a new id. | Delete the entry and add the PC again. |
| "Poltergeist" is not listed under Add integration | Files in the wrong place or no restart. | Check `<config>/custom_components/poltergeist/manifest.json`, then restart (ask first). |
| Names in the wrong language | Language changed after setup. | Reload the entry or restart Home Assistant (ask first). |
| Everything `unavailable` | PC is off or asleep. | Normal. Only "Reachable" shows `off`. |

More: [DETAILS.md](DETAILS.md).

## Uninstall

1. Settings → Devices & services → Poltergeist → three dots on the entry → "Delete". The PC does not notice.
2. Uninstall the integration in the Marketplace or in HACS, or delete the folder `<config>/custom_components/poltergeist`.
3. Restart Home Assistant (ask first).
4. Remove scripts or automations that used its entities, after asking.

Report to the user what you checked, what you changed (which files, which restart) and what is left for them.
