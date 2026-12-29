"""Groupe automatique regroupant tous les administrateurs actifs."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.auth import EVENT_USER_ADDED, EVENT_USER_REMOVED, EVENT_USER_UPDATED
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .const import (
    ADMIN_UNIQUE_ID,
    CONF_COLOR,
    CONF_GUEST,
    CONF_ICON,
    CONF_NAME,
    CONF_PERSONS,
    CONF_USERS,
    CONF_VIEWS,
    DOMAIN,
    SIGNAL_SCHEDULE_UPDATED,
)

_LOGGER = logging.getLogger(__name__)

ADMIN_NAMES = {
    "fr": "Administrateurs",
    "en": "Admins",
    "de": "Administratoren",
    "es": "Administradores",
    "it": "Amministratori",
    "nl": "Beheerders",
}
ADMIN_COLOR = "#5e35b1"
ADMIN_ICON = "mdi:shield-account"
SOURCE_ADMINS = "admins"
_DATA = f"{DOMAIN}_admin_group_manager"


def is_admin_group(entry: ConfigEntry[Any] | None) -> bool:
    """Indique si l'entrée est le groupe automatique des administrateurs."""
    return (
        entry is not None
        and entry.domain == DOMAIN
        and entry.data.get("admin_group") is True
    )


async def async_admin_ids(hass: HomeAssistant) -> list[str]:
    """Liste triée des administrateurs actifs, hors utilisateurs système."""
    users = await hass.auth.async_get_users()
    return sorted(
        user.id
        for user in users
        if user.is_admin and user.is_active and not user.system_generated
    )


class AdminGroupManager:
    """Crée et maintient l'unique groupe Administrateurs."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._lock = asyncio.Lock()
        self._pending = False
        self.active = True
        self._creating = False
        self.internal_updates: set[str] = set()
        self._unsubs = [
            hass.bus.async_listen(event, self._on_user_event)
            for event in (EVENT_USER_ADDED, EVENT_USER_UPDATED, EVENT_USER_REMOVED)
        ]

    @callback
    def _on_user_event(self, _event: Event[Any]) -> None:
        self.schedule()

    @callback
    def schedule(self) -> None:
        if not self.active or self._pending:
            return
        self._pending = True
        self.hass.async_create_task(self._async_run(), "groupexa_admin_group")

    async def _async_run(self) -> None:
        # Laisse le groupe en cours de configuration terminer son chargement.
        await asyncio.sleep(0)
        self._pending = False
        if self.active:
            try:
                await self.async_ensure(create=True)
            except Exception:
                _LOGGER.exception(
                    "Impossible de synchroniser le groupe Administrateurs"
                )

    @callback
    def stop(self) -> None:
        self.active = False
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()

    async def async_ensure(self, *, create: bool = False) -> None:
        """Synchronise les membres et crée le groupe si nécessaire."""
        hass = self.hass
        async with self._lock:
            entries = hass.config_entries.async_entries(DOMAIN)
            admins = [entry for entry in entries if is_admin_group(entry)]
            users = await async_admin_ids(hass)
            if not self.active:
                return
            if admins:
                self._restore(admins[0], users)
                return
            if create and hass.config_entries.async_entries(DOMAIN):
                language = (hass.config.language or "en").split("-")[0].lower()
                language = language.split("_")[0]
                name = ADMIN_NAMES.get(language, ADMIN_NAMES["en"])
                await self._async_resolve_name_conflict(name)
                # Le groupe créé lance sa propre synchronisation pendant son setup.
                self._creating = True
                try:
                    await hass.config_entries.flow.async_init(
                        DOMAIN,
                        context={"source": SOURCE_ADMINS},
                        data={
                            CONF_NAME: name,
                            CONF_USERS: users,
                            CONF_PERSONS: [],
                            CONF_VIEWS: [],
                            CONF_COLOR: ADMIN_COLOR,
                            CONF_ICON: ADMIN_ICON,
                            "admin_group": True,
                        },
                    )
                finally:
                    self._creating = False

    async def async_update_members(self) -> None:
        """Met à jour les membres du groupe existant, sans jamais le créer."""
        if not self.active or self._creating:
            return
        hass = self.hass
        users = await async_admin_ids(hass)
        for entry in hass.config_entries.async_entries(DOMAIN):
            if is_admin_group(entry):
                self._restore(entry, users)
                break

    async def _async_resolve_name_conflict(self, name: str) -> None:
        from .lovelace_sync import normalize_group_name

        hass = self.hass
        norm = normalize_group_name(name)
        entries = hass.config_entries.async_entries(DOMAIN)
        for other in entries:
            if other.unique_id == norm or normalize_group_name(other.title) == norm:
                taken = {normalize_group_name(e.title) for e in entries}
                taken.update(e.unique_id or "" for e in entries)
                index = 2
                while normalize_group_name(f"{other.title} ({index})") in taken:
                    index += 1
                new_title = f"{other.title} ({index})"
                _LOGGER.warning(
                    "Le groupe existant %s est renommé en %s pour créer le groupe "
                    "automatique ; ses membres et ses associations sont conservés",
                    other.title,
                    new_title,
                )
                self.internal_updates.add(other.entry_id)
                changed = hass.config_entries.async_update_entry(
                    other,
                    title=new_title,
                    unique_id=normalize_group_name(new_title),
                    data={**other.data, CONF_NAME: new_title},
                )
                if not changed or not other.update_listeners:
                    self.internal_updates.discard(other.entry_id)
                registry = dr.async_get(hass)
                for device in dr.async_entries_for_config_entry(
                    registry, other.entry_id
                ):
                    if (DOMAIN, other.entry_id) in device.identifiers:
                        registry.async_update_device(device.id, name=new_title)

    @callback
    def _restore(self, entry: ConfigEntry[Any], users: list[str] | None) -> None:
        hass = self.hass
        name = str(entry.data.get(CONF_NAME) or entry.title)
        current = {**entry.data, **entry.options}
        data = dict(entry.data)
        options = dict(entry.options)
        data[CONF_PERSONS] = []
        if CONF_PERSONS in options:
            options[CONF_PERSONS] = []
        if users is not None:
            data[CONF_USERS] = users
            if CONF_USERS in options:
                options[CONF_USERS] = users
        guest = current.get(CONF_GUEST)
        guest_enabled = isinstance(guest, dict) and bool(guest.get("enabled"))
        if guest_enabled:
            disabled = {**(guest or {}), "enabled": False}
            data[CONF_GUEST] = disabled
            if CONF_GUEST in options:
                options[CONF_GUEST] = disabled

        needs = (
            entry.title != name
            or entry.unique_id != ADMIN_UNIQUE_ID
            or (users is not None and list(current.get(CONF_USERS) or []) != users)
            or bool(current.get(CONF_PERSONS))
            or guest_enabled
        )
        if not needs:
            return

        self.internal_updates.add(entry.entry_id)
        changed = hass.config_entries.async_update_entry(
            entry,
            title=name,
            unique_id=ADMIN_UNIQUE_ID,
            data=data,
            options=options,
        )
        if not changed or not entry.update_listeners:
            self.internal_updates.discard(entry.entry_id)
        registry = dr.async_get(hass)
        for device in dr.async_entries_for_config_entry(registry, entry.entry_id):
            if (DOMAIN, entry.entry_id) in device.identifiers:
                registry.async_update_device(device.id, name=name)
        async_dispatcher_send(hass, SIGNAL_SCHEDULE_UPDATED)
        manager = hass.data.get(DOMAIN)
        if manager is not None:
            manager.request_sync()


@callback
def async_get_admin_manager(hass: HomeAssistant) -> AdminGroupManager | None:
    manager: AdminGroupManager | None = hass.data.get(_DATA)
    return manager


@callback
def async_start_admin_manager(hass: HomeAssistant) -> AdminGroupManager:
    manager = async_get_admin_manager(hass)
    if manager is None:
        manager = AdminGroupManager(hass)
        hass.data[_DATA] = manager
    return manager


@callback
def async_stop_admin_manager(hass: HomeAssistant) -> None:
    manager: AdminGroupManager | None = hass.data.pop(_DATA, None)
    if manager is not None:
        manager.stop()
