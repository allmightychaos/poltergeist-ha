# Changelog

This changelog is maintained with AI assistance, based on the author's changes.

## 0.9.0

- Version aligned with Poltergeist 0.9 (0.8 was skipped here). No functional changes in the integration.
- With **Poltergeist 0.9** on the PC, "Game running" changes right away when the game starts or ends, also when it was started at the PC itself. With older versions it can take up to 60 seconds.

## 0.7.0

- New update entity per PC ("Software"; German "Programm"): shows the installed and the latest Poltergeist version of the PC, links the release notes and has an "Install" button that asks the PC to install its checked update (`POST /update/install`; the PC answers at once and does the work in the background). The entity shows "in progress" until the PC answers again (usually with the new version) or reports a failure or rollback; it stays available while the PC restarts. A refusal ("busy", "no update") is shown as an error. Needs **Poltergeist 0.7 or newer**; with older versions there is no update entity, and while 0.7 does not report an update the entity is unavailable. Updating the integration itself stays with HACS.
- Poltergeist 0.7 installs only on a click (here or in its tray menu), never by itself.
- While the PC installs an update it refuses actions with `409 "updating"`; Home Assistant shows a text of its own for it ("The PC is installing a Poltergeist update at the moment. Try again in a minute.", German too) instead of "already running".
- The update entity also stops showing "in progress" when the PC reports a result that is newer than the one it had at the click, even if the install was so short that "installing" was never seen between two polls (for example a failed signature check).
- The update entity shows a newer version only if the PC can install it; a second "Install" click within 60 seconds is shown as "The PC accepts this action only once in a while" instead of a generic error.

## 0.6.0

- New button "Power on" ("Einschalten") on every PC: Wake-on-LAN to the MAC address(es) the PC reported, as a broadcast to 255.255.255.255 (port 9) and to the broadcast address of the PC's network if it can be found. Available while the PC is off (unavailable only without a known MAC), no error if the PC already runs. After a press Home Assistant asks every 15 s (also out of the 10-minute standby wait). No new requirement: the magic packet is sent with the standard library. Existing Wake-on-LAN integrations keep working.
- With Poltergeist 0.6 the tray entry is "Copy connection code" on an English Windows (German Windows: "Verbindungscode kopieren"); texts and documentation changed accordingly.
- The example script uses the new button.

## 0.5.0

Versions 0.2 to 0.4 were skipped on purpose: from now on Poltergeist and this integration share the major and minor version (0.5.x belongs to 0.5.x); each side counts its patch versions on its own.

- The PC reports changes itself (webhook), so the entities are up to date at once: locked or unlocked, signed in or out, PC started, woken up. Needs **Poltergeist 0.5 or newer**; with older versions everything keeps working by polling.
- When the PC goes to sleep it reports it: "Reachable" turns off and Home Assistant asks only every 10 minutes (a fallback in case the report after waking up is lost) until the PC answers or reports again (a poll started by hand, for example `homeassistant.update_entity`, can wake it up; this only asks, it never sends Wake-on-LAN). A shutdown shows "Reachable" off and keeps asking every 15 s.
- Every entry has its own webhook (made once, kept over reloads, local network only) and subscribes at the PC at the first contact of every setup and whenever the PC does not know it. Several reports in a row cause at most two polls; a report answered with an error never stops the polling. A host without `/subscribe` is asked once, not at every poll. Errors while subscribing never fail a poll.
- If Home Assistant itself runs with a certificate (https), the integration does not subscribe and the PC stays polled: the PC only reports over plain http.
- A running poll can no longer turn an entry back on after a "suspend"; polls scheduled after an action are cancelled by it.
- A new IP address seen by DHCP starts polling again.
- `iot_class` is now `local_push`; the integration depends on `webhook`.
- Tests for all of this, including one against the real `Poltergeist.exe`.

## 0.1.0

First release.

- Set up a Windows PC running Poltergeist 0.4 or newer with its IP address and connection code. One config entry per PC, several PCs possible.
- Everything the PC offers (buttons, selects, yes/no indicators) is built from the description the PC reports; new add-ons on the PC need no update of the integration. Functions are chosen in the setup and in the options.
- Names in English or German: the integration shows `title_en` from the PC unless Home Assistant runs in German, otherwise `title`. Entity IDs and unique IDs do not depend on the language. Translations for German and English.
- "Reachable" indicator that stays available while the PC is off; all other entities become unavailable.
- Polling every 60 s (every 15 s while the PC does not answer), extra polls 2, 5, 10, 20 and 30 s after an action. Actions are never repeated.
- Unlocking answers the one-time challenge of the PC. A wrong secret gets its own message, a rejected token starts re-authentication.
- Change the IP address with "Reconfigure"; a new address seen by DHCP is adopted only if the old one is silent and the new one reports the same PC id.
