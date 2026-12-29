"""Tests des 5 fonctionnalités de Groupexa 0.3.0."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch
from zoneinfo import ZoneInfo

import pytest
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.groupexa.const import (
    CONF_COLOR,
    CONF_ICON,
    CONF_ITEMS,
    CONF_PERSONS,
    CONF_SCHEDULE,
    CONF_SIDEBAR_MANAGED,
    CONF_SIDEBAR_PANELS,
    CONF_USERS,
    CONF_VIEWS,
    DOMAIN,
)
from custom_components.groupexa.frontend import async_register_card_resource
from custom_components.groupexa.schedule import (
    is_schedule_active,
    next_schedule_change,
)

from .conftest import setup_lovelace, views_of

SECTIONS_CONFIG: dict[str, Any] = {
    "title": "Maison Sections",
    "views": [
        {
            "title": "Salon",
            "path": "salon",
            "sections": [
                {
                    "title": "Éclairage",
                    "cards": [
                        {"type": "entities", "title": "Lampes"},
                        {
                            "type": "button",
                            "name": "Alarme",
                            "visibility": [
                                {
                                    "condition": "state",
                                    "entity": "input_boolean.mode_nuit",
                                    "state": "on",
                                }
                            ],
                        },
                    ],
                },
                {
                    "title": "Chauffage",
                    "visibility": [{"condition": "user", "users": ["manual_uid"]}],
                    "cards": [{"type": "thermostat", "entity": "climate.salon"}],
                },
            ],
            "cards": [
                {"type": "markdown", "title": "Note directe", "content": "Hello"}
            ],
        },
        {"title": "Jardin", "path": "jardin", "cards": []},
    ],
}


@pytest.fixture
def lovelace_sections_storage(hass_storage: dict[str, Any]) -> dict[str, Any]:
    """Dashboard storage avec sections, cartes et conditions manuelles."""
    hass_storage["lovelace"] = {
        "version": 1,
        "key": "lovelace",
        "data": {"config": SECTIONS_CONFIG},
    }
    return hass_storage


# ---------------------------------------------------------------------------
# 1. Carte Lovelace & enregistrement ressource
# ---------------------------------------------------------------------------


def test_card_asset_exists_and_is_readonly() -> None:
    """La carte groupexa-card.js existe, s'enregistre et n'appelle pas les WS admin."""
    card_path = (
        Path(__file__).resolve().parents[1]
        / "custom_components"
        / "groupexa"
        / "frontend"
        / "groupexa-card.js"
    )
    text = card_path.read_text(encoding="utf-8")
    assert 'customElements.define("groupexa-card"' in text
    assert 'customElements.define("groupexa-card-editor"' in text
    assert "window.customCards" in text
    assert "getConfigElement" in text
    assert "groupexa/state" not in text
    assert "groupexa/group/" not in text


async def test_register_card_resource_storage_mode(hass: HomeAssistant) -> None:
    """En mode storage, la carte est enregistrée dans lovelace.resources."""
    hass.http = MagicMock(async_register_static_paths=AsyncMock())
    resources = MagicMock()
    resources.loaded = True
    resources.async_items = MagicMock(return_value=[])
    resources.async_create_item = AsyncMock()
    resources.async_update_item = AsyncMock()

    ll_data = MagicMock()
    ll_data.resources = resources
    hass.data[LOVELACE_DATA] = ll_data

    mode = await async_register_card_resource(hass)
    assert mode == "lovelace_resources"
    resources.async_create_item.assert_awaited_once()
    payload = resources.async_create_item.call_args[0][0]
    assert payload["res_type"] == "module"
    assert "/groupexa_static/groupexa-card.js?v=" in payload["url"]


async def test_register_card_resource_fallback_extra_js(hass: HomeAssistant) -> None:
    """Sans lovelace.resources en mode storage, repli sur add_extra_js_url."""
    hass.http = MagicMock(async_register_static_paths=AsyncMock())
    hass.data.pop(LOVELACE_DATA, None)
    with patch(
        "custom_components.groupexa.frontend.frontend.add_extra_js_url"
    ) as mock_extra:
        mode = await async_register_card_resource(hass)
    assert mode == "extra_js_url"
    mock_extra.assert_called_once()
    assert "/groupexa_static/groupexa-card.js?v=" in mock_extra.call_args[0][1]


# ---------------------------------------------------------------------------
# 2. Cartes et sections masquées par groupe
# ---------------------------------------------------------------------------


async def test_cards_and_sections_visibility_and_restore(
    hass: HomeAssistant, lovelace_sections_storage: dict[str, Any]
) -> None:
    """Groupexa pose visibility user (+ admins), préserve les conditions manuelles et restaure."""
    admin = await hass.auth.async_create_user("Admin", group_ids=["system-admin"])
    jardinier = await hass.auth.async_create_user(
        "Jardinier", group_ids=["system-users"]
    )
    await setup_lovelace(hass)

    sec_key = "lovelace|salon|s:0"
    card_manual_key = "lovelace|salon|s:0|c:1"
    sec_manual_user_key = "lovelace|salon|s:1"
    direct_card_key = "lovelace|salon|c:0"

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Jardiniers",
        data={"name": "Jardiniers"},
        options={
            CONF_USERS: [jardinier.id],
            CONF_PERSONS: [],
            CONF_VIEWS: [],
            CONF_ITEMS: [
                sec_key,
                card_manual_key,
                sec_manual_user_key,
                direct_card_key,
            ],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    views = views_of(lovelace_sections_storage)
    salon = views[0]
    expected_users = sorted({admin.id, jardinier.id})

    # Section 0 : condition user posée avec jardinier + admin
    assert salon["sections"][0]["visibility"] == [
        {"condition": "user", "users": expected_users}
    ]
    # Carte 1 de la section 0 : condition manuelle state PRÉSERVÉE + condition user ajoutée
    card1_vis = salon["sections"][0]["cards"][1]["visibility"]
    assert {
        "condition": "state",
        "entity": "input_boolean.mode_nuit",
        "state": "on",
    } in card1_vis
    assert {"condition": "user", "users": expected_users} in card1_vis

    # Section 1 : condition user manuelle PRÉSERVÉE + condition Groupexa ajoutée
    sec1_vis = salon["sections"][1]["visibility"]
    assert {"condition": "user", "users": ["manual_uid"]} in sec1_vis
    assert {"condition": "user", "users": expected_users} in sec1_vis

    # Carte directe 0 : condition user posée
    assert salon["cards"][0]["visibility"] == [
        {"condition": "user", "users": expected_users}
    ]

    # Délier tous les items → restauration propre (conditions manuelles intactes !)
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, CONF_ITEMS: []},
    )
    await hass.async_block_till_done()

    views_after = views_of(lovelace_sections_storage)
    salon_after = views_after[0]
    assert "visibility" not in salon_after["sections"][0]
    assert salon_after["sections"][0]["cards"][1]["visibility"] == [
        {"condition": "state", "entity": "input_boolean.mode_nuit", "state": "on"}
    ]
    assert salon_after["sections"][1]["visibility"] == [
        {"condition": "user", "users": ["manual_uid"]}
    ]
    assert "visibility" not in salon_after["cards"][0]


# ---------------------------------------------------------------------------
# 3. Couleur, icône et photos (entity_picture)
# ---------------------------------------------------------------------------


async def test_color_icon_entity_picture_and_options_flow(
    hass: HomeAssistant, lovelace_storage: dict[str, Any]
) -> None:
    """Couleur, icône et entity_picture remontent sur le capteur et l'options flow."""
    await setup_lovelace(hass)
    hass.states.async_set(
        "person.alice",
        "home",
        {
            "friendly_name": "Alice",
            "entity_picture": "/api/image/serve/alice/512x512",
        },
    )

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Famille",
        data={"name": "Famille"},
        options={
            CONF_USERS: [],
            CONF_PERSONS: ["person.alice"],
            CONF_VIEWS: [],
            CONF_ITEMS: ["lovelace|accueil|c:0"],
            CONF_COLOR: "#4caf50",
            CONF_ICON: "mdi:home-heart",
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    sensor_states = [
        s
        for s in hass.states.async_all("sensor")
        if s.attributes.get("group") == "Famille"
    ]
    assert len(sensor_states) == 1
    st = sensor_states[0]
    assert st.attributes["color"] == "#4caf50"
    assert st.attributes["icon"] == "mdi:home-heart"
    assert st.attributes["active"] is True
    assert (
        st.attributes["members_detail"][0]["entity_picture"]
        == "/api/image/serve/alice/512x512"
    )

    # OptionsFlow modifie icône et couleur tout en préservant CONF_ITEMS
    init_res = await hass.config_entries.options.async_init(entry.entry_id)
    save_res = await hass.config_entries.options.async_configure(
        init_res["flow_id"],
        user_input={
            CONF_USERS: [],
            CONF_PERSONS: ["person.alice"],
            CONF_VIEWS: [],
            CONF_ICON: "mdi:flower",
            CONF_COLOR: "#e91e63",
        },
    )
    assert save_res["type"] == "create_entry"
    assert entry.options[CONF_ICON] == "mdi:flower"
    assert entry.options[CONF_COLOR] == "#e91e63"
    assert entry.options[CONF_ITEMS] == ["lovelace|accueil|c:0"]


# ---------------------------------------------------------------------------
# 4. Aperçu « en tant que » (WS groupexa/preview)
# ---------------------------------------------------------------------------


async def test_preview_ws_admin_non_admin_and_auth(
    hass: HomeAssistant,
    lovelace_sections_storage: dict[str, Any],
    hass_ws_client,
    hass_admin_user,
    hass_read_only_user,
) -> None:
    """groupexa/preview est admin-only, un admin voit tout, un membre voit son périmètre."""
    member = await hass.auth.async_create_user("Membre", group_ids=["system-users"])
    await setup_lovelace(hass)

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Invités",
        data={"name": "Invités"},
        options={
            CONF_USERS: [member.id],
            CONF_PERSONS: [],
            CONF_VIEWS: ["lovelace|jardin"],
            CONF_ITEMS: ["lovelace|salon|s:0"],
            CONF_SIDEBAR_MANAGED: True,
            CONF_SIDEBAR_PANELS: ["lovelace"],
            CONF_COLOR: "#ff9800",
            CONF_ICON: "mdi:key-variant",
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    other = MockConfigEntry(
        domain=DOMAIN,
        title="Famille",
        data={"name": "Famille"},
        options={
            CONF_USERS: [],
            CONF_PERSONS: [],
            CONF_VIEWS: [],
            CONF_ITEMS: ["lovelace|salon|s:1"],
        },
    )
    other.add_to_hass(hass)
    assert await hass.config_entries.async_setup(other.entry_id)
    await hass.async_block_till_done()

    # Non-admin refusé
    rt = await hass.auth.async_create_refresh_token(
        hass_read_only_user, client_id="https://example.com/"
    )
    token = hass.auth.async_create_access_token(rt)
    non_admin_ws = await hass_ws_client(hass, access_token=token)
    await non_admin_ws.send_json(
        {"id": 1, "type": "groupexa/preview", "user_id": member.id}
    )
    resp_denied = await non_admin_ws.receive_json()
    assert resp_denied["success"] is False
    assert resp_denied["error"]["code"] == "unauthorized"

    # Admin sur lui-même → voit tout
    admin_ws = await hass_ws_client(hass)
    await admin_ws.send_json(
        {"id": 2, "type": "groupexa/preview", "user_id": hass_admin_user.id}
    )
    resp_admin = await admin_ws.receive_json()
    assert resp_admin["success"] is True
    assert resp_admin["result"]["is_admin"] is True
    for d in resp_admin["result"]["dashboards"]:
        for v in d["views"]:
            assert v["visible"] is True

    # Admin prévisualisant le membre → voit Jardin + section 0, pas section 1
    await admin_ws.send_json(
        {"id": 3, "type": "groupexa/preview", "user_id": member.id}
    )
    resp_member = await admin_ws.receive_json()
    assert resp_member["success"] is True
    res = resp_member["result"]
    assert res["is_admin"] is False
    assert res["groups"][0]["name"] == "Invités"
    assert res["groups"][0]["active"] is True
    views_map = {v["ref"]: v for v in res["dashboards"][0]["views"]}
    assert views_map["jardin"]["visible"] is True
    assert views_map["salon"]["sections"][0]["visible"] is True
    assert views_map["salon"]["sections"][1]["visible"] is False

    # Utilisateur inexistant → user_not_found
    await admin_ws.send_json(
        {"id": 4, "type": "groupexa/preview", "user_id": "unknown-id"}
    )
    resp_404 = await admin_ws.receive_json()
    assert resp_404["success"] is False
    assert resp_404["error"]["code"] == "not_found"


# ---------------------------------------------------------------------------
# 5. Horaires, accès temporaires & binary_sensor (avec freezer)
# ---------------------------------------------------------------------------


def test_schedule_helpers_windows_and_dates() -> None:
    """Tests unitaires des plages récurrentes et dates en fuseau Europe/Paris."""
    tz = ZoneInfo("Europe/Paris")
    sched = {
        "enabled": True,
        "start_date": "2026-05-01",
        "end_date": "2026-05-31",
        "windows": [{"days": [1], "start": "09:00", "end": "12:00"}],  # Mardi
    }
    # Mardi 5 mai 2026 à 10:30 → actif
    t_in = datetime(2026, 5, 5, 10, 30, tzinfo=tz)
    assert is_schedule_active(sched, t_in) is True
    assert next_schedule_change(sched, t_in) == datetime(2026, 5, 5, 12, 0, tzinfo=tz)

    # Mardi 5 mai 2026 à 12:00 → inactif (fin exclusive)
    t_end = datetime(2026, 5, 5, 12, 0, tzinfo=tz)
    assert is_schedule_active(sched, t_end) is False

    # Hors période datée (juin) → inactif
    t_out = datetime(2026, 6, 2, 10, 0, tzinfo=tz)
    assert is_schedule_active(sched, t_out) is False


async def test_schedule_binary_sensor_and_visibility_union(
    hass: HomeAssistant, lovelace_storage: dict[str, Any], freezer
) -> None:
    """Un groupe hors horaire perd ses vues propres, garde l'union des groupes actifs, admins intacts."""
    await hass.config.async_set_time_zone("Europe/Paris")
    tz = ZoneInfo("Europe/Paris")
    # Mardi 5 mai 2026 à 10:00 (Europe/Paris) → dans la plage 09:00-12:00
    freezer.move_to(datetime(2026, 5, 5, 10, 0, tzinfo=tz))

    admin = await hass.auth.async_create_user("Admin", group_ids=["system-admin"])
    jardinier = await hass.auth.async_create_user(
        "Jardinier", group_ids=["system-users"]
    )
    await setup_lovelace(hass)

    sched = {
        "enabled": True,
        "start_date": None,
        "end_date": None,
        "windows": [{"days": [1], "start": "09:00", "end": "12:00"}],
    }
    entry_jardinier = MockConfigEntry(
        domain=DOMAIN,
        title="Jardinier",
        data={"name": "Jardinier"},
        options={
            CONF_USERS: [jardinier.id],
            CONF_PERSONS: [],
            CONF_VIEWS: ["lovelace|jardin"],
            CONF_SCHEDULE: sched,
        },
    )
    entry_permanents = MockConfigEntry(
        domain=DOMAIN,
        title="Accueil",
        data={"name": "Accueil"},
        options={
            CONF_USERS: [jardinier.id],
            CONF_PERSONS: [],
            CONF_VIEWS: ["lovelace|accueil"],
        },
    )
    entry_jardinier.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry_jardinier.entry_id)
    entry_permanents.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry_permanents.entry_id)
    await hass.async_block_till_done()

    # Pendant la plage : binary_sensor ON, jardinier voit Jardin ET Accueil
    bs_list = [
        s
        for s in hass.states.async_all("binary_sensor")
        if s.attributes.get("group") == "Jardinier"
    ]
    assert len(bs_list) == 1
    assert bs_list[0].state == "on"

    views_in = views_of(lovelace_storage)
    jardin_uids_in = {u["user"] for u in views_in[1]["visible"]}
    assert jardinier.id in jardin_uids_in
    assert admin.id in jardin_uids_in

    # Après la plage (13:00) : recalcul automatique → binary_sensor OFF, Jardin retiré au jardinier, Accueil conservé, admin toujours présent !
    freezer.move_to(datetime(2026, 5, 5, 13, 0, tzinfo=tz))
    manager = hass.data[DOMAIN]
    await manager.async_sync()
    await hass.async_block_till_done()

    bs_after = hass.states.get(bs_list[0].entity_id)
    assert bs_after is not None
    assert bs_after.state == "off"

    views_out = views_of(lovelace_storage)
    # Accueil toujours visible par jardinier (groupe permanent actif)
    accueil_uids = {u["user"] for u in views_out[0]["visible"]}
    assert jardinier.id in accueil_uids
    assert admin.id in accueil_uids
    # Jardin reste géré par Groupexa mais hors horaire : jardinier n'y a plus accès, admin toujours présent !
    jardin_uids_out = {u["user"] for u in views_out[1]["visible"]}
    assert jardinier.id not in jardin_uids_out
    assert admin.id in jardin_uids_out

    # Déchargement propre : zéro fuite de minuteurs
    assert await hass.config_entries.async_unload(entry_jardinier.entry_id)
    assert await hass.config_entries.async_unload(entry_permanents.entry_id)
    for auto in hass.config_entries.async_entries("groupexa"):
        if auto.data.get("admin_group"):
            assert await hass.config_entries.async_unload(auto.entry_id)
    await hass.async_block_till_done()
    assert manager._unsub_schedule is None
