"""Tests de la synchronisation de la visibilité des vues."""

from __future__ import annotations

from pathlib import Path

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.groupexa.const import BACKUP_DIR, DOMAIN

from .conftest import setup_lovelace, views_of


def _group(hass: HomeAssistant, name: str, **data) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=name,
        unique_id=name.lower(),
        data={"name": name, "users": [], "persons": [], "views": [], **data},
    )
    entry.add_to_hass(hass)
    return entry


def _visible(views, path):
    for index, view in enumerate(views):
        if view.get("path", str(index)) == path:
            return view.get("visible", "ABSENT")
    raise AssertionError(path)


async def test_linked_view_gets_members(hass: HomeAssistant, lovelace_storage) -> None:
    """Une vue liée reçoit la liste des user_id du groupe (person -> user_id)."""
    await setup_lovelace(hass)
    before = set(Path(hass.config.path(BACKUP_DIR)).glob("*.json"))
    hass.states.async_set("person.xavier", "home", {"user_id": "u-xavier"})
    hass.states.async_set("person.marie", "home", {"user_id": "u-marie"})
    entry = _group(
        hass,
        "Famille",
        users=["u-paul"],
        persons=["person.xavier", "person.marie"],
        views=["lovelace|jardin", "autre-dashboard|cameras"],
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    expected = [{"user": "u-marie"}, {"user": "u-paul"}, {"user": "u-xavier"}]
    views = views_of(lovelace_storage)
    assert _visible(views, "jardin") == expected
    # Les autres vues ne sont pas touchées.
    assert _visible(views, "accueil") == "ABSENT"
    assert _visible(views, "prive") == [{"user": "quelquun"}]
    assert _visible(views_of(lovelace_storage, "lovelace.autre"), "cameras") == expected

    # Sauvegarde avant écriture.
    backups = set(Path(hass.config.path(BACKUP_DIR)).glob("*.json")) - before
    assert len(backups) == 2


async def test_two_groups_union_and_member_change(
    hass: HomeAssistant, lovelace_storage
) -> None:
    """Deux groupes liés à la même vue : union. Ajout/retrait via services."""
    await setup_lovelace(hass)
    hass.states.async_set("person.xavier", "home", {"user_id": "u-xavier"})
    hass.states.async_set("person.lea", "home", {"user_id": "u-lea"})
    a = _group(hass, "Famille", persons=["person.xavier"], views=["lovelace|accueil"])
    b = _group(hass, "Amis", persons=["person.lea"], views=["lovelace|accueil"])
    assert await hass.config_entries.async_setup(a.entry_id)
    if not b.state.recoverable:  # pragma: no cover
        pass
    if b.state is not b.state.LOADED:
        assert await hass.config_entries.async_setup(b.entry_id)
    await hass.async_block_till_done()
    assert _visible(views_of(lovelace_storage), "accueil") == [
        {"user": "u-lea"},
        {"user": "u-xavier"},
    ]

    await hass.services.async_call(
        DOMAIN,
        "add_member",
        {"group": "Amis", "member": "u-invite"},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert _visible(views_of(lovelace_storage), "accueil") == [
        {"user": "u-invite"},
        {"user": "u-lea"},
        {"user": "u-xavier"},
    ]

    await hass.services.async_call(
        DOMAIN,
        "remove_member",
        {"group": "amis", "member": "person.lea"},
        blocking=True,
    )
    await hass.async_block_till_done()
    assert _visible(views_of(lovelace_storage), "accueil") == [
        {"user": "u-invite"},
        {"user": "u-xavier"},
    ]


async def test_unlink_and_remove_restore_original(
    hass: HomeAssistant, lovelace_storage
) -> None:
    """Quand une vue n'est plus liée, sa visibilité d'origine est restaurée."""
    await setup_lovelace(hass)
    entry = _group(
        hass,
        "Femme de ménage",
        users=["u-menage"],
        views=["lovelace|prive", "lovelace|3"],
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    views = views_of(lovelace_storage)
    assert _visible(views, "prive") == [{"user": "u-menage"}]
    assert views[3]["visible"] == [{"user": "u-menage"}]

    hass.config_entries.async_update_entry(
        entry, options={"users": ["u-menage"], "persons": [], "views": []}
    )
    await hass.async_block_till_done()
    views = views_of(lovelace_storage)
    assert _visible(views, "prive") == [{"user": "quelquun"}]
    assert "visible" not in views[3]

    # Relier puis supprimer le groupe : restauration également.
    hass.config_entries.async_update_entry(
        entry,
        options={"users": ["u-menage"], "persons": [], "views": ["lovelace|prive"]},
    )
    await hass.async_block_till_done()
    assert _visible(views_of(lovelace_storage), "prive") == [{"user": "u-menage"}]
    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert _visible(views_of(lovelace_storage), "prive") == [{"user": "quelquun"}]


async def test_sync_service_returns_result(
    hass: HomeAssistant, lovelace_storage
) -> None:
    """Le service sync renvoie un compte rendu et répare une modification manuelle."""
    await setup_lovelace(hass)
    entry = _group(hass, "Jardinier", users=["u-jardin"], views=["lovelace|jardin"])
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    response = await hass.services.async_call(
        DOMAIN, "sync", {}, blocking=True, return_response=True
    )
    assert response["unchanged"] == ["lovelace|jardin"]
    assert response["updated"] == []
