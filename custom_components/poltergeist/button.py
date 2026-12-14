"""One button per action."""

from homeassistant.components.button import ButtonEntity

from .entity import PoltergeistEntity, setup_platform


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    setup_platform(entry, async_add_entities, "button", PoltergeistButton)


class PoltergeistButton(PoltergeistEntity, ButtonEntity):
    _needs_enabled = True

    async def async_press(self) -> None:
        await self.coordinator.async_run(self._addon, self._spec["name"], self._spec.get("auth"))
