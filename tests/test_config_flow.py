"""Tests du config flow et de l'options flow."""

from __future__ import annotations

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.groupexa.const import DOMAIN

from .conftest import setup_lovelace


async def test_user_flow_creates_group(hass: HomeAssistant, lovelace_storage) -> None:
    """Créer un groupe via le config flow."""
    await setup_lovelace(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Famille", "users": [], "persons": ["person.xavier"]},
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Famille"
    assert result["data"]["persons"] == ["person.xavier"]
    assert result["result"].unique_id == "famille"


async def test_duplicate_group_aborts(hass: HomeAssistant, lovelace_storage) -> None:
    """Deux groupes ne peuvent pas porter le même nom."""
    await setup_lovelace(hass)
    MockConfigEntry(
        domain=DOMAIN, title="Famille", unique_id="famille", data={"name": "Famille"}
    ).add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"name": "famille"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_options_flow_members_and_views(
    hass: HomeAssistant, lovelace_storage, hass_admin_user
) -> None:
    """Modifier membres et vues liées via les options."""
    await setup_lovelace(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Jardinier",
        unique_id="jardinier",
        data={"name": "Jardinier", "users": [], "persons": [], "views": []},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"

    # Le sélecteur de vues propose les vues des dashboards storage.
    schema = result["data_schema"].schema
    views_selector = next(v for k, v in schema.items() if str(k) == "views")
    values = {opt["value"] for opt in views_selector.config["options"]}
    assert "lovelace|jardin" in values
    assert "autre-dashboard|cameras" in values

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "users": [hass_admin_user.id],
            "persons": ["person.paul"],
            "views": ["lovelace|jardin"],
        },
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["views"] == ["lovelace|jardin"]
    assert entry.options["persons"] == ["person.paul"]
    assert entry.options["users"] == [hass_admin_user.id]
