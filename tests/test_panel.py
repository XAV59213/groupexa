"""Tests du panneau latéral, des commandes WebSocket et de la migration 0.1.0."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from homeassistant.components import frontend
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.components.lovelace.dashboard import LovelaceYAML
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.groupexa.const import BACKUP_DIR, DOMAIN, PANEL_URL_PATH

from .conftest import setup_lovelace, views_of


async def _setup_entry(
    hass: HomeAssistant,
    title: str = "Famille",
    *,
    users: list[str] | None = None,
    persons: list[str] | None = None,
    views: list[str] | None = None,
    options: dict[str, Any] | None = None,
    minor_version: int = 2,
) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=title,
        unique_id=title.lower(),
        version=1,
        minor_version=minor_version,
        data={
            "name": title,
            "users": users or [],
            "persons": persons or [],
            "views": views or [],
        },
        options=options or {},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_panel_registered_once_with_require_admin_and_removed_on_last_unload(
    hass: HomeAssistant, lovelace_storage
) -> None:
    """Panneau enregistré une fois (admin) et retiré au dernier déchargement."""
    await setup_lovelace(hass)
    entry1 = await _setup_entry(hass, "Famille")

    panels = hass.data[frontend.DATA_PANELS]
    assert PANEL_URL_PATH in panels
    panel = panels[PANEL_URL_PATH]
    assert panel.require_admin is True
    assert panel.sidebar_title == "Groupexa"
    assert panel.sidebar_icon == "mdi:account-group"

    # Deuxième entrée : toujours un seul panneau.
    entry2 = await _setup_entry(hass, "Amis")
    assert PANEL_URL_PATH in hass.data[frontend.DATA_PANELS]

    # Décharger la première entrée : le panneau reste présent.
    assert await hass.config_entries.async_unload(entry1.entry_id)
    await hass.async_block_till_done()
    assert PANEL_URL_PATH in hass.data[frontend.DATA_PANELS]

    # Décharger le groupe automatique, puis la dernière entrée : le panneau est retiré.
    for auto in hass.config_entries.async_entries("groupexa"):
        if auto.data.get("admin_group"):
            assert await hass.config_entries.async_unload(auto.entry_id)
    assert await hass.config_entries.async_unload(entry2.entry_id)
    await hass.async_block_till_done()
    assert PANEL_URL_PATH not in hass.data[frontend.DATA_PANELS]


WS_COMMANDS = [
    {"type": f"{DOMAIN}/state"},
    {"type": f"{DOMAIN}/group/create", "name": "Invites"},
    {"type": f"{DOMAIN}/group/rename", "entry_id": "placeholder", "name": "Renomme"},
    {"type": f"{DOMAIN}/group/update", "entry_id": "placeholder", "users": []},
    {"type": f"{DOMAIN}/group/delete", "entry_id": "placeholder"},
    {"type": f"{DOMAIN}/sync"},
    {"type": f"{DOMAIN}/backups/list"},
    {"type": f"{DOMAIN}/backups/restore", "filename": "fake.json"},
]


@pytest.mark.parametrize("payload", WS_COMMANDS)
async def test_ws_commands_refused_for_non_admin(
    hass: HomeAssistant,
    lovelace_storage,
    hass_ws_client,
    hass_read_only_access_token: str,
    payload: dict[str, Any],
) -> None:
    """Toutes les commandes WebSocket (lecture comprise) refusent un non-admin."""
    await setup_lovelace(hass)
    entry = await _setup_entry(hass, "Famille", users=["u-xavier"])

    msg = dict(payload)
    if msg.get("entry_id") == "placeholder":
        msg["entry_id"] = entry.entry_id

    client = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    await client.send_json({"id": 1, **msg})
    resp = await client.receive_json()
    assert resp["success"] is False
    assert resp["error"]["code"] == "unauthorized"


async def test_ws_crud_groups_members_views_and_yaml_dashboard(
    hass: HomeAssistant,
    lovelace_storage,
    hass_ws_client,
    hass_admin_user,
) -> None:
    """CRUD complet des groupes, membres, vues et détection des dashboards YAML."""
    await setup_lovelace(hass)
    hass.states.async_set(
        "person.marie", "home", {"user_id": "u-marie", "friendly_name": "Marie"}
    )
    # Ajoute un dashboard YAML factice pour vérifier son marquage non gérable.
    hass.data[LOVELACE_DATA].dashboards["yaml-dash"] = LovelaceYAML(
        hass, "yaml-dash", {"title": "YAML", "filename": "ui-yaml.yaml"}
    )

    await _setup_entry(hass, "Famille", users=[hass_admin_user.id])
    client = await hass_ws_client(hass)

    # 1. État initial
    await client.send_json({"id": 1, "type": f"{DOMAIN}/state"})
    resp = await client.receive_json()
    assert resp["success"] is True
    state = resp["result"]
    assert [g["name"] for g in state["groups"] if g.get("is_admin_group")] == ["Admins"]
    manual_groups = [g for g in state["groups"] if not g.get("is_admin_group")]
    assert len(manual_groups) == 1
    assert manual_groups[0]["name"] == "Famille"
    dash_by_path = {d["url_path"]: d for d in state["dashboards"]}
    assert dash_by_path["lovelace"]["editable"] is True
    assert dash_by_path["yaml-dash"]["editable"] is False
    assert dash_by_path["yaml-dash"]["mode"] == "yaml"

    # 2. Création d'un groupe
    await client.send_json(
        {
            "id": 2,
            "type": f"{DOMAIN}/group/create",
            "name": "Jardinier",
            "persons": ["person.marie"],
            "views": ["lovelace|jardin"],
        }
    )
    resp = await client.receive_json()
    assert resp["success"] is True
    jardinier_id = resp["result"]["entry_id"]
    expected_marie = sorted([hass_admin_user.id, "u-marie"])
    assert views_of(lovelace_storage)[1]["visible"] == [
        {"user": uid} for uid in expected_marie
    ]

    # Refus doublon
    await client.send_json(
        {"id": 3, "type": f"{DOMAIN}/group/create", "name": "jardinier"}
    )
    resp = await client.receive_json()
    assert resp["success"] is False
    assert resp["error"]["code"] == "already_exists"

    # 3. Renommage
    await client.send_json(
        {
            "id": 4,
            "type": f"{DOMAIN}/group/rename",
            "entry_id": jardinier_id,
            "name": "Entretien",
        }
    )
    resp = await client.receive_json()
    assert resp["success"] is True
    names = {g["name"] for g in resp["result"]["state"]["groups"]}
    assert "Entretien" in names and "Jardinier" not in names

    # 4. Mise à jour membres + vues
    await client.send_json(
        {
            "id": 5,
            "type": f"{DOMAIN}/group/update",
            "entry_id": jardinier_id,
            "users": ["u-sam"],
            "persons": ["person.marie"],
            "views": ["lovelace|jardin", "autre-dashboard|cameras"],
        }
    )
    resp = await client.receive_json()
    assert resp["success"] is True
    expected = [
        {"user": uid} for uid in sorted([hass_admin_user.id, "u-marie", "u-sam"])
    ]
    assert views_of(lovelace_storage)[1]["visible"] == expected
    assert views_of(lovelace_storage, "lovelace.autre")[0]["visible"] == expected

    # 5. Resynchronisation via WS
    await client.send_json({"id": 6, "type": f"{DOMAIN}/sync"})
    resp = await client.receive_json()
    assert resp["success"] is True
    assert "lovelace|jardin" in resp["result"]["result"]["unchanged"]

    # 6. Suppression et restauration de la visibilité d'origine
    await client.send_json(
        {"id": 7, "type": f"{DOMAIN}/group/delete", "entry_id": jardinier_id}
    )
    resp = await client.receive_json()
    assert resp["success"] is True
    assert "visible" not in views_of(lovelace_storage)[1]


async def test_ws_backups_list_and_restore(
    hass: HomeAssistant, lovelace_storage, hass_ws_client, hass_admin_user
) -> None:
    """Liste et restauration d'une sauvegarde de dashboard + refus path traversal."""
    await setup_lovelace(hass)
    backup_dir = Path(hass.config.path(BACKUP_DIR))
    if backup_dir.exists():
        for f in backup_dir.glob("*.json"):
            f.unlink()

    await _setup_entry(hass, "Jardinier", users=["u-jardin"], views=["lovelace|jardin"])
    expected_jardin = sorted([hass_admin_user.id, "u-jardin"])
    assert views_of(lovelace_storage)[1]["visible"] == [
        {"user": uid} for uid in expected_jardin
    ]

    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/backups/list"})
    resp = await client.receive_json()
    assert resp["success"] is True
    backups = resp["result"]["backups"]
    assert len(backups) == 1
    filename = backups[0]["filename"]
    assert backups[0]["dashboard"] == "lovelace"

    # Path traversal refusé
    await client.send_json(
        {"id": 2, "type": f"{DOMAIN}/backups/restore", "filename": "../secret.json"}
    )
    resp = await client.receive_json()
    assert resp["success"] is False
    assert resp["error"]["code"] == "restore_failed"

    # Restauration valide : la vue jardin retrouve son état d'avant (sans visible).
    await client.send_json(
        {"id": 3, "type": f"{DOMAIN}/backups/restore", "filename": filename}
    )
    resp = await client.receive_json()
    assert resp["success"] is True
    assert resp["result"]["result"]["restored"] == filename
    assert resp["result"]["result"]["safety_backup"] is not None
    assert "visible" not in views_of(lovelace_storage)[1]


async def test_migration_from_0_1_0_preserves_members_and_views(
    hass: HomeAssistant, lovelace_storage
) -> None:
    """Une entrée 0.1.0 (minor_version=1) migre vers 1.2 sans perte."""
    await setup_lovelace(hass)
    hass.states.async_set("person.xavier", "home", {"user_id": "u-xavier"})

    entry = await _setup_entry(
        hass,
        "Famille",
        users=["u-paul", "u-paul"],
        persons=["person.xavier"],
        views=["lovelace|jardin"],
        options={
            "users": ["u-paul"],
            "persons": ["person.xavier"],
            "views": ["lovelace|jardin"],
        },
        minor_version=1,
    )

    assert entry.version == 1
    assert entry.minor_version == 2
    assert entry.data["users"] == ["u-paul"]
    assert entry.data["persons"] == ["person.xavier"]
    assert entry.data["views"] == ["lovelace|jardin"]
    assert views_of(lovelace_storage)[1]["visible"] == [
        {"user": "u-paul"},
        {"user": "u-xavier"},
    ]
    assert PANEL_URL_PATH in hass.data[frontend.DATA_PANELS]
