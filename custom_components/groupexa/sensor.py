"""Capteur par groupe : nombre de membres présents + événements & notifications."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import EVENT_STATE_CHANGED, STATE_HOME
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import GroupexaConfigEntry
from .const import (
    CONF_COLOR,
    CONF_GUEST,
    CONF_ICON,
    CONF_NOTIFICATIONS,
    CONF_SCHEDULE,
    DOMAIN,
    EVENT_ALL_HOME,
    EVENT_FIRST_ARRIVED,
    EVENT_GROUP_EMPTY,
    EVENT_LAST_LEFT,
    SIGNAL_SCHEDULE_UPDATED,
)
from .lovelace_sync import LovelaceSync, entry_settings
from .notifications import async_send_group_notification

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GroupexaConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Ajoute le capteur du groupe."""
    async_add_entities([GroupexaGroupSensor(entry.runtime_data, entry)])


class GroupexaGroupSensor(SensorEntity):
    """Nombre de membres présents (personnes dont l'état est « home »)."""

    _attr_has_entity_name = True
    _attr_translation_key = "present_members"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_should_poll = False

    def __init__(self, manager: LovelaceSync, entry: GroupexaConfigEntry) -> None:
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
        self._last_present: int | None = None

    async def async_added_to_hass(self) -> None:
        """Suit les changements d'état des personnes et des horaires."""
        self._last_present = self.native_value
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
        entity_id = event.data["entity_id"]
        if not entity_id.startswith("person."):
            return

        members = self._members()
        matched = next(
            (
                m
                for m in members
                if (m["type"] == "person" and m["id"] == entity_id)
                or (m["type"] == "user" and m.get("person") == entity_id)
            ),
            None,
        )
        if matched is None:
            self.async_write_ha_state()
            return

        old_state = event.data.get("old_state")
        new_state = event.data.get("new_state")
        old_val = old_state.state if old_state else None
        new_val = new_state.state if new_state else None

        present_now = sum(1 for m in members if m["state"] == STATE_HOME)
        total = len(members)
        prev = self._last_present if self._last_present is not None else present_now
        self._last_present = present_now

        base_payload = {
            "group": self._entry.title,
            "entry_id": self._entry.entry_id,
            "person": entity_id,
            "user_id": matched.get("user_id")
            if matched["type"] == "person"
            else matched["id"],
            "present_count": present_now,
            "member_count": total,
        }

        if prev == 0 and present_now > 0:
            self.hass.bus.async_fire(EVENT_FIRST_ARRIVED, base_payload)
        if prev > 0 and present_now == 0:
            self.hass.bus.async_fire(EVENT_LAST_LEFT, base_payload)
            self.hass.bus.async_fire(EVENT_GROUP_EMPTY, base_payload)
        if total > 0 and prev < total and present_now == total:
            self.hass.bus.async_fire(EVENT_ALL_HOME, base_payload)

        # Notifications automatiques arrivée / départ si configurées
        arrived = old_val != STATE_HOME and new_val == STATE_HOME
        left = old_val == STATE_HOME and new_val != STATE_HOME
        if arrived or left:
            notif = entry_settings(self._entry)[CONF_NOTIFICATIONS]
            if (arrived and notif["on_arrive"]) or (left and notif["on_leave"]):
                person_name = matched.get("name") or entity_id
                self.hass.async_create_task(
                    self._async_dispatch_presence_notification(
                        arrived=arrived, person_name=person_name
                    ),
                    "groupexa_presence_notify",
                )

        self.async_write_ha_state()

    async def _async_dispatch_presence_notification(
        self, *, arrived: bool, person_name: str
    ) -> None:
        notif = entry_settings(self._entry)[CONF_NOTIFICATIONS]
        target_ids = notif.get("target_groups") or [self._entry.entry_id]
        lang = (
            str(self.hass.config.language or "en").lower().split("-")[0].split("_")[0]
        )
        arrive_defaults = {
            "fr": "{person} est arrivé(e) ({group})",
            "en": "{person} arrived ({group})",
            "de": "{person} ist angekommen ({group})",
            "es": "{person} ha llegado ({group})",
            "it": "{person} è arrivato/a ({group})",
            "nl": "{person} is aangekomen ({group})",
        }
        leave_defaults = {
            "fr": "{person} est parti(e) ({group})",
            "en": "{person} left ({group})",
            "de": "{person} hat das Haus verlassen ({group})",
            "es": "{person} ha salido ({group})",
            "it": "{person} è uscito/a ({group})",
            "nl": "{person} is vertrokken ({group})",
        }
        if arrived:
            tpl = notif.get("message_arrive") or arrive_defaults.get(
                lang, arrive_defaults["en"]
            )
        else:
            tpl = notif.get("message_leave") or leave_defaults.get(
                lang, leave_defaults["en"]
            )
        msg = tpl.replace("{person}", person_name).replace("{group}", self._entry.title)
        for tid in target_ids:
            target_entry = self._manager.find_group(tid)
            if target_entry is not None:
                await async_send_group_notification(
                    self.hass,
                    target_entry,
                    self._manager,
                    message=msg,
                    title="Groupexa",
                )

    @callback
    def _handle_schedule_update(self) -> None:
        self.async_write_ha_state()

    def _members(self) -> list[dict[str, Any]]:
        return self._manager.members(self._entry)

    @property
    def icon(self) -> str:
        """Icône personnalisée du groupe."""
        return str(entry_settings(self._entry)[CONF_ICON])

    @property
    def native_value(self) -> int:
        """Nombre de membres présents."""
        return sum(1 for m in self._members() if m["state"] == STATE_HOME)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Liste des membres, présents, couleur, icône, horaires et mode invité."""
        settings = entry_settings(self._entry)
        members = self._members()
        schedule = settings[CONF_SCHEDULE]
        guest = settings[CONF_GUEST]
        return {
            "group": self._entry.title,
            "icon": settings[CONF_ICON],
            "color": settings[CONF_COLOR],
            "active": self._manager.is_entry_active(self._entry),
            "schedule_enabled": schedule["enabled"],
            "guest_enabled": guest["enabled"],
            "guest_expires_at": guest["expires_at"],
            "guest_auto_delete": guest["auto_delete"],
            "members": [m["id"] for m in members],
            "member_names": [m["name"] for m in members],
            "members_detail": members,
            "present": [m["id"] for m in members if m["state"] == STATE_HOME],
            "member_count": len(members),
            "user_ids": self._manager.resolve_user_ids(self._entry),
        }
