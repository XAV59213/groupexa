"""Capteur binaire par groupe : indique si le groupe est actif selon ses horaires."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import GroupexaConfigEntry
from .const import CONF_ICON, CONF_SCHEDULE, DOMAIN, SIGNAL_SCHEDULE_UPDATED
from .lovelace_sync import LovelaceSync, entry_settings
from .schedule import is_schedule_active, next_schedule_change

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GroupexaConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Ajoute le capteur binaire d'activité du groupe."""
    async_add_entities([GroupexaGroupActiveBinarySensor(entry.runtime_data, entry)])


class GroupexaGroupActiveBinarySensor(BinarySensorEntity):
    """Indique si le groupe est actuellement actif (horaires / période datée)."""

    _attr_has_entity_name = True
    _attr_translation_key = "group_active"
    _attr_device_class = BinarySensorDeviceClass.RUNNING
    _attr_should_poll = False

    def __init__(self, manager: LovelaceSync, entry: GroupexaConfigEntry) -> None:
        """Initialise le capteur binaire."""
        self._manager = manager
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_active"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.title,
            manufacturer="Groupexa",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        """S'abonne aux transitions de plages horaires."""
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, SIGNAL_SCHEDULE_UPDATED, self._handle_schedule_update
            )
        )

    @callback
    def _handle_schedule_update(self) -> None:
        self.async_write_ha_state()

    @property
    def icon(self) -> str:
        """Icône du groupe."""
        return str(entry_settings(self._entry)[CONF_ICON])

    @property
    def is_on(self) -> bool:
        """Vrai si le groupe est actif à cet instant."""
        schedule = entry_settings(self._entry)[CONF_SCHEDULE]
        return is_schedule_active(schedule)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Détails de la planification et prochaine bascule."""
        schedule = entry_settings(self._entry)[CONF_SCHEDULE]
        next_change = next_schedule_change(schedule)
        return {
            "group": self._entry.title,
            "schedule_enabled": schedule["enabled"],
            "start_date": schedule["start_date"],
            "end_date": schedule["end_date"],
            "windows": schedule["windows"],
            "next_change": next_change.isoformat() if next_change else None,
        }
