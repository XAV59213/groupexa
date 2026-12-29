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
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify

from .const import (
    CONF_COLOR,
    CONF_GUEST,
    CONF_ICON,
    CONF_ITEMS,
    CONF_NAME,
    CONF_NOTIFICATIONS,
    CONF_PERSONS,
    CONF_SCHEDULE,
    CONF_SIDEBAR_MANAGED,
    CONF_SIDEBAR_PANELS,
    CONF_USERS,
    CONF_VIEWS,
    DEFAULT_COLOR,
    DEFAULT_ICON,
    DOMAIN,
    EVENT_MEMBER_ADDED,
    EVENT_MEMBER_REMOVED,
    SOURCE_PANEL,
    VERSION,
)
from .lovelace_sync import LovelaceSync, entry_settings, normalize_group_name
from .notifications import list_notify_services, normalize_notifications
from .schedule import (
    next_schedule_change,
    normalize_guest,
    normalize_schedule,
)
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
                "notifications": settings[CONF_NOTIFICATIONS],
                "guest": settings[CONF_GUEST],
                "missing_items": [
                    i for i in settings[CONF_ITEMS] if i in manager.last_missing_items
                ],
                "active": manager.is_entry_active(entry),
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
    audit_entries = await manager.audit.async_list(limit=100)

    return {
        "groups": groups,
        "users": users,
        "persons": persons,
        "dashboards": dashboards,
        "sidebar_panels": sidebar_panels,
        "notify_services": list_notify_services(hass),
        "backups": backups,
        "audit": audit_entries,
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
    websocket_api.async_register_command(hass, ws_duplicate_group)
    websocket_api.async_register_command(hass, ws_export_config)
    websocket_api.async_register_command(hass, ws_import_config)
    websocket_api.async_register_command(hass, ws_get_audit)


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
        vol.Optional(CONF_NOTIFICATIONS): dict,
        vol.Optional(CONF_GUEST): dict,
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
            CONF_NOTIFICATIONS: normalize_notifications(msg.get(CONF_NOTIFICATIONS)),
            CONF_GUEST: normalize_guest(msg.get(CONF_GUEST)),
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
    await _manager(hass).audit.async_log(
        "group_created",
        entry.title,
        actor_id=connection.user.id,
        actor_name=connection.user.name,
    )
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
    old_name = entry.title
    await hass.config_entries.async_reload(entry.entry_id)
    await _manager(hass).audit.async_log(
        "group_renamed",
        name,
        actor_id=connection.user.id,
        actor_name=connection.user.name,
        details={"old_name": old_name},
    )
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

    deleted_name = entry.title
    await hass.config_entries.async_remove(entry.entry_id)
    await _manager(hass).audit.async_log(
        "group_deleted",
        deleted_name,
        actor_id=connection.user.id,
        actor_name=connection.user.name,
    )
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
        vol.Optional(CONF_NOTIFICATIONS): dict,
        vol.Optional(CONF_GUEST): dict,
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
        CONF_ITEMS: list(dict.fromkeys(msg.get(CONF_ITEMS, settings[CONF_ITEMS]))),
        CONF_SIDEBAR_MANAGED: bool(
            msg.get(CONF_SIDEBAR_MANAGED, settings[CONF_SIDEBAR_MANAGED])
        ),
        CONF_SIDEBAR_PANELS: list(
            dict.fromkeys(msg.get(CONF_SIDEBAR_PANELS, settings[CONF_SIDEBAR_PANELS]))
        ),
        CONF_COLOR: str(msg.get(CONF_COLOR, settings[CONF_COLOR]) or DEFAULT_COLOR),
        CONF_ICON: str(msg.get(CONF_ICON, settings[CONF_ICON]) or DEFAULT_ICON),
        CONF_SCHEDULE: normalize_schedule(
            msg.get(CONF_SCHEDULE, settings[CONF_SCHEDULE])
        ),
        CONF_NOTIFICATIONS: normalize_notifications(
            msg.get(CONF_NOTIFICATIONS, settings[CONF_NOTIFICATIONS])
        ),
        CONF_GUEST: normalize_guest(msg.get(CONF_GUEST, settings[CONF_GUEST])),
    }
    prev_users = set(settings[CONF_USERS])
    prev_persons = set(settings[CONF_PERSONS])
    next_users = set(options[CONF_USERS])
    next_persons = set(options[CONF_PERSONS])

    hass.config_entries.async_update_entry(entry, options=options)
    await hass.async_block_till_done()

    manager = _manager(hass)
    for uid in sorted(next_users - prev_users):
        hass.bus.async_fire(
            EVENT_MEMBER_ADDED,
            {
                "group": entry.title,
                "entry_id": entry.entry_id,
                "person": manager.person_for_user(uid),
                "user_id": uid,
            },
        )
    for uid in sorted(prev_users - next_users):
        hass.bus.async_fire(
            EVENT_MEMBER_REMOVED,
            {
                "group": entry.title,
                "entry_id": entry.entry_id,
                "person": manager.person_for_user(uid),
                "user_id": uid,
            },
        )
    for pid in sorted(next_persons - prev_persons):
        hass.bus.async_fire(
            EVENT_MEMBER_ADDED,
            {
                "group": entry.title,
                "entry_id": entry.entry_id,
                "person": pid,
                "user_id": manager.user_for_person(pid),
            },
        )
    for pid in sorted(prev_persons - next_persons):
        hass.bus.async_fire(
            EVENT_MEMBER_REMOVED,
            {
                "group": entry.title,
                "entry_id": entry.entry_id,
                "person": pid,
                "user_id": manager.user_for_person(pid),
            },
        )

    await manager.async_sync()
    await manager.audit.async_log(
        "group_updated",
        entry.title,
        actor_id=connection.user.id,
        actor_name=connection.user.name,
    )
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


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/group/duplicate",
        vol.Required("entry_id"): cv.string,
        vol.Required(CONF_NAME): cv.string,
    }
)
@websocket_api.async_response
async def ws_duplicate_group(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Duplique un groupe existant sous un nouveau nom (anti-doublon)."""
    source = hass.config_entries.async_get_entry(msg["entry_id"])
    if source is None or source.domain != DOMAIN:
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

    settings = entry_settings(source)
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_PANEL},
        data={
            CONF_NAME: name,
            CONF_USERS: list(settings[CONF_USERS]),
            CONF_PERSONS: list(settings[CONF_PERSONS]),
            CONF_VIEWS: list(settings[CONF_VIEWS]),
            CONF_ITEMS: list(settings[CONF_ITEMS]),
            CONF_SIDEBAR_MANAGED: settings[CONF_SIDEBAR_MANAGED],
            CONF_SIDEBAR_PANELS: list(settings[CONF_SIDEBAR_PANELS]),
            CONF_COLOR: settings[CONF_COLOR],
            CONF_ICON: settings[CONF_ICON],
            CONF_SCHEDULE: dict(settings[CONF_SCHEDULE]),
            CONF_NOTIFICATIONS: dict(settings[CONF_NOTIFICATIONS]),
            CONF_GUEST: dict(settings[CONF_GUEST]),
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

    new_entry = result["result"]
    await hass.async_block_till_done()
    await _manager(hass).audit.async_log(
        "group_duplicated",
        new_entry.title,
        actor_id=connection.user.id,
        actor_name=connection.user.name,
        details={"source": source.title},
    )
    connection.send_result(
        msg["id"],
        {"entry_id": new_entry.entry_id, "state": await _async_build_state(hass)},
    )


@websocket_api.require_admin
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/export"})
@websocket_api.async_response
async def ws_export_config(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Exporte toute la configuration Groupexa au format JSON versionné."""
    manager = _manager(hass)
    groups_export = []
    for entry in sorted(manager.group_entries(), key=lambda e: e.title.lower()):
        s = entry_settings(entry)
        groups_export.append(
            {
                CONF_NAME: entry.title,
                CONF_USERS: s[CONF_USERS],
                CONF_PERSONS: s[CONF_PERSONS],
                CONF_VIEWS: s[CONF_VIEWS],
                CONF_ITEMS: s[CONF_ITEMS],
                CONF_SIDEBAR_MANAGED: s[CONF_SIDEBAR_MANAGED],
                CONF_SIDEBAR_PANELS: s[CONF_SIDEBAR_PANELS],
                CONF_COLOR: s[CONF_COLOR],
                CONF_ICON: s[CONF_ICON],
                CONF_SCHEDULE: s[CONF_SCHEDULE],
                CONF_NOTIFICATIONS: s[CONF_NOTIFICATIONS],
                CONF_GUEST: s[CONF_GUEST],
            }
        )
    connection.send_result(
        msg["id"],
        {
            "schema_version": 1,
            "groupexa_version": VERSION,
            "exported_at": dt_util.now().isoformat(),
            "groups": groups_export,
        },
    )


def _validate_import_payload(payload: Any) -> tuple[list[dict[str, Any]], list[str]]:
    """Valide strictement un JSON d'import Groupexa."""
    if not isinstance(payload, dict):
        raise TypeError("Payload must be a JSON object")
    if payload.get("schema_version") not in (1, None):
        raise ValueError("Unsupported schema_version")
    raw_groups = payload.get("groups")
    if not isinstance(raw_groups, list):
        raise TypeError("Missing 'groups' list")

    validated: list[dict[str, Any]] = []
    warnings: list[str] = []
    seen_norms: set[str] = set()

    for idx, item in enumerate(raw_groups):
        if not isinstance(item, dict):
            raise TypeError(f"groups[{idx}] must be an object")
        name = str(item.get(CONF_NAME) or "").strip()
        if not name:
            raise ValueError(f"groups[{idx}] is missing a valid 'name'")
        norm = normalize_group_name(name)
        if norm in seen_norms:
            warnings.append(f"duplicate_in_import:{name}")
            continue
        seen_norms.add(norm)
        validated.append(
            {
                CONF_NAME: name,
                CONF_USERS: [
                    str(u)
                    for u in (item.get(CONF_USERS) or [])
                    if isinstance(u, str) and u
                ],
                CONF_PERSONS: [
                    str(p)
                    for p in (item.get(CONF_PERSONS) or [])
                    if isinstance(p, str) and p
                ],
                CONF_VIEWS: [
                    str(v)
                    for v in (item.get(CONF_VIEWS) or [])
                    if isinstance(v, str) and v
                ],
                CONF_ITEMS: [
                    str(i)
                    for i in (item.get(CONF_ITEMS) or [])
                    if isinstance(i, str) and i
                ],
                CONF_SIDEBAR_MANAGED: bool(item.get(CONF_SIDEBAR_MANAGED, False)),
                CONF_SIDEBAR_PANELS: [
                    str(p)
                    for p in (item.get(CONF_SIDEBAR_PANELS) or [])
                    if isinstance(p, str) and p
                ],
                CONF_COLOR: str(item.get(CONF_COLOR) or DEFAULT_COLOR),
                CONF_ICON: str(item.get(CONF_ICON) or DEFAULT_ICON),
                CONF_SCHEDULE: normalize_schedule(item.get(CONF_SCHEDULE)),
                CONF_NOTIFICATIONS: normalize_notifications(
                    item.get(CONF_NOTIFICATIONS)
                ),
                CONF_GUEST: normalize_guest(item.get(CONF_GUEST)),
            }
        )
    return validated, warnings


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/import",
        vol.Required("payload"): dict,
        vol.Optional("dry_run", default=True): cv.boolean,
    }
)
@websocket_api.async_response
async def ws_import_config(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Importe une configuration Groupexa JSON (aperçu dry_run=True ou application)."""
    try:
        incoming, warnings = _validate_import_payload(msg["payload"])
    except (TypeError, ValueError) as err:
        connection.send_error(msg["id"], "invalid_format", str(err))
        return

    manager = _manager(hass)
    existing_by_norm = {
        normalize_group_name(e.title): e for e in manager.group_entries()
    }

    to_create: list[str] = []
    to_update: list[str] = []
    unchanged: list[str] = []

    for g in incoming:
        norm = normalize_group_name(g[CONF_NAME])
        existing = existing_by_norm.get(norm)
        if existing is None:
            to_create.append(g[CONF_NAME])
        else:
            cur = entry_settings(existing)
            target = {k: v for k, v in g.items() if k != CONF_NAME}
            if cur == target:
                unchanged.append(existing.title)
            else:
                to_update.append(existing.title)

    preview = {
        "to_create": to_create,
        "to_update": to_update,
        "unchanged": unchanged,
        "warnings": warnings,
    }

    if msg["dry_run"]:
        connection.send_result(msg["id"], {"dry_run": True, "preview": preview})
        return

    for g in incoming:
        norm = normalize_group_name(g[CONF_NAME])
        existing = existing_by_norm.get(norm)
        opts = {k: v for k, v in g.items() if k != CONF_NAME}
        if existing is None:
            await hass.config_entries.flow.async_init(
                DOMAIN,
                context={"source": SOURCE_PANEL},
                data=g,
            )
        else:
            hass.config_entries.async_update_entry(existing, options=opts)

    await hass.async_block_till_done()
    await manager.async_sync()
    await manager.audit.async_log(
        "config_imported",
        f"{len(to_create)} created, {len(to_update)} updated",
        actor_id=connection.user.id,
        actor_name=connection.user.name,
        details={"to_create": to_create, "to_update": to_update},
    )
    connection.send_result(
        msg["id"],
        {
            "dry_run": False,
            "preview": preview,
            "state": await _async_build_state(hass),
        },
    )


@websocket_api.require_admin
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/audit",
        vol.Optional("limit", default=100): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=500)
        ),
    }
)
@websocket_api.async_response
async def ws_get_audit(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Retourne les entrées du journal des changements Groupexa."""
    entries = await _manager(hass).audit.async_list(limit=msg["limit"])
    connection.send_result(msg["id"], {"entries": entries})
