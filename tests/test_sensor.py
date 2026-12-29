"""Tests du capteur de membres présents."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.groupexa.const import DOMAIN

from .conftest import setup_lovelace


async def test_sensor_counts_present_members(
    hass: HomeAssistant, lovelace_storage
) -> None:
    """Le capteur compte les membres dont la personne est « home »."""
    await setup_lovelace(hass)
    hass.states.async_set(
        "person.xavier", "home", {"user_id": "u-xavier", "friendly_name": "Xavier"}
    )
    hass.states.async_set(
        "person.marie", "not_home", {"user_id": "u-marie", "friendly_name": "Marie"}
    )
    hass.states.async_set("person.paul", "home", {"friendly_name": "Paul"})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Famille",
        unique_id="famille",
        data={
            "name": "Famille",
            "users": ["u-marie"],
            "persons": ["person.xavier", "person.paul"],
            "views": [],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    all_states = hass.states.async_all("sensor")
    assert any(s.attributes.get("group") == "Admins" for s in all_states)
    states = [s for s in all_states if s.attributes.get("group") != "Admins"]
    assert len(states) == 1
    state = states[0]
    assert state.state == "2"
    assert state.attributes["members"] == ["person.xavier", "person.paul", "u-marie"]
    assert state.attributes["present"] == ["person.xavier", "person.paul"]
    assert state.attributes["member_count"] == 3

    hass.states.async_set(
        "person.marie", "home", {"user_id": "u-marie", "friendly_name": "Marie"}
    )
    await hass.async_block_till_done()
    state = hass.states.get(state.entity_id)
    assert state.state == "3"
    assert "u-marie" in state.attributes["present"]


async def test_sensor_does_not_double_count(
    hass: HomeAssistant, lovelace_storage
) -> None:
    """Un utilisateur et sa personne, tous deux membres, ne comptent qu'une fois."""
    await setup_lovelace(hass)
    hass.states.async_set("person.xavier", "home", {"user_id": "u-xavier"})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Amis",
        unique_id="amis",
        data={"name": "Amis", "users": ["u-xavier"], "persons": ["person.xavier"]},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    state = hass.states.async_all("sensor")[0]
    assert state.state == "1"
    assert state.attributes["member_count"] == 1
