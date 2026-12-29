"""Capteur par groupe : nombre de membres présents."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_STATE_CHANGED, STATE_HOME
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CONF_COLOR,
    CONF_ICON,
    CONF_SCHEDULE,
    DOMAIN,
    SIGNAL_SCHEDULE_UPDATED,
)
from .lovelace_sync import LovelaceSync, entry_settings
from .schedule import is_schedule_active


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Ajoute le capteur du groupe."""
    async_add_entities([GroupexaGroupSensor(hass.data[DOMAIN], entry)])


class GroupexaGroupSensor(SensorEntity):
    """Nombre de membres présents (personnes dont l'état est « home »)."""

    _attr_has_entity_name = True
    _attr_translation_key = "present_members"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_should_poll = False

    def __init__(self, manager: LovelaceSync, entry: ConfigEntry) -> None:
        """Initialise le capteur."""
        self._manager = manager
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_present_members"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Groupexa",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        """Suit les changements d'état des personnes et des horaires."""
        self.async_on_remove(
            self.hass.bus.async_listen(EVENT_STATE_CHANGED, self._handle_state_change)
        )
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, SIGNAL_SCHEDULE_UPDATED, self._handle_schedule_update
            )
        )

    @callback
    def _handle_state_change(self, event: Event[EventStateChangedData]) -> None:
        if event.data["entity_id"].startswith("person."):
            self.async_write_ha_state()

    @callback
    def _handle_schedule_update(self) -> None:
        self.async_write_ha_state()

    def _members(self) -> list[dict[str, Any]]:
        return self._manager.members(self._entry)

    @property
    def icon(self) -> str:
        """Icône personnalisée du groupe."""
        return entry_settings(self._entry)[CONF_ICON]

    @property
    def native_value(self) -> int:
        """Nombre de membres présents."""
        return sum(1 for m in self._members() if m["state"] == STATE_HOME)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Liste des membres, présents, couleur, icône et état d'activation."""
        settings = entry_settings(self._entry)
        members = self._members()
        schedule = settings[CONF_SCHEDULE]
        return {
            "group": self._entry.title,
            "icon": settings[CONF_ICON],
            "color": settings[CONF_COLOR],
            "active": is_schedule_active(schedule),
            "schedule_enabled": schedule["enabled"],
            "members": [m["id"] for m in members],
            "member_names": [m["name"] for m in members],
            "members_detail": members,
            "present": [m["id"] for m in members if m["state"] == STATE_HOME],
            "member_count": len(members),
            "user_ids": self._manager.resolve_user_ids(self._entry),
        }
