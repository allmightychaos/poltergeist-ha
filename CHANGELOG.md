# Changelog

## 0.1.0

First release.

- Set up a Windows PC running Poltergeist 0.4 or newer with its IP address and connection code. One config entry per PC, several PCs possible.
- Everything the PC offers (buttons, selects, yes/no indicators) is built from the description the PC reports; new add-ons on the PC need no update of the integration. Functions are chosen in the setup and in the options.
- Names in English or German: the integration shows `title_en` from the PC unless Home Assistant runs in German, otherwise `title`. Entity IDs and unique IDs do not depend on the language. Translations for German and English.
- "Reachable" indicator that stays available while the PC is off; all other entities become unavailable.
- Polling every 60 s (every 15 s while the PC does not answer), extra polls 2, 5, 10, 20 and 30 s after an action. Actions are never repeated.
- Unlocking answers the one-time challenge of the PC. A wrong secret gets its own message, a rejected token starts re-authentication.
- Change the IP address with "Reconfigure"; a new address seen by DHCP is adopted only if the old one is silent and the new one reports the same PC id.
