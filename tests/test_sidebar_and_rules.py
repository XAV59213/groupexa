"""Tests du menu latéral (sidebar), règle admin voit tout et anti-doublon."""

from __future__ import annotations

import asyncio

from homeassistant.components.frontend import DATA_PANELS, async_register_built_in_panel
from homeassistant.components.frontend.storage import async_user_store
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.groupexa.const import (
    CONF_NAME,
    CONF_PERSONS,
    CONF_SIDEBAR_MANAGED,
    CONF_SIDEBAR_PANELS,
    CONF_USERS,
    CONF_VIEWS,
    DOMAIN,
    FRONTEND_SIDEBAR_KEY,
    SOURCE_PANEL,
)

from .conftest import setup_lovelace, views_of


def _register_fake_panels(hass: HomeAssistant) -> None:
    """Enregistre des panneaux sidebar typiques (admin et non-admin)."""
    hass.data[DATA_PANELS] = {}
    specs = [
        ("lovelace", "lovelace", "mdi:view-dashboard", True, False),
        ("map", "map", "mdi:tooltip-account", True, False),
        ("history", "history", "mdi:chart-box", True, False),
        ("calendar", "calendar", "mdi:calendar", True, False),
        ("energy", "energy", "mdi:lightning-bolt", False, False),
        ("config", "config", "mdi:cog", True, True),
    ]
    for url_path, title, icon, default_visible, require_admin in specs:
        async_register_built_in_panel(
            hass,
            url_path,
            sidebar_title=title,
            sidebar_icon=icon,
            sidebar_default_visible=default_visible,
            frontend_url_path=url_path,
            require_admin=require_admin,
            update=True,
        )


async def _add_group(
    hass: HomeAssistant,
    name: str,
    *,
    users: list[str] | None = None,
    views: list[str] | None = None,
    sidebar_managed: bool = False,
    sidebar_panels: list[str] | None = None,
) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=name,
        unique_id=name.lower(),
        version=1,
        minor_version=2,
        data={
            CONF_NAME: name,
            CONF_USERS: users or [],
            CONF_PERSONS: [],
            CONF_VIEWS: views or [],
            CONF_SIDEBAR_MANAGED: sidebar_managed,
            CONF_SIDEBAR_PANELS: sidebar_panels or [],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_sidebar_union_notification_and_restoration(
    hass: HomeAssistant, lovelace_storage
) -> None:
    """Union des panneaux sur plusieurs groupes, notif live, sauvegarde et restauration."""
    await setup_lovelace(hass)
    _register_fake_panels(hass)

    # Le 1er utilisateur créé dans HA devient owner/admin ; on crée d abord un owner.
    await hass.auth.async_create_user("Owner", group_ids=["system-admin"])
    alice = await hass.auth.async_create_user("Alice", group_ids=["system-users"])
    bob = await hass.auth.async_create_user("Bob", group_ids=["system-users"])

    # Bob avait déjà une préférence sidebar personnalisée avant Groupexa.
    bob_store = await async_user_store(hass, bob.id)
    original_bob_sidebar = {"hiddenPanels": ["map"], "panelOrder": ["lovelace"]}
    await bob_store.async_set_item(FRONTEND_SIDEBAR_KEY, dict(original_bob_sidebar))

    # Alice est abonnée aux notifications temps réel du store frontend.
    alice_store = await async_user_store(hass, alice.id)
    notified: list[int] = []
    unsub = alice_store.async_subscribe(
        FRONTEND_SIDEBAR_KEY, lambda: notified.append(1)
    )

    g1 = await _add_group(
        hass,
        "Famille",
        users=[alice.id, bob.id],
        sidebar_managed=True,
        sidebar_panels=["lovelace", "calendar"],
    )
    g2 = await _add_group(
        hass,
        "Jardinier",
        users=[alice.id],
        sidebar_managed=True,
        sidebar_panels=["lovelace", "map", "energy"],
    )

    # Alice : union {lovelace, calendar, map, energy} -> seul "history" est masqué.
    # "energy" a default_visible=False -> ajouté dans panelOrder.
    assert alice_store.data[FRONTEND_SIDEBAR_KEY]["hiddenPanels"] == ["history"]
    assert "energy" in alice_store.data[FRONTEND_SIDEBAR_KEY]["panelOrder"]
    assert len(notified) >= 1

    # Bob : uniquement Famille {lovelace, calendar} -> energy, history, map masqués.
    assert bob_store.data[FRONTEND_SIDEBAR_KEY]["hiddenPanels"] == [
        "energy",
        "history",
        "map",
    ]

    # Passage de Famille en mode non géré : Bob retrouve son état d origine exact.
    hass.config_entries.async_update_entry(
        g1,
        options={
            CONF_USERS: [alice.id, bob.id],
            CONF_PERSONS: [],
            CONF_VIEWS: [],
            CONF_SIDEBAR_MANAGED: False,
            CONF_SIDEBAR_PANELS: ["lovelace", "calendar"],
        },
    )
    await hass.async_block_till_done()
    assert bob_store.data[FRONTEND_SIDEBAR_KEY] == original_bob_sidebar
    # Alice est toujours gérée par Jardinier : {lovelace, map, energy} -> calendar & history masqués.
    assert alice_store.data[FRONTEND_SIDEBAR_KEY]["hiddenPanels"] == [
        "calendar",
        "history",
    ]

    # Suppression de Jardinier : Alice retrouve son état d origine (None).
    await hass.config_entries.async_remove(g2.entry_id)
    await hass.async_block_till_done()
    assert alice_store.data[FRONTEND_SIDEBAR_KEY] is None
    unsub()


async def test_admin_always_sees_all_views_and_never_restricted_in_sidebar(
    hass: HomeAssistant, lovelace_storage
) -> None:
    """Règle ferme : un admin voit toutes les vues et n est jamais masqué dans la sidebar."""
    await setup_lovelace(hass)
    _register_fake_panels(hass)

    xavier = await hass.auth.async_create_user("Xavier", group_ids=["system-admin"])
    jardinier = await hass.auth.async_create_user("Paul", group_ids=["system-users"])

    # Xavier est membre de Famille (sidebar gérée très restrictive).
    await _add_group(
        hass,
        "Famille",
        users=[xavier.id],
        views=["lovelace|accueil"],
        sidebar_managed=True,
        sidebar_panels=["lovelace"],
    )
    # La vue jardin est liée UNIQUEMENT au groupe Jardinier (sans Xavier).
    await _add_group(
        hass,
        "Jardinier",
        users=[jardinier.id],
        views=["lovelace|jardin"],
        sidebar_managed=True,
        sidebar_panels=["lovelace"],
    )

    # 1. Xavier (admin) voit la vue jardin même s il n est pas dans Jardinier !
    jardin_visible = views_of(lovelace_storage)[1]["visible"]
    assert {"user": xavier.id} in jardin_visible
    assert {"user": jardinier.id} in jardin_visible

    # 2. Xavier (admin) n a AUCUN hiddenPanels appliqué dans sa sidebar.
    xavier_store = await async_user_store(hass, xavier.id)
    assert FRONTEND_SIDEBAR_KEY not in xavier_store.data

    # 3. Paul (non-admin) a bien sa sidebar restreinte.
    paul_store = await async_user_store(hass, jardinier.id)
    assert paul_store.data[FRONTEND_SIDEBAR_KEY]["hiddenPanels"] == [
        "calendar",
        "energy",
        "history",
        "map",
    ]

    # 4. Si Paul devient admin, le prochain sync restaure sa sidebar et lui donne toutes les vues.
    admin_group = await hass.auth.async_get_group("system-admin")
    assert admin_group is not None
    await hass.auth.async_update_user(jardinier, group_ids=[admin_group.id])
    await hass.data[DOMAIN].async_sync()

    assert paul_store.data[FRONTEND_SIDEBAR_KEY] is None
    accueil_visible = views_of(lovelace_storage)[0]["visible"]
    assert {"user": jardinier.id} in accueil_visible
    assert {"user": xavier.id} in accueil_visible


async def test_sidebar_backup_list_and_restore_via_ws(
    hass: HomeAssistant, lovelace_storage, hass_ws_client
) -> None:
    """Les sauvegardes de sidebar sont listées et restaurables via WS (admin only)."""
    await setup_lovelace(hass)
    _register_fake_panels(hass)

    from pathlib import Path

    from custom_components.groupexa.const import BACKUP_DIR

    backup_dir = Path(hass.config.path(BACKUP_DIR))
    if backup_dir.exists():
        for f in backup_dir.glob("*.json"):
            f.unlink()

    await hass.auth.async_create_user("Owner", group_ids=["system-admin"])
    alice = await hass.auth.async_create_user("Alice", group_ids=["system-users"])
    alice_store = await async_user_store(hass, alice.id)
    await alice_store.async_set_item(
        FRONTEND_SIDEBAR_KEY, {"hiddenPanels": ["map"], "panelOrder": []}
    )

    await _add_group(
        hass,
        "Amis",
        users=[alice.id],
        sidebar_managed=True,
        sidebar_panels=["lovelace"],
    )
    assert "history" in alice_store.data[FRONTEND_SIDEBAR_KEY]["hiddenPanels"]

    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": f"{DOMAIN}/backups/list"})
    res = await client.receive_json()
    assert res["success"] is True
    sidebar_backups = [b for b in res["result"]["backups"] if b["kind"] == "sidebar"]
    assert len(sidebar_backups) == 1
    filename = sidebar_backups[0]["filename"]

    await client.send_json(
        {"id": 2, "type": f"{DOMAIN}/backups/restore", "filename": filename}
    )
    res = await client.receive_json()
    assert res["success"] is True
    assert alice_store.data[FRONTEND_SIDEBAR_KEY] == {
        "hiddenPanels": ["map"],
        "panelOrder": [],
    }


async def test_duplicate_group_blocked_everywhere_normalized(
    hass: HomeAssistant, lovelace_storage, hass_ws_client
) -> None:
    """Doublon bloqué partout (casse, espaces, accents) : flow user, flow panel, WS create, WS rename."""
    await setup_lovelace(hass)
    hass.config.language = "fr"

    entry = await _add_group(hass, "Famille")
    other = await _add_group(hass, "Jardinier")

    # 1. Config flow utilisateur (casse + espaces + accents)
    flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {"name": "  fàmille  ", "users": [], "persons": []}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"

    # 2. Config flow programmatique source=panel
    panel_result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_PANEL},
        data={CONF_NAME: "FAMILLE"},
    )
    assert panel_result["type"] is FlowResultType.ABORT
    assert panel_result["reason"] == "already_configured"

    # 3. WS groupexa/group/create
    client = await hass_ws_client(hass)
    await client.send_json(
        {"id": 10, "type": f"{DOMAIN}/group/create", "name": "  Famillé  "}
    )
    res = await client.receive_json()
    assert res["success"] is False
    assert res["error"]["code"] == "already_exists"
    assert "existe déjà" in res["error"]["message"]
    assert "Supprimez-le" in res["error"]["message"]

    # 4. WS groupexa/group/rename vers un nom déjà pris
    await client.send_json(
        {
            "id": 11,
            "type": f"{DOMAIN}/group/rename",
            "entry_id": other.entry_id,
            "name": "famille",
        }
    )
    res = await client.receive_json()
    assert res["success"] is False
    assert res["error"]["code"] == "already_exists"
    assert "Supprimez-le" in res["error"]["message"]

    # 5. Après suppression, la recréation est autorisée.
    await client.send_json(
        {"id": 12, "type": f"{DOMAIN}/group/delete", "entry_id": entry.entry_id}
    )
    assert (await client.receive_json())["success"] is True

    await client.send_json(
        {"id": 13, "type": f"{DOMAIN}/group/create", "name": "Famille"}
    )
    assert (await client.receive_json())["success"] is True


async def test_ws_sidebar_update_refused_for_non_admin(
    hass: HomeAssistant, lovelace_storage, hass_ws_client, hass_read_only_access_token
) -> None:
    """Un non-admin ne peut pas modifier les options sidebar via WS."""
    await setup_lovelace(hass)
    entry = await _add_group(hass, "Famille")

    client = await hass_ws_client(hass, hass_read_only_access_token)
    await client.send_json(
        {
            "id": 1,
            "type": f"{DOMAIN}/group/update",
            "entry_id": entry.entry_id,
            "sidebar_managed": True,
            "sidebar_panels": ["lovelace"],
        }
    )
    res = await client.receive_json()
    assert res["success"] is False
    assert res["error"]["code"] == "unauthorized"


async def test_ingress_addon_panels_hidden_when_unchecked(
    hass: HomeAssistant, lovelace_storage, hass_ws_client
) -> None:
    """Les add-ons Ingress décochés sont masqués, y compris s'ils arrivent plus tard."""
    await setup_lovelace(hass)
    hass.data[DATA_PANELS] = {}
    async_register_built_in_panel(
        hass,
        "lovelace",
        sidebar_title="lovelace",
        sidebar_icon="mdi:view-dashboard",
        frontend_url_path="lovelace",
        update=True,
    )

    addons = {
        "zigbee2mqtt": "Z2M Grange",
        "zigbee2mqtt_edge": "Z2M Maison",
        "ccab4aaf_frigate-proxy": "Frigate",
        "d5369777_music_assistant": "Music Assistant",
    }

    def register_addon(path: str, title: str, admin: bool = False) -> None:
        # Même enregistrement que homeassistant.components.hassio.addon_panel.
        async_register_built_in_panel(
            hass,
            "app",
            frontend_url_path=path,
            sidebar_title=title,
            sidebar_icon="mdi:puzzle",
            require_admin=admin,
            config={"addon": path},
            update=True,
        )

    for path, title in addons.items():
        if path != "d5369777_music_assistant":
            register_addon(path, title)
    register_addon("admin_addon", "Admin addon", admin=True)
    async_register_built_in_panel(
        hass,
        "app",
        frontend_url_path="hassio/system",
        sidebar_title="Supervisor",
        sidebar_icon="mdi:home-assistant",
        require_admin=False,
        update=True,
    )

    admin = await hass.auth.async_create_user("Owner", group_ids=["system-admin"])
    member = await hass.auth.async_create_user("Alice", group_ids=["system-users"])
    group = await _add_group(hass, "Famille", users=[member.id, admin.id])
    store = await async_user_store(hass, member.id)
    assert FRONTEND_SIDEBAR_KEY not in store.data

    client = await hass_ws_client(hass)
    await client.send_json(
        {
            "id": 1,
            "type": f"{DOMAIN}/group/update",
            "entry_id": group.entry_id,
            "sidebar_managed": True,
            "sidebar_panels": ["lovelace", "zigbee2mqtt"],
        }
    )
    resp = await client.receive_json()
    assert resp["success"], resp
    await hass.async_block_till_done()

    listed = {p["url_path"]: p for p in resp["result"]["state"]["sidebar_panels"]}
    for path in ("zigbee2mqtt", "zigbee2mqtt_edge", "ccab4aaf_frigate-proxy"):
        assert listed[path]["require_admin"] is False
    assert listed["hassio/system"]["require_admin"] is True
    assert listed["admin_addon"]["require_admin"] is True

    assert store.data[FRONTEND_SIDEBAR_KEY]["hiddenPanels"] == [
        "ccab4aaf_frigate-proxy",
        "zigbee2mqtt_edge",
    ]

    # Un add-on qui apparaît après le démarrage est masqué automatiquement.
    register_addon("d5369777_music_assistant", addons["d5369777_music_assistant"])
    await asyncio.sleep(0.05)
    await hass.async_block_till_done()
    assert store.data[FRONTEND_SIDEBAR_KEY]["hiddenPanels"] == [
        "ccab4aaf_frigate-proxy",
        "d5369777_music_assistant",
        "zigbee2mqtt_edge",
    ]

    # Tous décochés puis resynchronisation manuelle.
    await client.send_json(
        {
            "id": 2,
            "type": f"{DOMAIN}/group/update",
            "entry_id": group.entry_id,
            "sidebar_managed": True,
            "sidebar_panels": [],
        }
    )
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    await hass.data[DOMAIN].async_sync()
    assert store.data[FRONTEND_SIDEBAR_KEY]["hiddenPanels"] == sorted(
        [*addons, "lovelace"]
    )

    admin_store = await async_user_store(hass, admin.id)
    assert FRONTEND_SIDEBAR_KEY not in admin_store.data

    await client.send_json(
        {
            "id": 3,
            "type": f"{DOMAIN}/group/update",
            "entry_id": group.entry_id,
            "sidebar_managed": False,
        }
    )
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    assert store.data.get(FRONTEND_SIDEBAR_KEY) is None
