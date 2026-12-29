"""Commandes WebSocket de Groupexa (toutes réservées aux administrateurs)."""

from __future__ import annotations

from typing import Any

try:
    # Home Assistant récent utilise probatio, les versions précédentes voluptuous.
    import probatio as vol
except ImportError:
    import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.const import STATE_HOME
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.translation import async_get_translations
from homeassistant.util import slugify

from .const import (
    CONF_COLOR,
    CONF_ICON,
    CONF_ITEMS,
    CONF_NAME,
    CONF_PERSONS,
    CONF_SCHEDULE,
    CONF_SIDEBAR_MANAGED,
    CONF_SIDEBAR_PANELS,
    CONF_USERS,
    CONF_VIEWS,
    DEFAULT_COLOR,
    DEFAULT_ICON,
    DOMAIN,
    SOURCE_PANEL,
)
from .lovelace_sync import LovelaceSync, entry_settings, normalize_group_name
from .schedule import is_schedule_active, next_schedule_change, normalize_schedule
from .sidebar_sync import list_sidebar_panels


def _manager(hass: HomeAssistant) -> LovelaceSync:
    return hass.data[DOMAIN]


async def _async_translate_error(
    hass: HomeAssistant,
    key: str,
    placeholders: dict[str, str] | None = None,
) -> str:
    """Retourne le message d'erreur traduit dans la langue de Home Assistant."""
    localize_key = f"component.{DOMAIN}.exceptions.{key}.message"
    for lang in (hass.config.language, "en"):
        translations = await async_get_translations(
            hass, lang, "exceptions", integrations=[DOMAIN]
        )
        if msg := translations.get(localize_key):
            if placeholders:
                try:
                    return msg.format(**placeholders)
                except KeyError:
                    return msg
            return msg
    return key


async def _async_send_translated_error(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg_id: int,
    code: str,
    key: str,
    placeholders: dict[str, str] | None = None,
) -> None:
    message = await _async_translate_error(hass, key, placeholders)
    connection.send_error(msg_id, code, message)


async def _async_build_state(hass: HomeAssistant) -> dict[str, Any]:
    """Construit l'état complet consommé par le panneau latéral."""
    manager = _manager(hass)

    sidebar_panels = list_sidebar_panels(hass)
    all_panel_paths = [p["url_path"] for p in sidebar_panels]
    desired_sidebar = await manager.sidebar.async_desired_sidebar(
        manager.active_group_entries(), manager.resolve_user_ids
    )
    users_raw = await hass.auth.async_get_users()
    users = [
        {
            "id": user.id,
            "name": user.name or user.id,
            "is_admin": user.is_admin,
            "is_owner": user.is_owner,
            "person": manager.person_for_user(user.id),
            "entity_picture": manager.entity_picture_for_user(user.id),
            "sidebar_managed": (not user.is_admin) and (user.id in desired_sidebar),
            "sidebar_visible_panels": (
                all_panel_paths
                if user.is_admin
                else (
                    sorted(desired_sidebar[user.id])
                    if user.id in desired_sidebar
                    else None
                )
            ),
        }
        for user in sorted(users_raw, key=lambda u: (u.name or u.id).lower())
        if not user.system_generated
    ]

    persons = [
        {
            "entity_id": state.entity_id,
            "name": state.name or state.entity_id,
            "state": state.state,
            "user_id": state.attributes.get("user_id")
            if isinstance(state.attributes.get("user_id"), str)
            else None,
            "entity_picture": state.attributes.get("entity_picture")
            if isinstance(state.attributes.get("entity_picture"), str)
            else None,
        }
        for state in sorted(
            hass.states.async_all("person"),
            key=lambda s: (s.name or s.entity_id).lower(),
        )
    ]

    groups = []
    for entry in sorted(manager.group_entries(), key=lambda e: e.title.lower()):
        settings = entry_settings(entry)
        members = manager.members(entry)
        present = [m["id"] for m in members if m["state"] == STATE_HOME]
        groups.append(
            {
                "entry_id": entry.entry_id,
                "name": entry.title,
                "users": settings[CONF_USERS],
                "persons": settings[CONF_PERSONS],
                "views": settings[CONF_VIEWS],
                "items": settings[CONF_ITEMS],
                "sidebar_managed": settings[CONF_SIDEBAR_MANAGED],
                "sidebar_panels": settings[CONF_SIDEBAR_PANELS],
                "color": settings[CONF_COLOR],
                "icon": settings[CONF_ICON],
                "schedule": settings[CONF_SCHEDULE],
                "active": is_schedule_active(settings[CONF_SCHEDULE]),
                "next_change": (
                    nxt.isoformat()
                    if (nxt := next_schedule_change(settings[CONF_SCHEDULE]))
                    else None
                ),
                "user_ids": manager.resolve_user_ids(entry),
                "members": members,
                "present": present,
                "present_count": len(present),
                "member_count": len(members),
            }
        )

    dashboards = await manager.async_list_dashboards()
    backups = await manager.async_list_backups()

    return {
        "groups": groups,
        "users": users,
        "persons": persons,
        "dashboards": dashboards,
        "sidebar_panels": sidebar_panels,
        "backups": backups,
        "last_sync": manager.last_result,
    }


@callback
def async_register_websocket_commands(hass: HomeAssistant) -> None:
    """Enregistre toutes les commandes WebSocket Groupexa (admin uniquement)."""
    websocket_api.async_register_command(hass, ws_get_state)
    websocket_api.async_register_command(hass, ws_create_group)
    websocket_api.async_register_command(hass, ws_rename_group)
    websocket_api.async_register_command(hass, ws_delete_group)
    websocket_api.async_register_command(hass, ws_update_group)
    websocket_api.async_register_command(hass, ws_sync)
    websocket_api.async_register_command(hass, ws_list_backups)
    websocket_api.async_register_command(hass, ws_restore_backup)
    websocket_api.async_register_command(hass, ws_preview_user)


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/state"})
@websocket_api.async_response
async def ws_get_state(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Retourne l'état complet consommé par le panneau."""
    connection.send_result(msg["id"], await _async_build_state(hass))


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/group/create",
        vol.Required(CONF_NAME): cv.string,
        vol.Optional(CONF_USERS, default=[]): [cv.string],
        vol.Optional(CONF_PERSONS, default=[]): [cv.string],
        vol.Optional(CONF_VIEWS, default=[]): [cv.string],
        vol.Optional(CONF_ITEMS, default=[]): [cv.string],
        vol.Optional(CONF_SIDEBAR_MANAGED, default=False): cv.boolean,
        vol.Optional(CONF_SIDEBAR_PANELS, default=[]): [cv.string],
        vol.Optional(CONF_COLOR, default=DEFAULT_COLOR): cv.string,
        vol.Optional(CONF_ICON, default=DEFAULT_ICON): cv.string,
        vol.Optional(CONF_SCHEDULE): dict,
    }
)
@websocket_api.async_response
async def ws_create_group(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Crée un nouveau groupe via un config flow programmatique."""
    name = msg[CONF_NAME].strip()
    if not name:
        await _async_send_translated_error(
            hass, connection, msg["id"], "invalid_format", "name_required"
        )
        return

    norm = normalize_group_name(name)
    for existing in hass.config_entries.async_entries(DOMAIN):
        if existing.unique_id == norm or normalize_group_name(existing.title) == norm:
            await _async_send_translated_error(
                hass,
                connection,
                msg["id"],
                "already_exists",
                "group_exists",
                {"group": name},
            )
            return

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_PANEL},
        data={
            CONF_NAME: name,
            CONF_USERS: list(dict.fromkeys(msg[CONF_USERS])),
            CONF_PERSONS: list(dict.fromkeys(msg[CONF_PERSONS])),
            CONF_VIEWS: list(dict.fromkeys(msg[CONF_VIEWS])),
            CONF_ITEMS: list(dict.fromkeys(msg[CONF_ITEMS])),
            CONF_SIDEBAR_MANAGED: bool(msg[CONF_SIDEBAR_MANAGED]),
            CONF_SIDEBAR_PANELS: list(dict.fromkeys(msg[CONF_SIDEBAR_PANELS])),
            CONF_COLOR: msg[CONF_COLOR],
            CONF_ICON: msg[CONF_ICON],
            CONF_SCHEDULE: normalize_schedule(msg.get(CONF_SCHEDULE)),
        },
    )
    if result.get("type") is not FlowResultType.CREATE_ENTRY:
        await _async_send_translated_error(
            hass,
            connection,
            msg["id"],
            "already_exists",
            "group_exists",
            {"group": name},
        )
        return

    entry = result["result"]
    await hass.async_block_till_done()
    state = await _async_build_state(hass)
    connection.send_result(msg["id"], {"entry_id": entry.entry_id, "state": state})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/group/rename",
        vol.Required("entry_id"): cv.string,
        vol.Required(CONF_NAME): cv.string,
    }
)
@websocket_api.async_response
async def ws_rename_group(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Renomme un groupe existant."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN:
        await _async_send_translated_error(
            hass,
            connection,
            msg["id"],
            "not_found",
            "group_not_found",
            {"group": msg["entry_id"]},
        )
        return

    name = msg[CONF_NAME].strip()
    if not name:
        await _async_send_translated_error(
            hass, connection, msg["id"], "invalid_format", "name_required"
        )
        return

    slug = slugify(name)
    for other in hass.config_entries.async_entries(DOMAIN):
        if other.entry_id != entry.entry_id and (
            other.unique_id == slug or slugify(other.title) == slug
        ):
            await _async_send_translated_error(
                hass,
                connection,
                msg["id"],
                "already_exists",
                "group_exists",
                {"group": name},
            )
            return

    hass.config_entries.async_update_entry(
        entry,
        title=name,
        unique_id=slug,
        data={**entry.data, CONF_NAME: name},
    )
    await hass.config_entries.async_reload(entry.entry_id)
    connection.send_result(msg["id"], {"state": await _async_build_state(hass)})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/group/delete",
        vol.Required("entry_id"): cv.string,
    }
)
@websocket_api.async_response
async def ws_delete_group(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Supprime un groupe et restaure les vues qui ne sont plus liées."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN:
        await _async_send_translated_error(
            hass,
            connection,
            msg["id"],
            "not_found",
            "group_not_found",
            {"group": msg["entry_id"]},
        )
        return

    await hass.config_entries.async_remove(entry.entry_id)
    connection.send_result(msg["id"], {"state": await _async_build_state(hass)})


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/group/update",
        vol.Required("entry_id"): cv.string,
        vol.Optional(CONF_USERS): [cv.string],
        vol.Optional(CONF_PERSONS): [cv.string],
        vol.Optional(CONF_VIEWS): [cv.string],
        vol.Optional(CONF_ITEMS): [cv.string],
        vol.Optional(CONF_SIDEBAR_MANAGED): cv.boolean,
        vol.Optional(CONF_SIDEBAR_PANELS): [cv.string],
        vol.Optional(CONF_COLOR): cv.string,
        vol.Optional(CONF_ICON): cv.string,
        vol.Optional(CONF_SCHEDULE): dict,
    }
)
@websocket_api.async_response
async def ws_update_group(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Met à jour les membres et/ou les vues liées d'un groupe."""
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN:
        await _async_send_translated_error(
            hass,
            connection,
            msg["id"],
            "not_found",
            "group_not_found",
            {"group": msg["entry_id"]},
        )
        return

    settings = entry_settings(entry)
    options = {
        CONF_USERS: list(dict.fromkeys(msg.get(CONF_USERS, settings[CONF_USERS]))),
        CONF_PERSONS: list(
            dict.fromkeys(msg.get(CONF_PERSONS, settings[CONF_PERSONS]))
        ),
        CONF_VIEWS: list(dict.fromkeys(msg.get(CONF_VIEWS, settings[CONF_VIEWS]))),
        CONF_SIDEBAR_MANAGED: bool(
            msg.get(CONF_SIDEBAR_MANAGED, settings[CONF_SIDEBAR_MANAGED])
        ),
        CONF_SIDEBAR_PANELS: list(
            dict.fromkeys(msg.get(CONF_SIDEBAR_PANELS, settings[CONF_SIDEBAR_PANELS]))
        ),
    }
    hass.config_entries.async_update_entry(entry, options=options)
    await hass.async_block_till_done()
    # Garantit la synchronisation même si le groupe avait déjà les mêmes options.
    await _manager(hass).async_sync()
    connection.send_result(msg["id"], {"state": await _async_build_state(hass)})


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/sync"})
@websocket_api.async_response
async def ws_sync(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Force une resynchronisation complète."""
    try:
        result = await _manager(hass).async_sync()
    except HomeAssistantError as err:
        await _async_send_translated_error(
            hass,
            connection,
            msg["id"],
            "sync_failed",
            err.translation_key or "save_failed",
            err.translation_placeholders,
        )
        return
    connection.send_result(
        msg["id"], {"result": result, "state": await _async_build_state(hass)}
    )


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/backups/list"})
@websocket_api.async_response
async def ws_list_backups(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Liste les sauvegardes disponibles."""
    connection.send_result(
        msg["id"], {"backups": await _manager(hass).async_list_backups()}
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/backups/restore",
        vol.Required("filename"): cv.string,
    }
)
@websocket_api.async_response
async def ws_restore_backup(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Restaure une sauvegarde de dashboard."""
    try:
        result = await _manager(hass).async_restore_backup(msg["filename"])
    except HomeAssistantError as err:
        await _async_send_translated_error(
            hass,
            connection,
            msg["id"],
            "restore_failed",
            err.translation_key or "backup_invalid",
            err.translation_placeholders,
        )
        return
    connection.send_result(
        msg["id"], {"result": result, "state": await _async_build_state(hass)}
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/preview",
        vol.Required("user_id"): cv.string,
    }
)
@websocket_api.async_response
async def ws_preview_user(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Aperçu en lecture seule de ce qu'un utilisateur voit selon Groupexa."""
    try:
        preview = await _manager(hass).async_preview_user(msg["user_id"])
    except HomeAssistantError as err:
        await _async_send_translated_error(
            hass,
            connection,
            msg["id"],
            "not_found",
            err.translation_key or "user_not_found",
            err.translation_placeholders,
        )
        return
    connection.send_result(msg["id"], preview)
