"""Constants."""

DOMAIN = "poltergeist"
CONF_TOKEN = "token"
CONF_SECRET = "secret"
CONF_PORT = "port"
CONF_INFO = "info"  # last known description of the PC (so the entities exist while the PC is off)
CONF_HASH = "info_hash"  # last seen checksum of the description (/status, field "info")
CONF_WEBHOOK = "webhook_id"  # made once per entry; the PC reports changes to this webhook
CONF_ADDONS = "addons"  # in the options: chosen add-ons
