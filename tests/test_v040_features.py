"""Tests des 6 fonctionnalités de Groupexa 0.4.0."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from homeassistant.core import Context, Event, HomeAssistant
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.groupexa.const import (
    CONF_COLOR,
    CONF_GUEST,
    CONF_ICON,
    CONF_ITEMS,
    CONF_NOTIFICATIONS,
    CONF_PERSONS,
    CONF_USERS,
    CONF_VIEWS,
    DOMAIN,
    EVENT_ALL_HOME,
    EVENT_FIRST_ARRIVED,
    EVENT_GROUP_DEACTIVATED,
    EVENT_GROUP_EMPTY,
    EVENT_LAST_LEFT,
    EVENT_MEMBER_ADDED,
    EVENT_MEMBER_REMOVED,
    SERVICE_ADD_MEMBER,
    SERVICE_NOTIFY,
    SERVICE_REMOVE_MEMBER,
    TRIGGER_TYPES,
)
from custom_components.groupexa.device_trigger import async_get_triggers
from custom_components.groupexa.diagnostics import async_get_config_entry_diagnostics
from custom_components.groupexa.item_identity import is_stable_item_key
from custom_components.groupexa.repairs import async_create_fix_flow

from .conftest import setup_lovelace, views_of

REORDER_CONFIG: dict[str, Any] = {
    "title": "Maison Stable",
    "views": [
        {
            "title": "Salon",
            "path": "salon",
            "sections": [
                {
                    "title": "Éclairage",
                    "cards": [
                        {
                            "type": "entities",
                            "title": "Lampes Salon",
                            "entities": ["light.salon"],
                        },
                        {
                            "type": "button",
                            "name": "Alarme",
                            "entity": "alarm_control_panel.home",
                        },
                    ],
                },
                {
                    "title": "Chauffage",
                    "cards": [
                        {"type": "thermostat", "entity": "climate.salon"},
                    ],
                },
            ],
            "cards": [],
        }
    ],
}


@pytest.fixture
def lovelace_reorder_storage(hass_storage: dict[str, Any]) -> dict[str, Any]:
    """Dashboard storage pour tester migration 0.3.0, réordonnancement et suppression."""
    hass_storage["lovelace"] = {
        "version": 1,
        "key": "lovelace",
        "data": {"config": deepcopy(REORDER_CONFIG)},
    }
    return hass_storage


# ---------------------------------------------------------------------------
# 1. Repérage stable des cartes et sections (migration, réordonnancement, suppression)
# ---------------------------------------------------------------------------


async def test_stable_items_migration_reorder_insert_and_delete(
    hass: HomeAssistant, lovelace_reorder_storage: dict[str, Any]
) -> None:
    """Clé 0.3.0 migrée en empreinte stable, survit au réordonnancement/insertion, signale suppression."""
    admin = await hass.auth.async_create_user("Admin", group_ids=["system-admin"])
    membre = await hass.auth.async_create_user("Membre", group_ids=["system-users"])
    await setup_lovelace(hass)

    # Lien 0.3.0 basé sur l'index : section 0, carte 0 ("Lampes Salon")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Famille",
        data={"name": "Famille"},
        options={
            CONF_USERS: [membre.id],
            CONF_PERSONS: [],
            CONF_VIEWS: [],
            CONF_ITEMS: ["lovelace|salon|s:0|c:0"],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    # Migration automatique vers une empreinte stable cfp:*
    assert len(entry.options[CONF_ITEMS]) == 1
    stable_key = entry.options[CONF_ITEMS][0]
    assert is_stable_item_key(stable_key)

    manager = hass.data[DOMAIN]
    dashboard = manager._get_dashboard("lovelace")
    cfg = deepcopy(await dashboard.async_load(False))

    # Insertion d'une nouvelle section en tête + réordonnancement des cartes dans Éclairage !
    eclairage = cfg["views"][0]["sections"][0]
    eclairage["cards"].reverse()  # Lampes Salon passe de l'index 0 à l'index 1
    eclairage["cards"].insert(
        0, {"type": "markdown", "title": "Intro", "content": "Bienvenue"}
    )
    cfg["views"][0]["sections"].insert(0, {"title": "Nouvelle section", "cards": []})
    await dashboard.async_save(cfg)

    report = await manager.async_sync()
    assert report["missing_items"] == []

    views_after = views_of(lovelace_reorder_storage)
    # La nouvelle section à l'index 0 ne doit PAS recevoir de visibility !
    assert "visibility" not in views_after[0]["sections"][0]
    # La carte "Lampes Salon" (désormais section 1, carte 2) garde la visibility Groupexa !
    moved_cards = views_after[0]["sections"][1]["cards"]
    lampes = next(c for c in moved_cards if c.get("title") == "Lampes Salon")
    assert lampes["visibility"] == [
        {"condition": "user", "users": sorted({admin.id, membre.id})}
    ]

    # Suppression de la carte "Lampes Salon" → signalée dans missing_items + Réparations
    cfg2 = deepcopy(await dashboard.async_load(False))
    cfg2["views"][0]["sections"][1]["cards"] = [
        c
        for c in cfg2["views"][0]["sections"][1]["cards"]
        if c.get("title") != "Lampes Salon"
    ]
    await dashboard.async_save(cfg2)

    report2 = await manager.async_sync()
    assert stable_key in report2["missing_items"]

    issue_reg = ir.async_get(hass)
    missing_issues = [
        issue
        for (dom, iid), issue in issue_reg.issues.items()
        if dom == DOMAIN and iid.startswith("missing_item_")
    ]
    assert len(missing_issues) == 1

    # Flux de réparation : délie la carte introuvable et supprime l'issue
    issue = missing_issues[0]
    flow = await async_create_fix_flow(hass, issue.issue_id, issue.data)
    flow.hass = hass
    res = await flow.async_step_confirm(user_input={})
    assert res["type"] == "create_entry"
    assert entry.options[CONF_ITEMS] == []
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue.issue_id) is None


# ---------------------------------------------------------------------------
# 2. Diagnostics & Réparations (redaction + vue manquante + personne sans user)
# ---------------------------------------------------------------------------


async def test_diagnostics_redacts_sensitive_and_repairs_missing_view(
    hass: HomeAssistant, lovelace_storage: dict[str, Any]
) -> None:
    """Diagnostics masque les données sensibles ; Réparations crée les issues attendues."""
    await setup_lovelace(hass)
    hass.states.async_set("person.sans_compte", "home", {"friendly_name": "Invité"})

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TestDiag",
        data={"name": "TestDiag"},
        options={
            CONF_USERS: ["secret-user-id"],
            CONF_PERSONS: ["person.sans_compte"],
            CONF_VIEWS: ["lovelace|vue_supprimee"],
            CONF_NOTIFICATIONS: {"notify_services": ["notify.mobile_app_secret"]},
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["settings"][CONF_USERS] == "**REDACTED**"
    assert diag["settings"][CONF_PERSONS] == "**REDACTED**"
    assert diag["settings"][CONF_NOTIFICATIONS]["notify_services"] == "**REDACTED**"

    issue_reg = ir.async_get(hass)
    issue_ids = [iid for (dom, iid) in issue_reg.issues if dom == DOMAIN]
    assert any(i.startswith("missing_view_") for i in issue_ids)
    assert any(i.startswith("person_no_user_") for i in issue_ids)


# ---------------------------------------------------------------------------
# 3. Déclencheurs d'appareil & événements bus groupexa_*
# ---------------------------------------------------------------------------


async def test_device_triggers_and_bus_events(
    hass: HomeAssistant, lovelace_storage: dict[str, Any]
) -> None:
    """Les 8 device triggers sont exposés et les événements bus se déclenchent."""
    await setup_lovelace(hass)
    hass.states.async_set("person.alice", "not_home", {"friendly_name": "Alice"})

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Foyer",
        data={"name": "Foyer"},
        options={CONF_USERS: [], CONF_PERSONS: ["person.alice"], CONF_VIEWS: []},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    dev_reg = dr.async_get(hass)
    devices = dr.async_entries_for_config_entry(dev_reg, entry.entry_id)
    device = devices[0] if devices else None
    assert device is not None
    triggers = await async_get_triggers(hass, device.id)
    assert {t["type"] for t in triggers} == set(TRIGGER_TYPES)

    received: list[tuple[str, dict[str, Any]]] = []
    for ev_name in (
        EVENT_FIRST_ARRIVED,
        EVENT_ALL_HOME,
        EVENT_LAST_LEFT,
        EVENT_GROUP_EMPTY,
        EVENT_MEMBER_ADDED,
        EVENT_MEMBER_REMOVED,
    ):
        hass.bus.async_listen(
            ev_name,
            lambda e, name=ev_name: received.append((name, dict(e.data))),
        )

    # Alice arrive → first_arrived + all_home
    hass.states.async_set("person.alice", "home", {"friendly_name": "Alice"})
    await hass.async_block_till_done()
    names = [n for n, _ in received]
    assert EVENT_FIRST_ARRIVED in names
    assert EVENT_ALL_HOME in names

    # Alice part → last_left + group_empty
    hass.states.async_set("person.alice", "not_home", {"friendly_name": "Alice"})
    await hass.async_block_till_done()
    names = [n for n, _ in received]
    assert EVENT_LAST_LEFT in names
    assert EVENT_GROUP_EMPTY in names

    # Ajout / retrait membre par service → member_added / member_removed
    await hass.services.async_call(
        DOMAIN,
        SERVICE_ADD_MEMBER,
        {"group": "Foyer", "member": "person.bob"},
        blocking=True,
    )
    await hass.services.async_call(
        DOMAIN,
        SERVICE_REMOVE_MEMBER,
        {"group": "Foyer", "member": "person.bob"},
        blocking=True,
    )
    await hass.async_block_till_done()
    names = [n for n, _ in received]
    assert EVENT_MEMBER_ADDED in names
    assert EVENT_MEMBER_REMOVED in names


# ---------------------------------------------------------------------------
# 4. Notifications par groupe (groupexa.notify + règles présence)
# ---------------------------------------------------------------------------


async def test_group_notify_service_auth_and_presence_rule(
    hass: HomeAssistant,
    lovelace_storage: dict[str, Any],
    hass_read_only_user,
) -> None:
    """groupexa.notify autorise les automations/admins, refuse les non-admins, et notifie à l'arrivée."""
    await setup_lovelace(hass)
    hass.states.async_set("person.xavier", "not_home", {"friendly_name": "Xavier"})

    sent_calls: list[dict[str, Any]] = []

    async def _fake_notify(call) -> None:
        sent_calls.append(dict(call.data))

    hass.services.async_register("notify", "mobile_app_iphone", _fake_notify)

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Famille",
        data={"name": "Famille"},
        options={
            CONF_USERS: [],
            CONF_PERSONS: ["person.xavier"],
            CONF_VIEWS: [],
            CONF_NOTIFICATIONS: {
                "on_arrive": True,
                "on_leave": False,
                "target_groups": [],
                "notify_services": ["notify.mobile_app_iphone"],
                "message_arrive": "{person} est à la maison ({group})",
            },
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    # Non-admin refusé
    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_NOTIFY,
            {"group": "Famille", "message": "Test"},
            blocking=True,
            context=Context(user_id=hass_read_only_user.id),
        )

    # Appel interne (automation, user_id=None) autorisé
    resp = await hass.services.async_call(
        DOMAIN,
        SERVICE_NOTIFY,
        {"group": "Famille", "message": "Coucou {group}", "title": "Info"},
        blocking=True,
        return_response=True,
    )
    assert resp["sent"] == ["notify.mobile_app_iphone"]
    assert sent_calls[-1]["message"] == "Coucou Famille"

    # Arrivée automatique de Xavier → notification envoyée
    hass.states.async_set("person.xavier", "home", {"friendly_name": "Xavier"})
    await hass.async_block_till_done()
    assert any("Xavier est à la maison (Famille)" in c["message"] for c in sent_calls)


# ---------------------------------------------------------------------------
# 5. Dupliquer, Exporter/Importer JSON, Journal
# ---------------------------------------------------------------------------


async def test_duplicate_export_import_and_audit_ws(
    hass: HomeAssistant,
    lovelace_storage: dict[str, Any],
    hass_ws_client,
) -> None:
    """WS duplicate, export, import (dry_run + apply) et audit fonctionnent et journalisent."""
    await setup_lovelace(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Amis",
        data={"name": "Amis"},
        options={
            CONF_USERS: [],
            CONF_PERSONS: [],
            CONF_VIEWS: ["lovelace|jardin"],
            CONF_COLOR: "#9c27b0",
            CONF_ICON: "mdi:star",
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    ws = await hass_ws_client(hass)

    # Dupliquer vers "Voisins"
    await ws.send_json(
        {
            "id": 1,
            "type": "groupexa/group/duplicate",
            "entry_id": entry.entry_id,
            "name": "Voisins",
        }
    )
    dup_resp = await ws.receive_json()
    assert dup_resp["success"] is True
    names = {g["name"] for g in dup_resp["result"]["state"]["groups"]}
    assert {"Amis", "Voisins"} <= names

    # Anti-doublon sur duplicate
    await ws.send_json(
        {
            "id": 2,
            "type": "groupexa/group/duplicate",
            "entry_id": entry.entry_id,
            "name": "amis",
        }
    )
    dup_err = await ws.receive_json()
    assert dup_err["success"] is False
    assert dup_err["error"]["code"] == "already_exists"

    # Export JSON
    await ws.send_json({"id": 3, "type": "groupexa/export"})
    exp_resp = await ws.receive_json()
    assert exp_resp["success"] is True
    exported = exp_resp["result"]
    assert exported["schema_version"] == 1
    assert len(exported["groups"]) == 3  # Deux groupes manuels + Administrateurs

    # Import dry_run avec un nouveau groupe "Vacances"
    payload = deepcopy(exported)
    payload["groups"].append(
        {"name": "Vacances", "color": "#4caf50", "icon": "mdi:flower"}
    )
    await ws.send_json(
        {"id": 4, "type": "groupexa/import", "payload": payload, "dry_run": True}
    )
    dry_resp = await ws.receive_json()
    assert dry_resp["success"] is True
    assert dry_resp["result"]["preview"]["to_create"] == ["Vacances"]

    # Import effectif (dry_run=False)
    await ws.send_json(
        {"id": 5, "type": "groupexa/import", "payload": payload, "dry_run": False}
    )
    imp_resp = await ws.receive_json()
    assert imp_resp["success"] is True
    assert any(g["name"] == "Vacances" for g in imp_resp["result"]["state"]["groups"])

    # Journal des changements
    await ws.send_json({"id": 6, "type": "groupexa/audit", "limit": 20})
    audit_resp = await ws.receive_json()
    assert audit_resp["success"] is True
    actions = [e["action"] for e in audit_resp["result"]["entries"]]
    assert "group_duplicated" in actions
    assert "config_imported" in actions


# ---------------------------------------------------------------------------
# 6. Mode invité temporaire (expiration auto-delete & désactivation)
# ---------------------------------------------------------------------------


async def test_guest_mode_auto_delete_and_deactivate(
    hass: HomeAssistant, lovelace_storage: dict[str, Any], freezer
) -> None:
    """À expiration : auto_delete supprime et restaure ; auto_delete=False désactive."""
    await hass.config.async_set_time_zone("Europe/Paris")
    tz = ZoneInfo("Europe/Paris")
    freezer.move_to(datetime(2026, 7, 1, 10, 0, tzinfo=tz))

    admin = await hass.auth.async_create_user("Admin", group_ids=["system-admin"])
    invite = await hass.auth.async_create_user("Invité", group_ids=["system-users"])
    await setup_lovelace(hass)

    entry_del = MockConfigEntry(
        domain=DOMAIN,
        title="Invité AutoDel",
        data={"name": "Invité AutoDel"},
        options={
            CONF_USERS: [invite.id],
            CONF_PERSONS: [],
            CONF_VIEWS: ["lovelace|jardin"],
            CONF_GUEST: {
                "enabled": True,
                "expires_at": "2026-07-01T12:00:00+02:00",
                "auto_delete": True,
            },
        },
    )
    entry_keep = MockConfigEntry(
        domain=DOMAIN,
        title="Invité Keep",
        data={"name": "Invité Keep"},
        options={
            CONF_USERS: [invite.id],
            CONF_PERSONS: [],
            CONF_VIEWS: ["lovelace|accueil"],
            CONF_GUEST: {
                "enabled": True,
                "expires_at": "2026-07-01T12:00:00+02:00",
                "auto_delete": False,
            },
        },
    )
    entry_del.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry_del.entry_id)
    entry_keep.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry_keep.entry_id)
    await hass.async_block_till_done()

    # Avant 12:00 : les deux groupes sont actifs
    manager = hass.data[DOMAIN]
    assert manager.is_entry_active(entry_del) is True
    assert manager.is_entry_active(entry_keep) is True

    deactivated_events: list[Event] = []
    hass.bus.async_listen(EVENT_GROUP_DEACTIVATED, deactivated_events.append)

    # Après 12:00 : entry_del supprimé (jardin restauré), entry_keep désactivé (accueil réservé admin)
    freezer.move_to(datetime(2026, 7, 1, 13, 0, tzinfo=tz))
    await manager.async_sync()
    await hass.async_block_till_done()

    assert hass.config_entries.async_get_entry(entry_del.entry_id) is None
    assert hass.config_entries.async_get_entry(entry_keep.entry_id) is not None
    assert manager.is_entry_active(entry_keep) is False
    assert len(deactivated_events) >= 1

    views_after = views_of(lovelace_storage)
    assert "visible" not in views_after[1]  # jardin restauré après suppression
    accueil_uids = {u["user"] for u in views_after[0]["visible"]}
    assert invite.id not in accueil_uids
    assert admin.id in accueil_uids

    # Entrées au journal créées
    audit_actions = [e["action"] for e in await manager.audit.async_list(limit=20)]
    assert "guest_expired_deleted" in audit_actions
    assert "guest_expired_deactivated" in audit_actions

    # Déchargement propre sans fuite de minuteurs
    assert await hass.config_entries.async_unload(entry_keep.entry_id)
    await hass.async_block_till_done()
    assert manager._unsub_schedule is None
