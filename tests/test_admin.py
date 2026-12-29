"""Tests des droits : seuls les administrateurs peuvent modifier."""

from __future__ import annotations

import pytest
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import Unauthorized
from pytest_homeassistant_custom_component.common import MockConfigEntry, MockUser

from custom_components.groupexa.const import DOMAIN

from .conftest import setup_lovelace, views_of


async def _setup_group(hass: HomeAssistant) -> MockConfigEntry:
    await setup_lovelace(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Famille",
        unique_id="famille",
        data={
            "name": "Famille",
            "users": ["u-xavier"],
            "persons": [],
            "views": ["lovelace|jardin"],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


CALLS = [
    ("sync", {}),
    ("add_member", {"group": "Famille", "member": "u-nouveau"}),
    ("remove_member", {"group": "Famille", "member": "u-xavier"}),
]


@pytest.mark.parametrize(("service", "data"), CALLS)
async def test_non_admin_is_refused(
    hass: HomeAssistant,
    lovelace_storage,
    hass_read_only_user: MockUser,
    service: str,
    data: dict,
) -> None:
    """Un utilisateur non admin ne peut appeler aucun service de modification."""
    entry = await _setup_group(hass)
    before = views_of(lovelace_storage)[1].get("visible")

    with pytest.raises(Unauthorized):
        await hass.services.async_call(
            DOMAIN,
            service,
            data,
            blocking=True,
            context=Context(user_id=hass_read_only_user.id),
        )
    await hass.async_block_till_done()

    assert entry.options == {}
    assert views_of(lovelace_storage)[1].get("visible") == before


@pytest.mark.parametrize(("service", "data"), CALLS)
async def test_admin_is_accepted(
    hass: HomeAssistant,
    lovelace_storage,
    hass_admin_user: MockUser,
    service: str,
    data: dict,
) -> None:
    """Un administrateur peut appeler les services."""
    entry = await _setup_group(hass)
    await hass.services.async_call(
        DOMAIN,
        service,
        data,
        blocking=True,
        context=Context(user_id=hass_admin_user.id),
    )
    await hass.async_block_till_done()
    if service == "add_member":
        assert "u-nouveau" in entry.options["users"]
    elif service == "remove_member":
        assert entry.options["users"] == []
        assert "visible" in views_of(lovelace_storage)[1]
        # Règle ferme : un administrateur actif voit toujours la vue.
        assert views_of(lovelace_storage)[1]["visible"] == [
            {"user": hass_admin_user.id}
        ]


async def test_internal_call_without_user_is_accepted(
    hass: HomeAssistant, lovelace_storage
) -> None:
    """Un appel interne (sans utilisateur) est accepté."""
    entry = await _setup_group(hass)
    await hass.services.async_call(
        DOMAIN,
        "add_member",
        {"group": "Famille", "member": "u-auto"},
        blocking=True,
        context=Context(),
    )
    await hass.async_block_till_done()
    assert "u-auto" in entry.options["users"]


async def test_config_flow_http_is_admin_only(
    hass: HomeAssistant,
    lovelace_storage,
    hass_client,
    hass_read_only_access_token: str,
) -> None:
    """L'API HTTP du config flow (création de groupe) refuse les non-admins."""
    await setup_lovelace(hass)
    from homeassistant.setup import async_setup_component

    assert await async_setup_component(hass, "config", {})
    assert await async_setup_component(hass, DOMAIN, {})
    client = await hass_client(hass_read_only_access_token)
    resp = await client.post(
        "/api/config/config_entries/flow",
        json={"handler": DOMAIN, "show_advanced_options": False},
    )
    assert resp.status == 401

    admin_client = await hass_client()
    resp = await admin_client.post(
        "/api/config/config_entries/flow",
        json={"handler": DOMAIN, "show_advanced_options": False},
    )
    assert resp.status == 200
    assert (await resp.json())["step_id"] == "user"


async def test_options_flow_http_is_admin_only(
    hass: HomeAssistant,
    lovelace_storage,
    hass_client,
    hass_read_only_access_token: str,
) -> None:
    """L'API HTTP de l'options flow (modification de groupe) refuse les non-admins."""
    from homeassistant.setup import async_setup_component

    assert await async_setup_component(hass, "config", {})
    entry = await _setup_group(hass)
    client = await hass_client(hass_read_only_access_token)
    resp = await client.post(
        "/api/config/config_entries/options/flow",
        json={"handler": entry.entry_id, "show_advanced_options": False},
    )
    assert resp.status == 401

    admin_client = await hass_client()
    resp = await admin_client.post(
        "/api/config/config_entries/options/flow",
        json={"handler": entry.entry_id, "show_advanced_options": False},
    )
    assert resp.status == 200
