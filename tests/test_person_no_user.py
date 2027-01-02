"""Réparations : personnes sans compte utilisateur."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.groupexa.const import (
    CONF_DEFAULT_PANEL,
    CONF_DEFAULT_PANEL_MANAGED,
    CONF_ITEMS,
    CONF_PERSONS,
    CONF_SIDEBAR_MANAGED,
    CONF_SIDEBAR_PANELS,
    CONF_USERS,
    CONF_VIEWS,
    DOMAIN,
)
from custom_components.groupexa.repairs import _short_hash, async_sync_repairs

from .conftest import setup_lovelace


async def _setup(hass: HomeAssistant, settings: dict[str, Any]) -> MockConfigEntry:
    await setup_lovelace(hass)
    hass.states.async_set("person.koleos", "home", {"friendly_name": "Koleos"})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Véhicule",
        data={"name": "Véhicule"},
        options={CONF_USERS: [], CONF_PERSONS: ["person.koleos"], **settings},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _issue_id(entry: MockConfigEntry) -> str:
    return f"person_no_user_{entry.entry_id}_{_short_hash('person.koleos')}"


async def test_presence_only_group_has_no_person_issue_and_removes_existing(
    hass: HomeAssistant, lovelace_storage: dict[str, Any]
) -> None:
    """Un groupe de présence seule ne signale pas une personne sans compte."""
    entry = await _setup(
        hass,
        {
            CONF_VIEWS: [],
            CONF_ITEMS: [],
            CONF_SIDEBAR_MANAGED: False,
            # Des valeurs résiduelles ne comptent pas si la gestion est désactivée.
            CONF_SIDEBAR_PANELS: ["lovelace"],
            CONF_DEFAULT_PANEL_MANAGED: False,
            CONF_DEFAULT_PANEL: "lovelace",
        },
    )
    registry = ir.async_get(hass)
    iid = _issue_id(entry)
    assert registry.async_get_issue(DOMAIN, iid) is None

    # Alerte créée par une version précédente de Groupexa.
    ir.async_create_issue(
        hass,
        DOMAIN,
        iid,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="person_no_user",
        translation_placeholders={"group": entry.title, "person": "person.koleos"},
    )
    assert registry.async_get_issue(DOMAIN, iid) is not None

    await hass.data[DOMAIN].async_sync()
    assert registry.async_get_issue(DOMAIN, iid) is None

    sensors = [
        state
        for state in hass.states.async_all("sensor")
        if "person.koleos" in str(state.attributes)
    ]
    assert any(state.state == "1" for state in sensors)


@pytest.mark.parametrize(
    "settings",
    [
        pytest.param({CONF_VIEWS: ["lovelace|accueil"]}, id="views"),
        pytest.param({CONF_ITEMS: ["lovelace|accueil|c:0"]}, id="items"),
        pytest.param(
            {CONF_SIDEBAR_MANAGED: True, CONF_SIDEBAR_PANELS: ["lovelace"]},
            id="sidebar",
        ),
        pytest.param(
            {CONF_DEFAULT_PANEL_MANAGED: True, CONF_DEFAULT_PANEL: "lovelace"},
            id="default-panel",
        ),
    ],
)
async def test_account_related_group_creates_and_removes_person_issue(
    hass: HomeAssistant, lovelace_storage: dict[str, Any], settings: dict[str, Any]
) -> None:
    """L'alerte existe seulement tant que le groupe gère des réglages liés aux comptes."""
    entry = await _setup(hass, settings)
    registry = ir.async_get(hass)
    iid = _issue_id(entry)
    issue = registry.async_get_issue(DOMAIN, iid)
    assert issue is not None
    assert issue.translation_key == "person_no_user"

    hass.config_entries.async_update_entry(
        entry,
        options={
            CONF_USERS: [],
            CONF_PERSONS: ["person.koleos"],
            CONF_VIEWS: [],
            CONF_ITEMS: [],
            CONF_SIDEBAR_MANAGED: False,
            CONF_DEFAULT_PANEL_MANAGED: False,
        },
    )
    await hass.async_block_till_done()
    await async_sync_repairs(hass, hass.data[DOMAIN], {})
    assert registry.async_get_issue(DOMAIN, iid) is None


async def test_person_issue_uses_options_overriding_data(
    hass: HomeAssistant, lovelace_storage: dict[str, Any]
) -> None:
    """Des options qui retirent les vues stockées dans data suppriment l'alerte."""
    await setup_lovelace(hass)
    hass.states.async_set("person.koleos", "home", {"friendly_name": "Koleos"})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Véhicule",
        data={
            "name": "Véhicule",
            CONF_PERSONS: ["person.koleos"],
            CONF_VIEWS: ["lovelace|accueil"],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    registry = ir.async_get(hass)
    iid = _issue_id(entry)
    assert registry.async_get_issue(DOMAIN, iid) is not None

    hass.config_entries.async_update_entry(entry, options={CONF_VIEWS: []})
    await hass.async_block_till_done()
    await hass.data[DOMAIN].async_sync()
    assert registry.async_get_issue(DOMAIN, iid) is None
