"""Journal des changements Groupexa stocké dans .storage avec rotation."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import AUDIT_MAX_ENTRIES, AUDIT_STORAGE_KEY, STORAGE_VERSION


class AuditLogger:
    """Enregistre qui a fait quoi et quand, avec rotation à AUDIT_MAX_ENTRIES."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, AUDIT_STORAGE_KEY
        )
        self._entries: list[dict[str, Any]] | None = None

    async def _async_load(self) -> list[dict[str, Any]]:
        if self._entries is None:
            raw = await self._store.async_load()
            if isinstance(raw, dict) and isinstance(raw.get("entries"), list):
                self._entries = [e for e in raw["entries"] if isinstance(e, dict)]
            else:
                self._entries = []
        return self._entries

    async def async_log(
        self,
        action: str,
        target: str = "",
        *,
        actor_id: str | None = None,
        actor_name: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Ajoute une entrée horodatée au journal et persiste."""
        entries = await self._async_load()
        resolved_name = actor_name
        if resolved_name is None and actor_id:
            user = await self.hass.auth.async_get_user(actor_id)
            resolved_name = user.name if user and user.name else actor_id
        if resolved_name is None:
            resolved_name = "system"

        item: dict[str, Any] = {
            "timestamp": dt_util.now().isoformat(),
            "actor_id": actor_id,
            "actor_name": resolved_name,
            "action": action,
            "target": target,
            "details": details or {},
        }
        entries.insert(0, item)
        if len(entries) > AUDIT_MAX_ENTRIES:
            del entries[AUDIT_MAX_ENTRIES:]
        await self._store.async_save({"entries": entries})
        return item

    async def async_list(self, limit: int = 100) -> list[dict[str, Any]]:
        """Retourne les dernières entrées du journal (les plus récentes d'abord)."""
        entries = await self._async_load()
        return list(entries[: max(1, min(limit, AUDIT_MAX_ENTRIES))])
