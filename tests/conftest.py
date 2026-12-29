"""Fixtures communes."""

from __future__ import annotations

from typing import Any

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

DEFAULT_CONFIG: dict[str, Any] = {
    "title": "Maison",
    "views": [
        {"title": "Accueil", "path": "accueil", "cards": []},
        {"title": "Jardin", "path": "jardin", "cards": []},
        {
            "title": "Privé",
            "path": "prive",
            "visible": [{"user": "quelquun"}],
            "cards": [],
        },
        {"title": "Sans chemin", "cards": []},
    ],
}

AUTRE_CONFIG: dict[str, Any] = {
    "views": [
        {"title": "Caméras", "path": "cameras", "cards": []},
    ],
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Active custom_components/ pour tous les tests."""
    yield


@pytest.fixture(autouse=True)
def fake_frontend_deps(hass: HomeAssistant):
    """Marque frontend et panel_custom comme chargés (hass_frontend absent en test)."""
    hass.config.components.update({"frontend", "panel_custom"})
    yield


@pytest.fixture
def lovelace_storage(hass_storage: dict[str, Any]) -> dict[str, Any]:
    """Prépare un dashboard par défaut et un dashboard « autre » en mode storage."""
    hass_storage["lovelace"] = {
        "version": 1,
        "key": "lovelace",
        "data": {"config": DEFAULT_CONFIG},
    }
    hass_storage["lovelace_dashboards"] = {
        "version": 1,
        "key": "lovelace_dashboards",
        "data": {
            "items": [
                {
                    "id": "autre",
                    "url_path": "autre-dashboard",
                    "title": "Autre",
                    "icon": "mdi:view-dashboard",
                    "show_in_sidebar": True,
                    "require_admin": False,
                    "mode": "storage",
                }
            ]
        },
    }
    hass_storage["lovelace.autre"] = {
        "version": 1,
        "key": "lovelace.autre",
        "data": {"config": AUTRE_CONFIG},
    }
    return hass_storage


async def setup_lovelace(hass: HomeAssistant) -> None:
    """Démarre Lovelace."""
    assert await async_setup_component(hass, "lovelace", {})


def views_of(
    storage: dict[str, Any], key: str = "lovelace.lovelace"
) -> list[dict[str, Any]]:
    """Retourne les vues stockées d'un dashboard (défaut : lovelace.lovelace)."""
    return storage[key]["data"]["config"]["views"]
