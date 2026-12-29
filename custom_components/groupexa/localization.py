"""Traduction dynamique des libellés affichés par l'intégration."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers.translation import async_get_translations

from .const import DOMAIN


async def async_get_labels(hass: HomeAssistant) -> dict[str, str]:
    """Retourne les libellés dans la langue configurée dans Home Assistant."""
    prefix = f"component.{DOMAIN}.selector."

    async def load(language: str) -> dict[str, str]:
        translations = await async_get_translations(
            hass, language, "selector", integrations=[DOMAIN]
        )
        return {
            key.removeprefix(prefix).replace(".options.", "."): value
            for key, value in translations.items()
            if key.startswith(prefix)
        }

    labels = await load("en")
    if hass.config.language != "en":
        labels.update(await load(hass.config.language))
    return labels
