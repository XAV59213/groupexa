"""Non-régression Groupexa 0.7.2 : corrections de la revue HACS."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.groupexa.const import (
    BACKUP_DIR,
    CONF_COLOR,
    CONF_DEFAULT_PANEL,
    CONF_DEFAULT_PANEL_MANAGED,
    CONF_GUEST,
    CONF_ICON,
    CONF_ITEMS,
    CONF_NAME,
    CONF_NOTIFICATIONS,
    CONF_PERSONS,
    CONF_PRIORITY,
    CONF_USERS,
    CONF_VIEWS,
    DOMAIN,
)
from custom_components.groupexa.lovelace_sync import entry_settings
from custom_components.groupexa.repairs import async_create_fix_flow

from .conftest import setup_lovelace


def manual(hass: HomeAssistant) -> list[MockConfigEntry]:
    return [
        e
        for e in hass.config_entries.async_entries(DOMAIN)
        if not e.data.get("admin_group")
    ]


async def add_data_group(
    hass: HomeAssistant,
    title: str,
    data: dict[str, Any],
) -> MockConfigEntry:
    await setup_lovelace(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=title,
        unique_id=title.lower(),
        version=1,
        minor_version=2,
        data={"name": title, **data},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_panel_creation_keeps_guest_and_notifications(
    hass: HomeAssistant, lovelace_storage: dict[str, Any]
) -> None:
    """Le flux panel conserve l'expiration invité et les notifications."""
    await setup_lovelace(hass)
    guest = {
        "enabled": True,
        "expires_at": "2027-01-15T18:00:00+01:00",
        "auto_delete": True,
    }
    notifications = {
        "on_arrive": True,
        "on_leave": False,
        "target_groups": [],
        "notify_services": ["notify.mobile"],
        "message_arrive": "Bonjour",
        "message_leave": "",
    }
    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": "panel"},
        data={
            CONF_NAME: "Invité",
            CONF_USERS: [],
            CONF_PERSONS: [],
            CONF_GUEST: guest,
            CONF_NOTIFICATIONS: notifications,
        },
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    entry = next(e for e in manual(hass) if e.title == "Invité")
    settings = entry_settings(entry)
    assert settings[CONF_GUEST]["enabled"] is True
    assert settings[CONF_GUEST]["expires_at"] == guest["expires_at"]
    assert settings[CONF_NOTIFICATIONS]["on_arrive"] is True
    assert settings[CONF_NOTIFICATIONS]["notify_services"] == ["notify.mobile"]


async def test_options_flow_preserves_unshown_settings(
    hass: HomeAssistant, lovelace_storage: dict[str, Any]
) -> None:
    """Configurer ne doit pas effacer invité, notifications, tableau par défaut ni priorité."""
    guest = {
        "enabled": True,
        "expires_at": "2027-02-01T10:00:00+01:00",
        "auto_delete": False,
    }
    notifications = {
        "on_arrive": True,
        "on_leave": True,
        "target_groups": [],
        "notify_services": [],
        "message_arrive": "A",
        "message_leave": "B",
    }
    entry = await add_data_group(
        hass,
        "Famille",
        {
            CONF_USERS: [],
            CONF_PERSONS: [],
            CONF_VIEWS: ["lovelace|jardin"],
            CONF_GUEST: guest,
            CONF_NOTIFICATIONS: notifications,
            CONF_DEFAULT_PANEL_MANAGED: True,
            CONF_DEFAULT_PANEL: "map",
            CONF_PRIORITY: 7,
            CONF_COLOR: "#112233",
            CONF_ICON: "mdi:home",
        },
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    saved = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_USERS: [],
            CONF_PERSONS: [],
            CONF_VIEWS: ["lovelace|jardin"],
            CONF_COLOR: "#abcdef",
            CONF_ICON: "mdi:home",
        },
    )
    assert saved["type"] == "create_entry"
    await hass.async_block_till_done()
    settings = entry_settings(entry)
    assert settings[CONF_COLOR] == "#abcdef"
    assert settings[CONF_GUEST]["expires_at"] == guest["expires_at"]
    assert settings[CONF_GUEST]["enabled"] is True
    assert settings[CONF_NOTIFICATIONS]["on_arrive"] is True
    assert settings[CONF_DEFAULT_PANEL_MANAGED] is True
    assert settings[CONF_DEFAULT_PANEL] == "map"
    assert settings[CONF_PRIORITY] == 7
    assert settings[CONF_VIEWS] == ["lovelace|jardin"]


async def test_invite_keeps_members_stored_in_data(
    hass: HomeAssistant,
    lovelace_storage: dict[str, Any],
    hass_read_only_user: Any,
) -> None:
    """Accepter une invitation ajoute l'invité sans effacer les membres de data."""
    entry = await add_data_group(
        hass,
        "Invites",
        {
            CONF_USERS: [hass_read_only_user.id],
            CONF_PERSONS: ["person.paul"],
            CONF_VIEWS: ["lovelace|jardin"],
        },
    )
    assert entry.options == {}
    manager = hass.data[DOMAIN]
    invite = await manager.invites.async_create_invite(entry.entry_id, ttl_hours=2)
    redeemed = await manager.invites.async_redeem(
        invite["token"],
        display_name="Paul Invite",
        username="paul_invite_072",
        password="SuperPassword2026!",
    )
    await hass.async_block_till_done()
    users = entry_settings(entry)[CONF_USERS]
    assert hass_read_only_user.id in users
    assert redeemed["user_id"] in users
    assert entry_settings(entry)[CONF_PERSONS] == ["person.paul"]
    assert entry_settings(entry)[CONF_VIEWS] == ["lovelace|jardin"]


async def test_failed_invite_removes_orphan_user(
    hass: HomeAssistant, lovelace_storage: dict[str, Any], local_auth: Any
) -> None:
    """Un nom d'utilisateur déjà pris ne laisse pas de compte orphelin."""
    entry = await add_data_group(hass, "Invites", {CONF_USERS: [], CONF_PERSONS: []})
    provider = local_auth
    await provider.async_add_auth("taken_user", "SuperPassword2026!")
    before = {u.id for u in await hass.auth.async_get_users()}
    manager = hass.data[DOMAIN]
    invite = await manager.invites.async_create_invite(entry.entry_id, ttl_hours=2)
    with pytest.raises(Exception, match="."):
        await manager.invites.async_redeem(
            invite["token"],
            display_name="Orphelin",
            username="taken_user",
            password="SuperPassword2026!",
        )
    after = await hass.auth.async_get_users()
    assert {u.id for u in after} == before
    assert not any(u.name == "Orphelin" for u in after)
    stored = await manager.invites._async_load()
    assert all(not rec.get("used") for rec in stored.values())


async def test_repair_keeps_views_stored_in_data(
    hass: HomeAssistant, lovelace_storage: dict[str, Any]
) -> None:
    """Réparer une vue manquante ne délie pas les autres vues stockées dans data."""
    entry = await add_data_group(
        hass,
        "Jardin",
        {
            CONF_USERS: [],
            CONF_PERSONS: [],
            CONF_VIEWS: ["lovelace|jardin", "lovelace|fantome"],
            CONF_ITEMS: ["lovelace|accueil|gxa:dead", "lovelace|jardin|gxa:keep"],
        },
    )
    assert entry.options == {}
    flow = await async_create_fix_flow(
        hass,
        f"missing_view_{entry.entry_id}",
        {
            "kind": "missing_view",
            "entry_id": entry.entry_id,
            "group": entry.title,
            "view_key": "lovelace|fantome",
            "target": "lovelace|fantome",
        },
    )
    flow.hass = hass
    await flow.async_step_confirm({})
    assert entry_settings(entry)[CONF_VIEWS] == ["lovelace|jardin"]
    assert entry_settings(entry)[CONF_ITEMS] == [
        "lovelace|accueil|gxa:dead",
        "lovelace|jardin|gxa:keep",
    ]

    flow = await async_create_fix_flow(
        hass,
        f"missing_item_{entry.entry_id}",
        {
            "kind": "missing_item",
            "entry_id": entry.entry_id,
            "group": entry.title,
            "item_key": "lovelace|accueil|gxa:dead",
            "target": "lovelace|accueil|gxa:dead",
        },
    )
    flow.hass = hass
    await flow.async_step_confirm({})
    assert entry_settings(entry)[CONF_ITEMS] == ["lovelace|jardin|gxa:keep"]
    assert entry_settings(entry)[CONF_VIEWS] == ["lovelace|jardin"]
    ir.async_get(hass)


async def test_history_and_state_use_registered_sensor(
    hass: HomeAssistant,
    lovelace_storage: dict[str, Any],
    hass_ws_client: Any,
) -> None:
    """L'historique et l'état utilisent l'entity_id réel du capteur."""
    entry = await add_data_group(
        hass, "Famille", {CONF_USERS: [], CONF_PERSONS: ["person.xavier"]}
    )
    hass.states.async_set("person.xavier", "home", {"friendly_name": "Xavier"})
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_present_members"
    )
    assert entity_id is not None
    assert entity_id.endswith("_members_present")

    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/state"})
    state = await client.receive_json()
    group = next(
        g for g in state["result"]["groups"] if g["entry_id"] == entry.entry_id
    )
    assert group["sensor_entity_id"] == entity_id

    await client.send_json({"id": 2, "type": f"{DOMAIN}/history", "range": "24h"})
    history = await client.receive_json()
    serie = next(
        s for s in history["result"]["series"] if s["entry_id"] == entry.entry_id
    )
    assert serie["entity_id"] == entity_id
    assert any(value > 0 for value in serie["buckets"])


async def test_restore_backup_checks_files_in_executor(
    hass: HomeAssistant, lovelace_storage: dict[str, Any]
) -> None:
    """resolve() et is_file() de la restauration s'exécutent hors de la boucle."""
    entry = await add_data_group(hass, "Famille", {CONF_USERS: []})
    manager = entry.runtime_data
    backup_dir = Path(hass.config.path(BACKUP_DIR))
    backup_dir.mkdir(parents=True, exist_ok=True)
    (backup_dir / "ok.json").write_text(
        json.dumps({"dashboard": "lovelace", "config": {"views": []}}),
        encoding="utf-8",
    )

    loop_thread = threading.get_ident()
    seen: list[int] = []
    original_resolve = Path.resolve
    original_is_file = Path.is_file

    def resolve(self: Path, *args: Any, **kwargs: Any) -> Path:
        seen.append(threading.get_ident())
        return original_resolve(self, *args, **kwargs)

    def is_file(self: Path) -> bool:
        seen.append(threading.get_ident())
        return original_is_file(self)

    with (
        patch.object(Path, "resolve", resolve),
        patch.object(Path, "is_file", is_file),
    ):
        with pytest.raises(HomeAssistantError):
            await manager.async_restore_backup("absent.json")
        result = await manager.async_restore_backup("ok.json")
    assert result is not None
    assert seen
    assert all(ident != loop_thread for ident in seen)


def test_frontend_saves_default_panel_and_renders_drag() -> None:
    """Le panneau envoie le tableau par défaut et rend le glisser-déposer."""
    panel = Path("custom_components/groupexa/frontend/groupexa-panel.js").read_text(
        encoding="utf-8"
    )
    card = Path("custom_components/groupexa/frontend/groupexa-card.js").read_text(
        encoding="utf-8"
    )
    assert "default_panel_managed: Boolean(this._draft.default_panel_managed)" in panel
    assert "default_panel: this._draft.default_panel" in panel
    assert "priority: Number.isFinite(Number(this._draft.priority))" in panel
    assert "data-drag-member=" in panel
    assert "data-drop-group=" in panel
    assert "renderMoveSelect(u.id)" in panel
    assert "renderMoveSelect(p.entity_id)" in panel
    assert "a.schedule_enabled" in card
    assert "a.guest_enabled" in card
    assert "a.guest_expires_at" in card
    assert "a.schedule?.enabled" not in card
    assert "a.guest_expired" not in card


async def test_panel_save_keeps_default_dashboard(
    hass: HomeAssistant,
    lovelace_storage: dict[str, Any],
    hass_ws_client: Any,
) -> None:
    """Le websocket accepte et enregistre le tableau de bord par défaut."""
    entry = await add_data_group(
        hass,
        "Famille",
        {
            CONF_USERS: [],
            CONF_PERSONS: [],
            CONF_VIEWS: ["lovelace|jardin"],
            CONF_GUEST: {
                "enabled": True,
                "expires_at": "2027-03-01T12:00:00+01:00",
                "auto_delete": True,
            },
        },
    )
    client = await hass_ws_client(hass)
    await client.send_json(
        {
            "id": 1,
            "type": f"{DOMAIN}/group/update",
            "entry_id": entry.entry_id,
            "default_panel_managed": True,
            "default_panel": "map",
            "priority": 12,
        }
    )
    resp = await client.receive_json()
    assert resp["success"] is True
    await hass.async_block_till_done()
    settings = entry_settings(entry)
    assert settings[CONF_DEFAULT_PANEL_MANAGED] is True
    assert settings[CONF_DEFAULT_PANEL] == "map"
    assert settings[CONF_PRIORITY] == 12
    assert settings[CONF_VIEWS] == ["lovelace|jardin"]
    assert settings[CONF_GUEST]["enabled"] is True


async def test_reconciled_item_key_keeps_data_members(
    hass: HomeAssistant,
    lovelace_storage: dict[str, Any],
    hass_read_only_user: Any,
) -> None:
    """La réconciliation d'une clé de carte ne doit pas effacer les membres de data."""
    entry = await add_data_group(
        hass,
        "Famille",
        {
            CONF_USERS: [hass_read_only_user.id],
            CONF_PERSONS: ["person.paul"],
            CONF_VIEWS: ["lovelace|jardin"],
            CONF_ITEMS: ["lovelace|accueil|cfp:old"],
        },
    )
    assert entry.options == {}
    await entry.runtime_data._async_replace_reconciled_key(
        "lovelace|accueil|cfp:old", "lovelace|accueil|cfp:new"
    )
    settings = entry_settings(entry)
    assert settings[CONF_ITEMS] == ["lovelace|accueil|cfp:new"]
    assert settings[CONF_USERS] == [hass_read_only_user.id]
    assert settings[CONF_PERSONS] == ["person.paul"]
    assert settings[CONF_VIEWS] == ["lovelace|jardin"]


async def test_sensor_lookup_falls_back_when_unregistered(
    hass: HomeAssistant,
    lovelace_storage: dict[str, Any],
    hass_ws_client: Any,
) -> None:
    """Sans entrée de registre, l'identifiant de repli garde le suffixe du capteur."""
    entry = await add_data_group(hass, "Famille", {CONF_USERS: []})
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_present_members"
    )
    assert entity_id is not None
    registry.async_remove(entity_id)
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/state"})
    state = await client.receive_json()
    group = next(
        g for g in state["result"]["groups"] if g["entry_id"] == entry.entry_id
    )
    assert group["sensor_entity_id"].endswith("_members_present")


async def test_invite_failure_after_login_cleans_up(
    hass: HomeAssistant,
    lovelace_storage: dict[str, Any],
    local_auth: Any,
) -> None:
    """Si la création du compte échoue après le login, le login est retiré."""
    entry = await add_data_group(hass, "Invites", {CONF_USERS: []})
    manager = hass.data[DOMAIN]
    invite = await manager.invites.async_create_invite(entry.entry_id, ttl_hours=2)
    before = {u.id for u in await hass.auth.async_get_users()}
    with (
        patch.object(hass.auth, "async_create_user", side_effect=RuntimeError("boom")),
        pytest.raises(RuntimeError, match="boom"),
    ):
        await manager.invites.async_redeem(
            invite["token"],
            display_name="Plus tard",
            username="later_user",
            password="SuperPassword2026!",
        )
    assert {u.id for u in await hass.auth.async_get_users()} == before
    names = [u["username"] for u in local_auth.data.users]
    assert "later_user" not in names

    invite2 = await manager.invites.async_create_invite(entry.entry_id, ttl_hours=2)
    with (
        patch.object(
            hass.auth,
            "async_link_user",
            side_effect=RuntimeError("link"),
        ),
        patch.object(
            hass.auth,
            "async_remove_user",
            side_effect=RuntimeError("remove"),
        ),
        patch.object(
            local_auth,
            "async_remove_auth",
            side_effect=RuntimeError("auth"),
        ),
        pytest.raises(RuntimeError, match="link"),
    ):
        await manager.invites.async_redeem(
            invite2["token"],
            display_name="Lien",
            username="link_user",
            password="SuperPassword2026!",
        )
