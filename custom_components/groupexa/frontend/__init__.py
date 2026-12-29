"""Enregistrement du panneau latéral Groupexa (réservé aux administrateurs)."""

from __future__ import annotations

import asyncio
import hashlib
import inspect
import logging
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from ..const import (
    DOMAIN,
    PANEL_COMPONENT_NAME,
    PANEL_FILENAME,
    PANEL_ICON,
    PANEL_TITLE,
    PANEL_URL_PATH,
    STATIC_URL_BASE,
    VERSION,
)

_LOGGER = logging.getLogger(__name__)

DATA_STATIC_REGISTERED = f"{DOMAIN}_static_registered"
DATA_PANEL_REGISTERED = f"{DOMAIN}_panel_registered"
DATA_PANEL_LOCK = f"{DOMAIN}_panel_lock"


def _panel_lock(hass: HomeAssistant) -> asyncio.Lock:
    lock = hass.data.get(DATA_PANEL_LOCK)
    if lock is None:
        lock = asyncio.Lock()
        hass.data[DATA_PANEL_LOCK] = lock
    return lock


async def _ensure_static_path(hass: HomeAssistant) -> None:
    """Enregistre le chemin statique du panneau une seule fois."""
    if hass.data.get(DATA_STATIC_REGISTERED) or getattr(hass, "http", None) is None:
        return
    try:
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL_BASE, str(Path(__file__).parent), False)]
        )
    except RuntimeError:
        _LOGGER.debug("Chemin statique déjà enregistré : %s", STATIC_URL_BASE)
    hass.data[DATA_STATIC_REGISTERED] = True


async def _panel_version(hass: HomeAssistant) -> str:
    """Construit un jeton de cache basé sur la version et l'empreinte du JS."""
    path = Path(__file__).parent / PANEL_FILENAME
    try:
        content = await hass.async_add_executor_job(path.read_bytes)
    except OSError:
        return VERSION
    digest = hashlib.sha256(content).hexdigest()[:8]
    return f"{VERSION}-{digest}"


async def async_register_panel(hass: HomeAssistant) -> bool:
    """Enregistre le panneau latéral Groupexa (idempotent, require_admin=True)."""
    if getattr(hass, "http", None) is None:
        return False

    async with _panel_lock(hass):
        if hass.data.get(DATA_PANEL_REGISTERED) or (
            PANEL_URL_PATH in hass.data.get(frontend.DATA_PANELS, {})
        ):
            hass.data[DATA_PANEL_REGISTERED] = True
            return True

        await _ensure_static_path(hass)
        ver = await _panel_version(hass)
        # Les versions récentes de HA ajoutent elles-mêmes les marges iOS,
        # sauf si le panneau déclare les gérer. Rester compatible avec 2026.2.
        extra = {}
        if (
            "handle_safe_area"
            in inspect.signature(panel_custom.async_register_panel).parameters
        ):
            extra["handle_safe_area"] = True
        await panel_custom.async_register_panel(
            hass,
            **extra,
            webcomponent_name=PANEL_COMPONENT_NAME,
            frontend_url_path=PANEL_URL_PATH,
            sidebar_title=PANEL_TITLE,
            sidebar_icon=PANEL_ICON,
            module_url=f"{STATIC_URL_BASE}/{PANEL_FILENAME}?v={ver}",
            require_admin=True,
            embed_iframe=False,
            config={"version": ver},
        )
        hass.data[DATA_PANEL_REGISTERED] = True
        return True


def async_unregister_panel(hass: HomeAssistant) -> None:
    """Retire le panneau latéral Groupexa s'il est enregistré."""
    if not hass.data.get(DATA_PANEL_REGISTERED):
        return
    frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)
    hass.data[DATA_PANEL_REGISTERED] = False
