"""Synchronisation du menu latéral (sidebar) par utilisateur via frontend user data.

Méthode retenue
---------------
Depuis Home Assistant 2025/2026, les préférences du menu latéral (panelOrder et
hiddenPanels) sont stockées côté serveur dans les données utilisateur du
composant frontend (.storage/frontend.user_data_<user_id>, clé "sidebar")
et synchronisées en temps réel par WebSocket (frontend/subscribe_user_data).

Groupexa passe par l API officielle du composant frontend :
homeassistant.components.frontend.storage.async_user_store(hass, user_id)
puis await store.async_set_item("sidebar", value).
Cela garantit :
* une écriture atomique via le Store natif de Home Assistant ;
* la notification immédiate de tous les clients abonnés de cet utilisateur ;
* la priorité sur l ancien localStorage (sidebarHiddenPanels) lu par
  ha-sidebar uniquement quand userData.sidebar.hiddenPanels est absent.

Règles
------
* Les administrateurs ne sont JAMAIS restreints (règle ferme : un admin voit
  toujours tout). Si un utilisateur précédemment géré devient administrateur, sa
  sidebar d origine est restaurée au prochain sync.
* Si un utilisateur non-admin appartient à plusieurs groupes dont le menu latéral
  est géré, il voit l union des panneaux autorisés par ces groupes.
* Avant la première modification d un utilisateur, son état sidebar d origine
  est enregistré dans .storage/groupexa.sidebar_originals pour être restauré
  quand il n est plus géré.
* Avant chaque écriture, une sauvegarde JSON horodatée est créée dans
  <config>/groupexa_backups/ (les BACKUP_KEEP dernières copies par
  utilisateur sont conservées).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from copy import deepcopy
from pathlib import Path
from typing import Any

from homeassistant.components.frontend import DATA_PANELS
from homeassistant.components.frontend.storage import async_user_store
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify

from .const import (
    BACKUP_DIR,
    BACKUP_KEEP,
    CONF_SIDEBAR_MANAGED,
    CONF_SIDEBAR_PANELS,
    DEFAULT_DASHBOARD,
    DOMAIN,
    FRONTEND_SIDEBAR_KEY,
    SIDEBAR_STORAGE_KEY,
    STORAGE_VERSION,
)

_LOGGER = logging.getLogger(__name__)


@callback
def list_sidebar_panels(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Liste les panneaux enregistrés dans le menu latéral de Home Assistant."""
    raw_panels = hass.data.get(DATA_PANELS) or {}
    overrides = hass.data.get("frontend_panels_config") or {}
    panels: list[dict[str, Any]] = []
    for url_path, panel in raw_panels.items():
        override = overrides.get(url_path) or {}
        if not override.get("show_in_sidebar", getattr(panel, "show_in_sidebar", True)):
            continue
        title = override.get("title", getattr(panel, "sidebar_title", None))
        if not title and url_path != DEFAULT_DASHBOARD:
            continue
        path = str(getattr(panel, "frontend_url_path", None) or url_path)
        require_admin = bool(
            override.get("require_admin", getattr(panel, "require_admin", False))
        )
        # Le panneau Supervisor (hassio/system) est réservé aux administrateurs.
        if path == "hassio" or path.startswith("hassio/"):
            require_admin = True
        panels.append(
            {
                "url_path": path,
                "title": str(title or url_path),
                "icon": str(
                    override.get("icon", getattr(panel, "sidebar_icon", None)) or ""
                ),
                "require_admin": require_admin,
                "default_visible": bool(
                    getattr(panel, "sidebar_default_visible", True)
                ),
            }
        )
    panels.sort(
        key=lambda item: (
            0 if item["url_path"] == DEFAULT_DASHBOARD else 1,
            item["url_path"],
        )
    )
    return panels


def _entry_sidebar_settings(entry: ConfigEntry) -> tuple[bool, list[str]]:
    merged = {**entry.data, **entry.options}
    managed = bool(merged.get(CONF_SIDEBAR_MANAGED, False))
    panels = list(
        dict.fromkeys(str(p) for p in (merged.get(CONF_SIDEBAR_PANELS) or []) if p)
    )
    return managed, panels


class SidebarSync:
    """Gestionnaire de synchronisation du menu latéral par utilisateur."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialise le gestionnaire de sidebar."""
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, SIDEBAR_STORAGE_KEY
        )
        self._originals: dict[str, Any] | None = None

    async def _async_load_originals(self) -> dict[str, Any]:
        if self._originals is None:
            data = await self._store.async_load()
            self._originals = dict((data or {}).get("users", {}))
        return self._originals

    async def _async_save_originals(self) -> None:
        await self._store.async_save({"users": self._originals or {}})

    async def async_desired_sidebar(
        self,
        entries: list[ConfigEntry],
        resolve_user_ids: Callable[[ConfigEntry], list[str]],
    ) -> dict[str, set[str]]:
        """Calcule pour chaque non-admin géré l union des url_path autorisés.

        Les administrateurs actifs ne sont jamais présents dans ce dictionnaire.
        """
        desired: dict[str, set[str]] = {}
        users_by_id = {u.id: u for u in await self.hass.auth.async_get_users()}
        for entry in entries:
            managed, panels = _entry_sidebar_settings(entry)
            if not managed:
                continue
            allowed = set(panels)
            for user_id in resolve_user_ids(entry):
                user = users_by_id.get(user_id)
                if (
                    user is None
                    or user.system_generated
                    or not user.is_active
                    or user.is_admin
                ):
                    continue
                desired.setdefault(user_id, set()).update(allowed)
        return desired

    async def async_sync(
        self,
        entries: list[ConfigEntry],
        resolve_user_ids: Callable[[ConfigEntry], list[str]],
    ) -> dict[str, Any]:
        """Applique ou restaure les préférences sidebar des utilisateurs."""
        originals = await self._async_load_originals()
        desired = await self.async_desired_sidebar(entries, resolve_user_ids)
        all_panels = list_sidebar_panels(self.hass)
        non_admin_panels = [p for p in all_panels if not p["require_admin"]]
        users_by_id = {u.id: u for u in await self.hass.auth.async_get_users()}

        result: dict[str, Any] = {
            "updated": [],
            "restored": [],
            "unchanged": [],
            "backups": [],
        }

        originals_changed = False
        user_ids = sorted(set(desired) | set(originals))
        for user_id in user_ids:
            user = users_by_id.get(user_id)
            user_name = (user.name if user else None) or user_id
            store = await async_user_store(self.hass, user_id)
            current = store.data.get(FRONTEND_SIDEBAR_KEY)

            if user_id in desired:
                if user_id not in originals:
                    originals[user_id] = (
                        {"present": False}
                        if FRONTEND_SIDEBAR_KEY not in store.data or current is None
                        else {"present": True, "value": deepcopy(current)}
                    )
                    originals_changed = True

                allowed = desired[user_id]
                hidden_panels = sorted(
                    p["url_path"]
                    for p in non_admin_panels
                    if p["url_path"] not in allowed
                )

                base: dict[str, Any] = (
                    deepcopy(current) if isinstance(current, dict) else {}
                )
                panel_order = list(base.get("panelOrder") or [])
                # Si un panneau par défaut masqué (default_visible=False) est
                # explicitement autorisé, ha-sidebar exige qu il figure dans
                # panelOrder pour s afficher.
                for p in non_admin_panels:
                    if (
                        not p["default_visible"]
                        and p["url_path"] in allowed
                        and p["url_path"] not in panel_order
                    ):
                        panel_order.append(p["url_path"])

                target: dict[str, Any] = {
                    **base,
                    "panelOrder": panel_order,
                    "hiddenPanels": hidden_panels,
                }

                if current == target:
                    result["unchanged"].append(user_id)
                    continue

                backup = await self._async_backup(user_id, user_name, current)
                result["backups"].append(backup)
                await store.async_set_item(FRONTEND_SIDEBAR_KEY, target)
                result["updated"].append(user_id)
                _LOGGER.debug(
                    "Sidebar de l utilisateur %s mise à jour (%d panneau(x) masqué(s))",
                    user_id,
                    len(hidden_panels),
                )
            elif user_id in originals:
                original = originals.pop(user_id)
                originals_changed = True
                target_restore = (
                    deepcopy(original.get("value")) if original.get("present") else None
                )
                if current == target_restore:
                    continue
                backup = await self._async_backup(user_id, user_name, current)
                result["backups"].append(backup)
                await store.async_set_item(FRONTEND_SIDEBAR_KEY, target_restore)
                result["restored"].append(user_id)
                _LOGGER.debug(
                    "Sidebar d origine restaurée pour l utilisateur %s", user_id
                )

        if originals_changed:
            await self._async_save_originals()

        return result

    async def async_restore_backup(
        self, filename: str, raw: dict[str, Any]
    ) -> dict[str, Any]:
        """Restaure une sauvegarde de menu latéral pour un utilisateur."""
        user_id = raw.get("user_id")
        if not isinstance(user_id, str) or not user_id:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="backup_invalid",
                translation_placeholders={"filename": filename},
            )
        sidebar_val = raw.get("sidebar")
        if sidebar_val is not None and not isinstance(sidebar_val, dict):
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="backup_invalid",
                translation_placeholders={"filename": filename},
            )

        user = await self.hass.auth.async_get_user(user_id)
        user_name = (
            (user.name if user else None)
            or (raw.get("user_name") if isinstance(raw.get("user_name"), str) else None)
            or user_id
        )
        store = await async_user_store(self.hass, user_id)
        current = store.data.get(FRONTEND_SIDEBAR_KEY)
        safety_backup = await self._async_backup(user_id, user_name, current)
        await store.async_set_item(FRONTEND_SIDEBAR_KEY, deepcopy(sidebar_val))
        return {
            "restored": filename,
            "kind": "sidebar",
            "user_id": user_id,
            "dashboard": f"sidebar:{user_name}",
            "safety_backup": safety_backup,
        }

    async def _async_backup(
        self, user_id: str, user_name: str, sidebar_value: Any
    ) -> str:
        """Sauvegarde les préférences sidebar d un utilisateur avant écriture."""
        backup_dir = Path(self.hass.config.path(BACKUP_DIR))
        safe = slugify(user_id) or "user"
        prefix = f"sidebar_{safe}"
        stamp = dt_util.now().strftime("%Y%m%d-%H%M%S-%f")
        path = backup_dir / f"{prefix}_{stamp}.json"
        payload = {
            "kind": "sidebar",
            "user_id": user_id,
            "user_name": user_name,
            "created_at": dt_util.now().isoformat(),
            "sidebar": sidebar_value,
        }

        def _write() -> None:
            backup_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            existing = sorted(backup_dir.glob(f"{prefix}_*.json"))
            for old in existing[:-BACKUP_KEEP]:
                old.unlink(missing_ok=True)

        try:
            await self.hass.async_add_executor_job(_write)
        except OSError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="backup_failed",
                translation_placeholders={
                    "dashboard": f"sidebar:{user_name}",
                    "error": str(err),
                },
            ) from err
        return str(path)
