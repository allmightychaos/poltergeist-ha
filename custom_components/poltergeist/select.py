"""One select per description (e.g. power plan)."""

from collections import Counter

from homeassistant.components.select import SelectEntity

from .entity import PoltergeistEntity, setup_platform


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    setup_platform(entry, async_add_entities, "select", PoltergeistSelect)


class PoltergeistSelect(PoltergeistEntity, SelectEntity):
    """The options are the names; the id is sent. Duplicate names get the id appended."""

    _needs_enabled = True

    def _choices(self) -> dict[str, str]:
        items = (self.plugin or {}).get(self._spec["options"]) or []
        count = Counter(i["name"] for i in items)
        return {(i["name"] if count[i["name"]] == 1 else f"{i['name']} ({i['id']})"): i["id"] for i in items}

    @property
    def options(self) -> list[str]:
        return list(self._choices())

    @property
    def current_option(self) -> str | None:
        value = (self.plugin or {}).get(self._spec["value"])
        return next((n for n, i in self._choices().items() if i == value), None)

    async def async_select_option(self, option: str) -> None:
        if option not in self._choices():
            raise self.coordinator._error("failed")
        await self.coordinator.async_run(
            self._addon, self._spec["action"], None, {self._spec["arg"]: self._choices()[option]}
        )
