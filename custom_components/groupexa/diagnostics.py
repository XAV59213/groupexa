"""Diagnostics pour les entrées de configuration Groupexa."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import GroupexaConfigEntry
from .const import (
    CONF_COLOR,
    CONF_GUEST,
    CONF_ICON,
    CONF_ITEMS,
    CONF_NOTIFICATIONS,
    CONF_PERSONS,
    CONF_SCHEDULE,
    CONF_SIDEBAR_MANAGED,
    CONF_SIDEBAR_PANELS,
    CONF_USERS,
    CONF_VIEWS,
    DOMAIN,
)
from .lovelace_sync import LovelaceSync, entry_settings

TO_REDACT = {
    "users",
    "persons",
    "user_id",
    "actor_id",
    "actor_name",
    "notify_services",
    "members",
    "member_names",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: GroupexaConfigEntry
) -> dict[str, Any]:
    """Retourne les diagnostics anonymisés d'un groupe Groupexa."""
    settings = entry_settings(entry)
    manager: LovelaceSync | None = getattr(
        entry, "runtime_data", None
    ) or hass.data.get(DOMAIN)

    active = True
    members_count = len(settings[CONF_USERS]) + len(settings[CONF_PERSONS])
    present_count = 0
    missing_items: list[str] = []
    if manager is not None:
        active = manager.is_entry_active(entry)
        members = manager.members(entry)
        members_count = len(members)
        present_count = sum(1 for m in members if m.get("state") == "home")
        missing_items = [
            item for item in settings[CONF_ITEMS] if item in manager.last_missing_items
        ]

    payload: dict[str, Any] = {
        "entry": {
            "entry_id": entry.entry_id,
            "title": entry.title,
            "version": entry.version,
        },
        "settings": {
            CONF_COLOR: settings[CONF_COLOR],
            CONF_ICON: settings[CONF_ICON],
            CONF_VIEWS: settings[CONF_VIEWS],
            CONF_ITEMS: settings[CONF_ITEMS],
            CONF_SIDEBAR_MANAGED: settings[CONF_SIDEBAR_MANAGED],
            CONF_SIDEBAR_PANELS: settings[CONF_SIDEBAR_PANELS],
            CONF_SCHEDULE: settings[CONF_SCHEDULE],
            CONF_GUEST: settings[CONF_GUEST],
            CONF_NOTIFICATIONS: settings[CONF_NOTIFICATIONS],
            CONF_USERS: settings[CONF_USERS],
            CONF_PERSONS: settings[CONF_PERSONS],
        },
        "runtime": {
            "active": active,
            "member_count": members_count,
            "present_count": present_count,
            "missing_items": missing_items,
        },
    }
    redacted: dict[str, Any] = async_redact_data(payload, TO_REDACT)
    return redacted
