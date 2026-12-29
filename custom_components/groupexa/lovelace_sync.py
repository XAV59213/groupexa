"""Synchronisation de la visibilité des vues Lovelace (dashboards en mode storage).

Méthode
-------
L'intégration n'écrit jamais directement dans les fichiers ``.storage``. Elle passe
par les objets Lovelace déjà chargés par Home Assistant :

* ``hass.data[LOVELACE_DATA].dashboards`` : dictionnaire ``url_path -> dashboard``
  (la clé ``None`` correspond au dashboard par défaut « lovelace » tant qu'il n'a
  pas été migré vers une entrée de ``lovelace_dashboards``).
* Seuls les dashboards dont ``dashboard.mode == "storage"`` sont modifiés ; les
  dashboards YAML sont ignorés (lecture seule).
* Lecture : ``await dashboard.async_load(False)``.
* Écriture : ``await dashboard.async_save(config)``. C'est la méthode appelée par la
  commande WebSocket ``lovelace/config/save`` de l'éditeur de l'interface : elle met à
  jour le cache mémoire, écrit le fichier ``.storage/lovelace[.id]`` via le helper
  ``Store`` et déclenche l'événement ``lovelace_updated`` pour que les navigateurs
  rechargent le dashboard.

Avant chaque écriture, la configuration complète du dashboard est sauvegardée dans
``<config>/groupexa_backups/`` (les ``BACKUP_KEEP`` dernières copies par dashboard
sont conservées). Seule la clé ``visible`` des vues concernées est modifiée.

Visibilité d'une vue (format attendu par le frontend) :
``visible`` absent ou ``true`` = tout le monde, ``false`` = personne,
``[{"user": "<user_id>"}, ...]`` = uniquement ces utilisateurs.
"""

from __future__ import annotations

import asyncio
import json
import logging
import unicodedata
from copy import deepcopy
from pathlib import Path
from typing import Any

from homeassistant.components.lovelace.const import (
    LOVELACE_DATA,
    MODE_STORAGE,
    ConfigNotFound,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify

from .const import (
    BACKUP_DIR,
    BACKUP_KEEP,
    CONF_PERSONS,
    CONF_SIDEBAR_MANAGED,
    CONF_SIDEBAR_PANELS,
    CONF_USERS,
    CONF_VIEWS,
    DEFAULT_DASHBOARD,
    DOMAIN,
    STORAGE_KEY,
    STORAGE_VERSION,
    VIEW_SEP,
)
from .localization import async_get_labels
from .sidebar_sync import SidebarSync

_LOGGER = logging.getLogger(__name__)

_MISSING = object()


def normalize_group_name(name: str) -> str:
    """Normalise un nom de groupe (casse, espaces multiples et accents)."""
    collapsed = " ".join(name.strip().split())
    decomposed = unicodedata.normalize("NFKD", collapsed)
    without_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return slugify(without_accents)


def make_view_key(dashboard: str | None, view: str) -> str:
    """Construit la clé d'une vue : ``<dashboard>|<vue>``."""
    return f"{dashboard or DEFAULT_DASHBOARD}{VIEW_SEP}{view}"


def split_view_key(key: str) -> tuple[str, str]:
    """Découpe une clé de vue en (dashboard, vue)."""
    dashboard, _, view = key.partition(VIEW_SEP)
    return dashboard or DEFAULT_DASHBOARD, view


def view_ref(view: dict[str, Any], index: int) -> str:
    """Identifiant d'une vue : son ``path`` ou, à défaut, son index."""
    path = view.get("path")
    if isinstance(path, str) and path:
        return path
    return str(index)


def find_view(views: list[Any], ref: str) -> tuple[int, dict[str, Any]] | None:
    """Retrouve une vue par path, sinon par index (comportement du frontend)."""
    for index, view in enumerate(views):
        if isinstance(view, dict) and view.get("path") == ref:
            return index, view
    if ref.isdigit() and int(ref) < len(views):
        index = int(ref)
        view = views[index]
        if isinstance(view, dict) and not view.get("path"):
            return index, view
    return None


def entry_settings(entry: ConfigEntry) -> dict[str, Any]:
    """Retourne la configuration effective d'un groupe (options > données)."""
    merged = {**entry.data, **entry.options}
    return {
        CONF_USERS: list(merged.get(CONF_USERS) or []),
        CONF_PERSONS: list(merged.get(CONF_PERSONS) or []),
        CONF_VIEWS: list(merged.get(CONF_VIEWS) or []),
        CONF_SIDEBAR_MANAGED: bool(merged.get(CONF_SIDEBAR_MANAGED, False)),
        CONF_SIDEBAR_PANELS: list(
            dict.fromkeys(str(p) for p in (merged.get(CONF_SIDEBAR_PANELS) or []) if p)
        ),
    }


class LovelaceSync:
    """Gestionnaire central : groupes, résolution des membres et écriture Lovelace."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialise le gestionnaire."""
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._originals: dict[str, Any] | None = None
        self._lock = asyncio.Lock()
        self.excluded_entries: set[str] = set()
        self.loaded_entries: set[str] = set()
        self.last_result: dict[str, Any] = {}
        self.sidebar = SidebarSync(hass)

    # ------------------------------------------------------------------ groupes
    @callback
    def group_entries(self) -> list[ConfigEntry]:
        """Retourne les entrées (groupes) actives."""
        return [
            entry
            for entry in self.hass.config_entries.async_entries(DOMAIN)
            if entry.entry_id not in self.excluded_entries and not entry.disabled_by
        ]

    @callback
    def find_group(self, group: str) -> ConfigEntry | None:
        """Retrouve un groupe par entry_id, titre ou slug du titre."""
        wanted = group.strip()
        for entry in self.hass.config_entries.async_entries(DOMAIN):
            if wanted in (entry.entry_id, entry.title) or normalize_group_name(
                entry.title
            ) == normalize_group_name(wanted):
                return entry
        return None

    @callback
    def person_for_user(self, user_id: str) -> str | None:
        """Retourne l'entité person liée à un utilisateur, si elle existe."""
        for state in self.hass.states.async_all("person"):
            if state.attributes.get("user_id") == user_id:
                return state.entity_id
        return None

    @callback
    def user_for_person(self, entity_id: str) -> str | None:
        """Retourne le user_id lié à une entité person, si elle en a un."""
        state = self.hass.states.get(entity_id)
        if state is None:
            return None
        user_id = state.attributes.get("user_id")
        return user_id if isinstance(user_id, str) and user_id else None

    @callback
    def resolve_user_ids(self, entry: ConfigEntry) -> list[str]:
        """Liste triée des user_id d'un groupe (users + persons -> user_id)."""
        settings = entry_settings(entry)
        user_ids = {u for u in settings[CONF_USERS] if isinstance(u, str) and u}
        for person in settings[CONF_PERSONS]:
            if (user_id := self.user_for_person(person)) is not None:
                user_ids.add(user_id)
            else:
                _LOGGER.debug(
                    "Groupe %s : la personne %s n'est liée à aucun utilisateur, "
                    "elle ne peut pas être ajoutée à la visibilité d'une vue",
                    entry.title,
                    person,
                )
        return sorted(user_ids)

    @callback
    def members(self, entry: ConfigEntry) -> list[dict[str, Any]]:
        """Décrit les membres d'un groupe (pour le capteur)."""
        settings = entry_settings(entry)
        result: list[dict[str, Any]] = []
        seen_persons: set[str] = set()
        for person in settings[CONF_PERSONS]:
            seen_persons.add(person)
            state = self.hass.states.get(person)
            result.append(
                {
                    "type": "person",
                    "id": person,
                    "name": state.name if state else person,
                    "user_id": self.user_for_person(person),
                    "state": state.state if state else None,
                }
            )
        for user_id in settings[CONF_USERS]:
            person = self.person_for_user(user_id)
            if person and person in seen_persons:
                continue
            state = self.hass.states.get(person) if person else None
            result.append(
                {
                    "type": "user",
                    "id": user_id,
                    "name": state.name if state else user_id,
                    "person": person,
                    "state": state.state if state else None,
                }
            )
        return result

    # --------------------------------------------------------------- dashboards
    @callback
    def _dashboards(self) -> dict[str | None, Any]:
        data = self.hass.data.get(LOVELACE_DATA)
        if data is None:
            return {}
        return data.dashboards

    @callback
    def _get_dashboard(self, url_path: str) -> Any | None:
        dashboards = self._dashboards()
        if url_path == DEFAULT_DASHBOARD:
            # Après migration, le dashboard par défaut est sous la clé « lovelace » ;
            # l'ancienne clé None peut encore exister, vide.
            candidates = [
                d
                for d in (dashboards.get(DEFAULT_DASHBOARD), dashboards.get(None))
                if d is not None
            ]
            for candidate in candidates:
                if self._is_storage(candidate):
                    return candidate
            return candidates[0] if candidates else None
        return dashboards.get(url_path)

    @staticmethod
    def _is_storage(dashboard: Any) -> bool:
        return getattr(dashboard, "mode", None) == MODE_STORAGE

    async def async_list_views(self) -> list[dict[str, str]]:
        """Liste les vues des dashboards en mode storage (pour le sélecteur)."""
        labels = await async_get_labels(self.hass)
        result: list[dict[str, str]] = []
        seen: set[str] = set()
        items = sorted(self._dashboards().items(), key=lambda kv: kv[0] is None)
        for key, dashboard in items:
            url_path = DEFAULT_DASHBOARD if key in (None, DEFAULT_DASHBOARD) else key
            if url_path in seen or not self._is_storage(dashboard):
                continue
            try:
                config = await dashboard.async_load(False)
            except ConfigNotFound:
                continue
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug("Dashboard %s illisible : %s", url_path, err)
                continue
            seen.add(url_path)
            dash_title = (dashboard.config or {}).get("title") or (
                labels["labels.default_dashboard"]
                if url_path == DEFAULT_DASHBOARD
                else url_path
            )
            for index, view in enumerate(config.get("views") or []):
                if not isinstance(view, dict):
                    continue
                ref = view_ref(view, index)
                title = view.get("title") or ref
                result.append(
                    {
                        "value": make_view_key(url_path, ref),
                        "label": f"{dash_title} › {title} ({url_path}/{ref})",
                    }
                )
        return result

    async def async_list_dashboards(self) -> list[dict[str, Any]]:
        """Liste tous les dashboards (storage et YAML) avec leurs vues."""
        labels = await async_get_labels(self.hass)
        linked_by_view: dict[str, list[dict[str, str]]] = {}
        for entry in self.group_entries():
            for raw_key in entry_settings(entry)[CONF_VIEWS]:
                dash, view = split_view_key(raw_key)
                norm = make_view_key(dash, view)
                linked_by_view.setdefault(norm, []).append(
                    {"entry_id": entry.entry_id, "name": entry.title}
                )

        result: list[dict[str, Any]] = []
        seen: set[str] = set()
        items = sorted(self._dashboards().items(), key=lambda kv: kv[0] is None)
        for key, dashboard in items:
            url_path = DEFAULT_DASHBOARD if key in (None, DEFAULT_DASHBOARD) else key
            if url_path in seen:
                continue
            mode = getattr(dashboard, "mode", None) or "unknown"
            editable = mode == MODE_STORAGE
            dash_title = (dashboard.config or {}).get("title") or (
                labels["labels.default_dashboard"]
                if url_path == DEFAULT_DASHBOARD
                else url_path
            )
            views_out: list[dict[str, Any]] = []
            config_loaded = False
            try:
                config = await dashboard.async_load(False)
                config_loaded = True
            except ConfigNotFound:
                if key is None:
                    continue
                config = {}
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug("Dashboard %s illisible : %s", url_path, err)
                config = {}
            seen.add(url_path)
            if config_loaded:
                for index, view in enumerate(config.get("views") or []):
                    if not isinstance(view, dict):
                        continue
                    ref = view_ref(view, index)
                    vkey = make_view_key(url_path, ref)
                    visible = view.get("visible")
                    if isinstance(visible, list):
                        visible_users = [
                            item["user"]
                            for item in visible
                            if isinstance(item, dict)
                            and isinstance(item.get("user"), str)
                        ]
                        visible_mode = "users"
                    elif visible is False:
                        visible_users = []
                        visible_mode = "none"
                    else:
                        visible_users = []
                        visible_mode = "all"
                    views_out.append(
                        {
                            "key": vkey,
                            "ref": ref,
                            "title": view.get("title") or ref,
                            "path": view.get("path"),
                            "icon": view.get("icon"),
                            "visible_mode": visible_mode,
                            "visible_users": visible_users,
                            "linked_groups": linked_by_view.get(vkey, []),
                        }
                    )
            result.append(
                {
                    "url_path": url_path,
                    "title": dash_title,
                    "mode": mode,
                    "editable": editable,
                    "views": views_out,
                }
            )
        return result

    async def async_list_backups(self) -> list[dict[str, Any]]:
        """Liste les sauvegardes de dashboards (plus récentes en premier)."""
        backup_dir = Path(self.hass.config.path(BACKUP_DIR))

        def _scan() -> list[dict[str, Any]]:
            if not backup_dir.is_dir():
                return []
            items: list[dict[str, Any]] = []
            for path in sorted(backup_dir.glob("*.json"), reverse=True):
                if not path.is_file():
                    continue
                try:
                    raw = json.loads(path.read_text(encoding="utf-8"))
                    size = path.stat().st_size
                except (OSError, ValueError):
                    continue
                if not isinstance(raw, dict):
                    continue
                if raw.get("kind") == "sidebar" and isinstance(raw.get("user_id"), str):
                    user_name = str(raw.get("user_name") or raw["user_id"])
                    items.append(
                        {
                            "filename": path.name,
                            "kind": "sidebar",
                            "dashboard": f"sidebar:{user_name}",
                            "user_id": raw["user_id"],
                            "user_name": user_name,
                            "saved_at": str(
                                raw.get("created_at") or raw.get("saved_at") or ""
                            ),
                            "size": size,
                        }
                    )
                    continue
                if not isinstance(raw.get("config"), dict):
                    continue
                items.append(
                    {
                        "filename": path.name,
                        "kind": "dashboard",
                        "dashboard": str(raw.get("dashboard") or ""),
                        "saved_at": str(raw.get("saved_at") or ""),
                        "size": size,
                    }
                )
            items.sort(key=lambda x: x["saved_at"], reverse=True)
            return items

        return await self.hass.async_add_executor_job(_scan)

    async def async_restore_backup(self, filename: str) -> dict[str, Any]:
        """Restaure une sauvegarde de dashboard après sauvegarde de sécurité."""
        async with self._lock:
            clean = filename.strip()
            if (
                not clean
                or "/" in clean
                or chr(92) in clean
                or chr(92) in clean
                or not clean.endswith(".json")
            ):
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="backup_not_found",
                    translation_placeholders={"filename": filename},
                )
            backup_dir = Path(self.hass.config.path(BACKUP_DIR)).resolve()
            target = (backup_dir / clean).resolve()
            if target.parent != backup_dir or not target.is_file():
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="backup_not_found",
                    translation_placeholders={"filename": filename},
                )

            def _read() -> Any:
                return json.loads(target.read_text(encoding="utf-8"))

            try:
                raw = await self.hass.async_add_executor_job(_read)
            except (OSError, ValueError) as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="backup_invalid",
                    translation_placeholders={"filename": filename},
                ) from err

            if isinstance(raw, dict) and raw.get("kind") == "sidebar":
                return await self.sidebar.async_restore_backup(clean, raw)

            if (
                not isinstance(raw, dict)
                or not isinstance(raw.get("dashboard"), str)
                or not isinstance(raw.get("config"), dict)
            ):
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="backup_invalid",
                    translation_placeholders={"filename": filename},
                )

            dashboard_path = raw["dashboard"] or DEFAULT_DASHBOARD
            dashboard = self._get_dashboard(dashboard_path)
            if dashboard is None:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="dashboard_not_found",
                    translation_placeholders={"dashboard": dashboard_path},
                )
            if not self._is_storage(dashboard):
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="dashboard_not_storage",
                    translation_placeholders={"dashboard": dashboard_path},
                )

            safety_backup: str | None = None
            try:
                current = await dashboard.async_load(False)
            except ConfigNotFound:
                current = None
            if isinstance(current, dict):
                safety_backup = await self._async_backup(dashboard_path, current)

            try:
                await dashboard.async_save(deepcopy(raw["config"]))
            except (HomeAssistantError, OSError) as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="save_failed",
                    translation_placeholders={
                        "dashboard": dashboard_path,
                        "error": str(err),
                    },
                ) from err

            return {
                "restored": clean,
                "dashboard": dashboard_path,
                "safety_backup": safety_backup,
            }

    # ----------------------------------------------------------------- stockage
    async def _async_load_originals(self) -> dict[str, Any]:
        if self._originals is None:
            data = await self._store.async_load()
            self._originals = dict((data or {}).get("views", {}))
        return self._originals

    async def _async_save_originals(self) -> None:
        await self._store.async_save({"views": self._originals or {}})

    async def _async_backup(self, dashboard: str, config: dict[str, Any]) -> str:
        """Sauvegarde la configuration d'un dashboard avant écriture."""
        stamp = dt_util.utcnow().strftime("%Y%m%dT%H%M%S%f")
        path = Path(
            self.hass.config.path(BACKUP_DIR, f"{slugify(dashboard)}_{stamp}.json")
        )
        payload = json.dumps(
            {
                "dashboard": dashboard,
                "saved_at": dt_util.utcnow().isoformat(),
                "config": config,
            },
            ensure_ascii=False,
            indent=2,
            default=str,
        )

        def _write() -> None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(payload, encoding="utf-8")
            prefix = f"{slugify(dashboard)}_"
            old = sorted(p for p in path.parent.glob(f"{prefix}*.json"))
            for stale in old[:-BACKUP_KEEP]:
                stale.unlink(missing_ok=True)

        try:
            await self.hass.async_add_executor_job(_write)
        except OSError as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="backup_failed",
                translation_placeholders={"dashboard": dashboard, "error": str(err)},
            ) from err
        return str(path)

    # --------------------------------------------------------------------- sync
    @callback
    def desired_visibility(self) -> dict[str, set[str]]:
        """Pour chaque vue liée, l'ensemble des user_id autorisés."""
        desired: dict[str, set[str]] = {}
        for entry in self.group_entries():
            settings = entry_settings(entry)
            if not settings[CONF_VIEWS]:
                continue
            users = set(self.resolve_user_ids(entry))
            for key in settings[CONF_VIEWS]:
                dashboard, view = split_view_key(key)
                desired.setdefault(make_view_key(dashboard, view), set()).update(users)
        return desired

    async def async_active_admin_ids(self) -> set[str]:
        """Retourne les user_id de tous les administrateurs actifs (hors système)."""
        users = await self.hass.auth.async_get_users()
        return {
            user.id
            for user in users
            if user.is_admin and user.is_active and not user.system_generated
        }

    async def async_sync(self) -> dict[str, Any]:
        """Recalcule la visibilité de toutes les vues liées."""
        async with self._lock:
            return await self._async_sync_locked()

    async def _async_sync_locked(self) -> dict[str, Any]:
        originals = await self._async_load_originals()
        desired = self.desired_visibility()
        admin_ids = await self.async_active_admin_ids()
        result: dict[str, Any] = {
            "updated": [],
            "restored": [],
            "unchanged": [],
            "skipped": [],
            "backups": [],
        }

        # Vues à traiter, regroupées par dashboard (liées + précédemment gérées).
        by_dashboard: dict[str, set[str]] = {}
        for key in set(desired) | set(originals):
            dashboard, view = split_view_key(key)
            by_dashboard.setdefault(dashboard, set()).add(view)

        originals_changed = False
        for dashboard_path, refs in sorted(by_dashboard.items()):
            dashboard = self._get_dashboard(dashboard_path)
            if dashboard is None:
                result["skipped"].append(
                    {"dashboard": dashboard_path, "reason": "dashboard_introuvable"}
                )
                continue
            if not self._is_storage(dashboard):
                result["skipped"].append(
                    {"dashboard": dashboard_path, "reason": "mode_yaml"}
                )
                _LOGGER.warning(
                    "Dashboard %s en mode YAML : "
                    "Groupexa ne peut pas modifier ses vues",
                    dashboard_path,
                )
                continue
            try:
                config = await dashboard.async_load(False)
            except ConfigNotFound:
                result["skipped"].append(
                    {"dashboard": dashboard_path, "reason": "config_absente"}
                )
                continue

            views = config.get("views")
            if not isinstance(views, list):
                result["skipped"].append(
                    {"dashboard": dashboard_path, "reason": "pas_de_vues"}
                )
                continue

            new_config = deepcopy(config)
            new_views = new_config["views"]
            changed = False

            for ref in sorted(refs):
                key = make_view_key(dashboard_path, ref)
                found = find_view(new_views, ref)
                if found is None:
                    result["skipped"].append(
                        {
                            "dashboard": dashboard_path,
                            "view": ref,
                            "reason": "vue_introuvable",
                        }
                    )
                    continue
                _, view = found
                current = view.get("visible", _MISSING)

                if key in desired:
                    if key not in originals:
                        originals[key] = (
                            {"present": False}
                            if current is _MISSING
                            else {"present": True, "value": deepcopy(current)}
                        )
                        originals_changed = True
                    # Règle ferme : un administrateur actif voit toujours toutes les vues.
                    target: Any = [
                        {"user": uid} for uid in sorted(desired[key] | admin_ids)
                    ]
                    if current is not _MISSING and current == target:
                        result["unchanged"].append(key)
                        continue
                    view["visible"] = target
                    changed = True
                    result["updated"].append(key)
                elif key in originals:
                    original = originals.pop(key)
                    originals_changed = True
                    if original.get("present"):
                        if current is not _MISSING and current == original.get("value"):
                            continue
                        view["visible"] = deepcopy(original.get("value"))
                    else:
                        if current is _MISSING:
                            continue
                        view.pop("visible", None)
                    changed = True
                    result["restored"].append(key)

            if changed:
                backup = await self._async_backup(dashboard_path, config)
                result["backups"].append(backup)
                try:
                    await dashboard.async_save(new_config)
                except (HomeAssistantError, OSError) as err:
                    raise HomeAssistantError(
                        translation_domain=DOMAIN,
                        translation_key="save_failed",
                        translation_placeholders={
                            "dashboard": dashboard_path,
                            "error": str(err),
                        },
                    ) from err
                _LOGGER.debug("Dashboard %s mis à jour par Groupexa", dashboard_path)

        if originals_changed:
            await self._async_save_originals()

        if result["skipped"]:
            labels = await async_get_labels(self.hass)
            for skipped in result["skipped"]:
                skipped["message"] = labels[f"skip_reason.{skipped['reason']}"]

        sidebar_result = await self.sidebar.async_sync(
            self.group_entries(), self.resolve_user_ids
        )
        result["sidebar"] = sidebar_result
        result["backups"].extend(sidebar_result["backups"])

        self.last_result = result
        return result
