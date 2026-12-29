"""Enregistrement du panneau latéral Groupexa et de la carte Lovelace."""

from __future__ import annotations

import asyncio
import hashlib
import inspect
import logging
from pathlib import Path
from typing import Any

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.core import HomeAssistant

from ..const import (
    CARD_FILENAME,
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
DATA_CARD_REGISTERED = f"{DOMAIN}_card_registered"
DATA_PANEL_LOCK = f"{DOMAIN}_panel_lock"


def _panel_lock(hass: HomeAssistant) -> asyncio.Lock:
    lock = hass.data.get(DATA_PANEL_LOCK)
    if lock is None:
        lock = asyncio.Lock()
        hass.data[DATA_PANEL_LOCK] = lock
    return lock


async def _ensure_static_path(hass: HomeAssistant) -> None:
    """Enregistre le chemin statique du panneau et de la carte une seule fois."""
    if hass.data.get(DATA_STATIC_REGISTERED) or getattr(hass, "http", None) is None:
        return
    try:
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL_BASE, str(Path(__file__).parent), False)]
        )
    except RuntimeError:
        _LOGGER.debug("Chemin statique déjà enregistré : %s", STATIC_URL_BASE)
    hass.data[DATA_STATIC_REGISTERED] = True


async def _asset_version(hass: HomeAssistant, filename: str) -> str:
    """Construit un jeton de cache basé sur la version et l empreinte du JS."""
    path = Path(__file__).parent / filename
    try:
        content = await hass.async_add_executor_job(path.read_bytes)
    except OSError:
        return VERSION
    digest = hashlib.sha256(content).hexdigest()[:8]
    return f"{VERSION}-{digest}"


async def async_register_card_resource(hass: HomeAssistant) -> str | None:
    """Enregistre la carte custom:groupexa-card comme ressource Lovelace.

    En mode storage, ajoute ou met à jour l entrée dans lovelace.resources.
    En mode YAML (ou si Lovelace n est pas en mode storage), bascule sur
    frontend.add_extra_js_url afin que la carte reste chargée automatiquement.
    """
    if getattr(hass, "http", None) is None:
        return None

    await _ensure_static_path(hass)
    if existing_reg := hass.data.get(DATA_CARD_REGISTERED):
        return str(existing_reg)

    ver = await _asset_version(hass, CARD_FILENAME)
    base_url = f"{STATIC_URL_BASE}/{CARD_FILENAME}"
    url = f"{base_url}?v={ver}"

    registered_via = "extra_js_url"
    lovelace_data = hass.data.get(LOVELACE_DATA)
    resources = getattr(lovelace_data, "resources", None)
    if resources is not None and hasattr(resources, "async_create_item"):
        try:
            if hasattr(resources, "loaded") and not resources.loaded:
                await resources.async_load()
            existing = next(
                (
                    item
                    for item in (resources.async_items() or [])
                    if isinstance(item, dict)
                    and str(item.get("url", "")).split("?")[0] == base_url
                ),
                None,
            )
            if existing is None:
                await resources.async_create_item({"res_type": "module", "url": url})
            elif existing.get("url") != url:
                await resources.async_update_item(
                    existing["id"], {"res_type": "module", "url": url}
                )
            registered_via = "lovelace_resources"
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug(
                "Ressource Lovelace storage indisponible (%s), repli add_extra_js_url",
                err,
            )
            frontend.add_extra_js_url(hass, url)
    else:
        frontend.add_extra_js_url(hass, url)

    hass.data[DATA_CARD_REGISTERED] = registered_via
    return registered_via


async def async_register_panel(hass: HomeAssistant) -> bool:
    """Enregistre le panneau latéral Groupexa (idempotent, require_admin=True)."""
    if getattr(hass, "http", None) is None:
        return False

    async with _panel_lock(hass):
        await async_register_card_resource(hass)
        if hass.data.get(DATA_PANEL_REGISTERED) or (
            PANEL_URL_PATH in hass.data.get(frontend.DATA_PANELS, {})
        ):
            hass.data[DATA_PANEL_REGISTERED] = True
            return True

        await _ensure_static_path(hass)
        ver = await _asset_version(hass, PANEL_FILENAME)
        extra: dict[str, Any] = {}
        if (
            "handle_safe_area"
            in inspect.signature(panel_custom.async_register_panel).parameters
        ):
            extra["handle_safe_area"] = True
        await panel_custom.async_register_panel(
            hass,
            webcomponent_name=PANEL_COMPONENT_NAME,
            frontend_url_path=PANEL_URL_PATH,
            sidebar_title=PANEL_TITLE,
            sidebar_icon=PANEL_ICON,
            module_url=f"{STATIC_URL_BASE}/{PANEL_FILENAME}?v={ver}",
            require_admin=True,
            embed_iframe=False,
            config={"version": ver},
            **extra,
        )
        hass.data[DATA_PANEL_REGISTERED] = True
        return True


def async_unregister_panel(hass: HomeAssistant) -> None:
    """Retire le panneau latéral Groupexa s il est enregistré."""
    if not hass.data.get(DATA_PANEL_REGISTERED):
        return
    frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)
    hass.data[DATA_PANEL_REGISTERED] = False
