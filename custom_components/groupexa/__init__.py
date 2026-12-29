"""Intégration Groupexa : groupes de personnes pour Home Assistant."""

from __future__ import annotations

import logging
from typing import Any

try:
    # Home Assistant récent utilise probatio, les versions précédentes voluptuous.
    import probatio as vol
except ImportError:  # pragma: no cover
    import voluptuous as vol  # type: ignore[no-redef]

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_PANELS_UPDATED, Platform
from homeassistant.core import (
    Event,
    HomeAssistant,
    ServiceCall,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError, Unauthorized
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.typing import ConfigType

from .admin_group import (
    async_get_admin_manager,
    async_start_admin_manager,
    async_stop_admin_manager,
    is_admin_group,
)
from .const import (
    CONF_COLOR,
    CONF_DEFAULT_PANEL,
    CONF_DEFAULT_PANEL_MANAGED,
    CONF_GROUP,
    CONF_GUEST,
    CONF_ICON,
    CONF_ITEMS,
    CONF_MEMBER,
    CONF_NOTIFICATIONS,
    CONF_PERSONS,
    CONF_PRIORITY,
    CONF_SCHEDULE,
    CONF_SIDEBAR_MANAGED,
    CONF_SIDEBAR_PANELS,
    CONF_USERS,
    CONF_VIEWS,
    DOMAIN,
    EVENT_MEMBER_ADDED,
    EVENT_MEMBER_REMOVED,
    SERVICE_ADD_MEMBER,
    SERVICE_NOTIFY,
    SERVICE_REMOVE_MEMBER,
    SERVICE_SYNC,
)
from .frontend import async_register_panel, async_unregister_panel
from .invite import GroupexaInviteView
from .lovelace_sync import LovelaceSync, entry_settings, normalize_group_name
from .notifications import async_send_group_notification
from .websocket_api import async_register_websocket_commands

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type GroupexaConfigEntry = ConfigEntry[LovelaceSync]

SERVICE_SYNC_SCHEMA = vol.Schema({})
SERVICE_MEMBER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_GROUP): cv.string,
        vol.Required(CONF_MEMBER): cv.string,
    }
)
SERVICE_NOTIFY_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_GROUP): cv.string,
        vol.Required("message"): cv.string,
        vol.Optional("title"): cv.string,
        vol.Optional("data"): dict,
        vol.Optional("notify_services"): [cv.string],
    }
)


def _manager(hass: HomeAssistant) -> LovelaceSync:
    manager: LovelaceSync = hass.data[DOMAIN]
    return manager


async def _async_check_admin(hass: HomeAssistant, call: ServiceCall) -> None:
    """Refuse l'appel si un utilisateur non administrateur en est à l'origine.

    Les appels internes sans utilisateur (automatisations, scripts système)
    restent autorisés.
    """
    user_id = call.context.user_id
    if user_id is None:
        return
    user = await hass.auth.async_get_user(user_id)
    if user is None or not user.is_admin:
        err = Unauthorized(context=call.context)
        err.translation_domain = DOMAIN
        err.translation_key = "admin_required"
        raise err


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Met en place le gestionnaire et les services."""
    manager = LovelaceSync(hass)
    hass.data[DOMAIN] = manager
    if hasattr(hass, "http") and hass.http is not None:
        hass.http.register_view(GroupexaInviteView(manager))

    async def _handle_sync(call: ServiceCall) -> dict[str, Any]:
        await _async_check_admin(hass, call)
        return await manager.async_sync()

    def _resolve_member(member: str) -> tuple[str, str]:
        member = member.strip()
        if member.startswith("person."):
            return CONF_PERSONS, member
        return CONF_USERS, member

    async def _async_change_member(call: ServiceCall, add: bool) -> None:
        await _async_check_admin(hass, call)
        entry = manager.find_group(call.data[CONF_GROUP])
        if entry is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="group_not_found",
                translation_placeholders={"group": call.data[CONF_GROUP]},
            )
        if is_admin_group(entry):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="admin_group_members",
            )
        key, member = _resolve_member(call.data[CONF_MEMBER])
        settings = entry_settings(entry)
        members = list(settings[key])
        if add and member not in members:
            members.append(member)
        elif not add and member in members:
            members.remove(member)
        else:
            return
        options = {
            CONF_USERS: settings[CONF_USERS],
            CONF_PERSONS: settings[CONF_PERSONS],
            CONF_VIEWS: settings[CONF_VIEWS],
            CONF_ITEMS: settings[CONF_ITEMS],
            CONF_SIDEBAR_MANAGED: settings[CONF_SIDEBAR_MANAGED],
            CONF_SIDEBAR_PANELS: settings[CONF_SIDEBAR_PANELS],
            CONF_DEFAULT_PANEL_MANAGED: settings[CONF_DEFAULT_PANEL_MANAGED],
            CONF_DEFAULT_PANEL: settings[CONF_DEFAULT_PANEL],
            CONF_PRIORITY: settings[CONF_PRIORITY],
            CONF_COLOR: settings[CONF_COLOR],
            CONF_ICON: settings[CONF_ICON],
            CONF_SCHEDULE: settings[CONF_SCHEDULE],
            CONF_NOTIFICATIONS: settings[CONF_NOTIFICATIONS],
            CONF_GUEST: settings[CONF_GUEST],
            key: members,
        }
        hass.config_entries.async_update_entry(entry, options=options)
        hass.bus.async_fire(
            EVENT_MEMBER_ADDED if add else EVENT_MEMBER_REMOVED,
            {
                "group": entry.title,
                "entry_id": entry.entry_id,
                "person": member
                if key == CONF_PERSONS
                else manager.person_for_user(member),
                "user_id": member
                if key == CONF_USERS
                else manager.user_for_person(member),
            },
        )
        await manager.audit.async_log(
            "member_added" if add else "member_removed",
            entry.title,
            actor_id=call.context.user_id,
            details={"member": member},
        )

    async def _handle_add(call: ServiceCall) -> None:
        await _async_change_member(call, True)

    async def _handle_remove(call: ServiceCall) -> None:
        await _async_change_member(call, False)

    async def _handle_notify(call: ServiceCall) -> dict[str, Any]:
        await _async_check_admin(hass, call)
        entry = manager.find_group(call.data[CONF_GROUP])
        if entry is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="group_not_found",
                translation_placeholders={"group": call.data[CONF_GROUP]},
            )
        msg = str(call.data["message"]).replace("{group}", entry.title)
        return await async_send_group_notification(
            hass,
            entry,
            manager,
            message=msg,
            title=call.data.get("title"),
            data=call.data.get("data"),
            notify_services=call.data.get("notify_services"),
        )

    hass.services.async_register(
        DOMAIN,
        SERVICE_SYNC,
        _handle_sync,
        schema=SERVICE_SYNC_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN, SERVICE_ADD_MEMBER, _handle_add, schema=SERVICE_MEMBER_SCHEMA
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REMOVE_MEMBER,
        _handle_remove,
        schema=SERVICE_MEMBER_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_NOTIFY,
        _handle_notify,
        schema=SERVICE_NOTIFY_SCHEMA,
        supports_response=SupportsResponse.OPTIONAL,
    )

    async_register_websocket_commands(hass)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: GroupexaConfigEntry) -> bool:
    """Migre sans perte une entrée 0.1.0 (version 1.1) vers 0.2.0 (version 1.2)."""
    if entry.version == 1 and entry.minor_version < 2:
        data = dict(entry.data)
        data.setdefault("name", entry.title)
        for key in (CONF_USERS, CONF_PERSONS, CONF_VIEWS):
            raw = data.get(key) or []
            data[key] = list(dict.fromkeys(str(v) for v in raw if v))
        hass.config_entries.async_update_entry(
            entry,
            data=data,
            unique_id=normalize_group_name(entry.title),
            minor_version=2,
        )
        _LOGGER.debug("Entrée Groupexa %s migrée vers le format 1.2", entry.entry_id)
    return True


_PANEL_WATCHER = f"{DOMAIN}_panel_watcher"


@callback
def _async_watch_panels(hass: HomeAssistant, manager: LovelaceSync) -> None:
    """Resynchronise les menus quand un panneau (add-on, dashboard) change."""
    if _PANEL_WATCHER in hass.data:
        return

    state: dict[str, Any] = {"timer": None}

    async def _run() -> None:
        async with manager._lock:
            if not manager.loaded_entries:
                return
            entries = manager.group_entries()
            if not any(
                entry_settings(entry)[CONF_SIDEBAR_MANAGED] for entry in entries
            ):
                return
            try:
                await manager.sidebar.async_sync(
                    manager.active_group_entries(), manager.resolve_user_ids
                )
            except Exception:
                _LOGGER.exception(
                    "Impossible de synchroniser les menus après un changement de panneau"
                )

    @callback
    def _fire(_now: Any) -> None:
        state["timer"] = None
        if manager.loaded_entries:
            hass.async_create_task(_run(), "groupexa_panels_updated")

    @callback
    def _changed(_event: Event) -> None:
        if state["timer"] is not None:
            state["timer"]()
        state["timer"] = async_call_later(hass, 0, _fire)

    unsubscribe = hass.bus.async_listen(EVENT_PANELS_UPDATED, _changed)

    @callback
    def _stop() -> None:
        unsubscribe()
        if state["timer"] is not None:
            state["timer"]()
            state["timer"] = None

    hass.data[_PANEL_WATCHER] = _stop


async def async_setup_entry(hass: HomeAssistant, entry: GroupexaConfigEntry) -> bool:
    """Configure un groupe."""
    manager = _manager(hass)
    entry.runtime_data = manager
    manager.excluded_entries.discard(entry.entry_id)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    manager.loaded_entries.add(entry.entry_id)
    _async_watch_panels(hass, manager)
    await async_register_panel(hass)
    admin_manager = async_start_admin_manager(hass)
    await admin_manager.async_update_members()
    await manager.async_sync()
    if not any(is_admin_group(e) for e in hass.config_entries.async_entries(DOMAIN)):
        admin_manager.schedule()
    return True


async def _async_update_listener(
    hass: HomeAssistant, entry: GroupexaConfigEntry
) -> None:
    """Recharge le groupe quand ses options changent (sauf migration interne)."""
    manager: LovelaceSync | None = hass.data.get(DOMAIN)
    admin_manager = async_get_admin_manager(hass)
    if admin_manager is not None and entry.entry_id in admin_manager.internal_updates:
        admin_manager.internal_updates.discard(entry.entry_id)
        return
    # Annule un renommage effectué depuis les réglages natifs de Home Assistant.
    if (
        admin_manager is not None
        and is_admin_group(entry)
        and entry.title != entry.data.get("name", entry.title)
    ):
        await admin_manager.async_update_members()
        return
    if manager is not None and manager._migrating:
        return
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: GroupexaConfigEntry) -> bool:
    """Décharge un groupe et retire le panneau si c'est le dernier."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        manager: LovelaceSync | None = hass.data.get(DOMAIN)
        if manager is not None:
            manager.loaded_entries.discard(entry.entry_id)
            if not manager.loaded_entries:
                async_stop_admin_manager(hass)
                stop = hass.data.pop(_PANEL_WATCHER, None)
                if stop is not None:
                    stop()
                manager.stop_scheduler()
                async_unregister_panel(hass)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: GroupexaConfigEntry) -> None:
    """Un groupe est supprimé : on recalcule les vues sans lui."""
    manager: LovelaceSync | None = hass.data.get(DOMAIN)
    if manager is None:
        return
    manager.excluded_entries.add(entry.entry_id)
    try:
        await manager.async_sync()
    finally:
        manager.excluded_entries.discard(entry.entry_id)

    # Home Assistant ne permet pas d'empêcher la suppression depuis ses réglages.
    # Recrée le groupe tant qu'il reste d'autres groupes ; sinon l'utilisateur
    # désinstalle l'intégration.
    if is_admin_group(entry) and any(
        e.entry_id != entry.entry_id for e in hass.config_entries.async_entries(DOMAIN)
    ):
        admin_manager = async_get_admin_manager(hass)
        if admin_manager is not None:
            admin_manager.schedule()


async def async_remove_config_entry_device(
    hass: HomeAssistant,
    config_entry: GroupexaConfigEntry,
    device_entry: dr.DeviceEntry,
) -> bool:
    """Autorise la suppression d'un appareil obsolète qui ne correspond plus au groupe."""
    return (DOMAIN, config_entry.entry_id) not in device_entry.identifiers
