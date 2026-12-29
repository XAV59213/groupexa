"""Synchronisation du tableau de bord par défaut par utilisateur (core.default_panel).

Preuve HA 2026 (homeassistant/components/frontend/storage.py et
home-assistant/frontend/src/data/frontend.ts) :
- CoreFrontendUserData (clé 'core' dans .storage/frontend.user_data_<user_id>)
  stocke côté serveur 'default_panel?: string' et le pousse en temps réel via
  frontend/subscribe_user_data.
- En revanche, le thème utilisateur (selectedTheme) n'existe pas dans
  FrontendUserData : il reste stocké dans le localStorage de chaque navigateur,
  et ne peut donc pas être imposé par utilisateur côté serveur.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any

from homeassistant.components.frontend import storage as frontend_storage
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    BACKUP_DIR,
    BACKUP_KEEP,
    CONF_DEFAULT_PANEL,
    CONF_DEFAULT_PANEL_MANAGED,
    CONF_PRIORITY,
    DEFAULT_PRIORITY,
    FRONTEND_CORE_KEY,
    STORAGE_VERSION,
    USER_PREFS_STORAGE_KEY,
)

_LOGGER = logging.getLogger(__name__)


class UserPrefsSync:
    """Gère core.default_panel par utilisateur non-admin selon la priorité des groupes."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, USER_PREFS_STORAGE_KEY
        )
        self._originals: dict[str, dict[str, Any]] | None = None

    async def _async_load_originals(self) -> dict[str, dict[str, Any]]:
        if self._originals is None:
            raw = await self._store.async_load()
            if isinstance(raw, dict) and isinstance(raw.get("users"), dict):
                self._originals = dict(raw["users"])
            else:
                self._originals = {}
        return self._originals

    async def _async_save_originals(self) -> None:
        if self._originals is not None:
            await self._store.async_save({"users": self._originals})

    async def async_desired_default_panels(
        self,
        entries: list[ConfigEntry],
        resolve_user_ids: Callable[[ConfigEntry], list[str]],
    ) -> dict[str, str]:
        """Calcule le default_panel souhaité par user_id non-admin.

        Si un utilisateur appartient à plusieurs groupes actifs gérant le tableau
        de bord par défaut, le groupe avec la plus haute priorité (plus petit
        nombre priority, puis ordre alphabétique du titre) l'emporte.
        """
        from .lovelace_sync import entry_settings

        users = await self.hass.auth.async_get_users()
        admin_ids = {
            u.id for u in users if u.is_admin and u.is_active and not u.system_generated
        }

        ordered = sorted(
            entries,
            key=lambda e: (
                int(entry_settings(e).get(CONF_PRIORITY, DEFAULT_PRIORITY)),
                e.title.lower(),
            ),
        )

        desired: dict[str, str] = {}
        for entry in ordered:
            settings = entry_settings(entry)
            if not settings.get(CONF_DEFAULT_PANEL_MANAGED):
                continue
            panel = settings.get(CONF_DEFAULT_PANEL)
            if not isinstance(panel, str) or not panel.strip():
                continue
            for uid in resolve_user_ids(entry):
                if uid in admin_ids:
                    continue
                desired.setdefault(uid, panel.strip())
        return desired

    async def _async_backup_core(
        self, user_id: str, user_name: str, core_data: Any
    ) -> str:
        """Sauvegarde core avant modification dans groupexa_backups/."""
        backup_dir = Path(self.hass.config.path(BACKUP_DIR))
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        safe_uid = "".join(c if c.isalnum() else "_" for c in user_id)[:24]
        filename = f"core_{safe_uid}_{stamp}.json"
        payload = {
            "kind": "core_prefs",
            "user_id": user_id,
            "user_name": user_name,
            "created_at": dt_util.now().isoformat(),
            "core": deepcopy(core_data),
        }

        def _write() -> None:
            backup_dir.mkdir(parents=True, exist_ok=True)
            (backup_dir / filename).write_text(
                json.dumps(payload, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
            existing = sorted(backup_dir.glob(f"core_{safe_uid}_*.json"))
            for old in existing[:-BACKUP_KEEP]:
                old.unlink(missing_ok=True)

        await self.hass.async_add_executor_job(_write)
        return filename

    async def async_sync(
        self,
        entries: list[ConfigEntry],
        resolve_user_ids: Callable[[ConfigEntry], list[str]],
    ) -> dict[str, Any]:
        """Synchronise core.default_panel pour les utilisateurs non-admin gérés."""
        originals = await self._async_load_originals()
        desired = await self.async_desired_default_panels(entries, resolve_user_ids)
        users_by_id = {u.id: u for u in await self.hass.auth.async_get_users()}

        result: dict[str, Any] = {
            "updated": [],
            "restored": [],
            "unchanged": [],
            "backups": [],
        }
        orig_changed = False

        for uid in sorted(set(desired) | set(originals)):
            user = users_by_id.get(uid)
            if user is None or user.system_generated:
                if uid in originals:
                    originals.pop(uid, None)
                    orig_changed = True
                continue

            store = await frontend_storage.async_user_store(self.hass, uid)
            raw_core = store.data.get(FRONTEND_CORE_KEY)
            core_dict = dict(raw_core) if isinstance(raw_core, dict) else {}

            if uid in desired and not user.is_admin:
                target_panel = desired[uid]
                if uid not in originals:
                    originals[uid] = {
                        "present": "default_panel" in core_dict,
                        "value": core_dict.get("default_panel"),
                    }
                    orig_changed = True
                if core_dict.get("default_panel") == target_panel:
                    result["unchanged"].append(uid)
                    continue
                backup = await self._async_backup_core(uid, user.name or uid, raw_core)
                result["backups"].append(backup)
                core_dict["default_panel"] = target_panel
                await store.async_set_item(FRONTEND_CORE_KEY, core_dict)
                result["updated"].append(uid)
            elif uid in originals:
                orig = originals.pop(uid)
                orig_changed = True
                new_core = dict(core_dict)
                if orig.get("present"):
                    new_core["default_panel"] = orig.get("value")
                else:
                    new_core.pop("default_panel", None)
                if new_core != core_dict:
                    backup = await self._async_backup_core(
                        uid, user.name or uid, raw_core
                    )
                    result["backups"].append(backup)
                    await store.async_set_item(FRONTEND_CORE_KEY, new_core)
                    result["restored"].append(uid)

        if orig_changed:
            await self._async_save_originals()
        return result
