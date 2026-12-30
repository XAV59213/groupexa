"""Synchronisation des vues, sections, cartes Lovelace et menu latéral.

Méthode
-------
* Dashboards : passe uniquement par hass.data[LOVELACE_DATA].dashboards
  (async_load / async_save) en mode storage (dashboards YAML en lecture seule).
  Sauvegarde complète dans <config>/groupexa_backups/ avant chaque écriture.
* Vues : modifie la clé visible (union des membres des groupes actifs liés
  + tous les administrateurs actifs non système).
* Sections et cartes : écrit une condition native Home Assistant
  {"condition": "user", "users": [...]} dans visibility (union des membres des
  groupes actifs liés + tous les administrateurs actifs).
  Pour ne jamais écraser les conditions posées à la main (state, screen, time,
  ou autre condition user), la condition écrite par Groupexa est suivie dans
  .storage/groupexa.originals (clé items) et combinée avec les conditions
  manuelles existantes ; à la déliaison, seule la condition Groupexa est retirée.
* Horaires : seuls les groupes actifs (schedule.is_schedule_active) donnent
  accès aux vues, sections, cartes et entrées du menu latéral. Une bascule
  automatique est planifiée via async_track_point_in_time au prochain changement
  de plage.
"""

from __future__ import annotations

import asyncio
import json
import logging
import unicodedata
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.components.lovelace.const import (
    LOVELACE_DATA,
    MODE_STORAGE,
    ConfigNotFound,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_call_later, async_track_point_in_time
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from homeassistant.util import slugify

from .audit_log import AuditLogger
from .const import (
    BACKUP_DIR,
    BACKUP_KEEP,
    CONF_COLOR,
    CONF_DEFAULT_PANEL,
    CONF_DEFAULT_PANEL_MANAGED,
    CONF_GUEST,
    CONF_ICON,
    CONF_ITEMS,
    CONF_NOTIFICATIONS,
    CONF_PERSONS,
    CONF_PRIORITY,
    CONF_SCHEDULE,
    CONF_SIDEBAR_MANAGED,
    CONF_SIDEBAR_PANELS,
    CONF_USERS,
    CONF_VIEWS,
    DEFAULT_COLOR,
    DEFAULT_DASHBOARD,
    DEFAULT_ICON,
    DEFAULT_PRIORITY,
    DOMAIN,
    EVENT_GROUP_ACTIVATED,
    EVENT_GROUP_DEACTIVATED,
    SIGNAL_SCHEDULE_UPDATED,
    STORAGE_KEY,
    STORAGE_VERSION,
    SYNC_DEBOUNCE_DELAY,
    TOUR_STORAGE_KEY,
    VIEW_SEP,
)
from .invite import InviteManager
from .item_identity import (
    index_view_items,
    is_legacy_index_item_key,
    is_stable_item_key,
    parse_stable_item_key,
    reconcile_item_in_view,
)
from .localization import async_get_labels
from .notifications import normalize_notifications
from .repairs import async_sync_repairs
from .schedule import (
    is_guest_expired,
    is_schedule_active,
    next_schedule_change,
    normalize_guest,
    normalize_schedule,
    parse_guest_expiry,
)
from .sidebar_sync import SidebarSync, list_sidebar_panels
from .user_prefs_sync import UserPrefsSync

_LOGGER = logging.getLogger(__name__)

_MISSING = object()


def normalize_group_name(name: str) -> str:
    """Normalise un nom de groupe (casse, espaces multiples et accents)."""
    collapsed = " ".join(name.strip().split())
    decomposed = unicodedata.normalize("NFKD", collapsed)
    without_accents = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return slugify(without_accents)


def make_view_key(dashboard: str | None, view: str) -> str:
    """Construit la clé d une vue : <dashboard>|<vue>."""
    return f"{dashboard or DEFAULT_DASHBOARD}{VIEW_SEP}{view}"


def split_view_key(key: str) -> tuple[str, str]:
    """Découpe une clé de vue en (dashboard, vue)."""
    dashboard, _, view = key.partition(VIEW_SEP)
    return dashboard or DEFAULT_DASHBOARD, view


def make_item_key(
    dashboard: str | None,
    view: str,
    *,
    section_idx: int | None = None,
    card_idx: int | None = None,
) -> str:
    """Construit la clé d une section ou d une carte."""
    base = make_view_key(dashboard, view)
    if section_idx is not None and card_idx is not None:
        return f"{base}{VIEW_SEP}s:{section_idx}{VIEW_SEP}c:{card_idx}"
    if section_idx is not None:
        return f"{base}{VIEW_SEP}s:{section_idx}"
    if card_idx is not None:
        return f"{base}{VIEW_SEP}c:{card_idx}"
    return base


def parse_item_key(key: str) -> tuple[str, str, int | None, int | None] | None:
    """Découpe une clé d élément en (dashboard, view_ref, section_idx, card_idx)."""
    parts = key.split(VIEW_SEP)
    if len(parts) < 3:
        return None
    dashboard = parts[0] or DEFAULT_DASHBOARD
    view = parts[1]
    section_idx: int | None = None
    card_idx: int | None = None
    for part in parts[2:]:
        if part.startswith("s:") and part[2:].isdigit():
            section_idx = int(part[2:])
        elif part.startswith("c:") and part[2:].isdigit():
            card_idx = int(part[2:])
        else:
            return None
    if section_idx is None and card_idx is None:
        return None
    return dashboard, view, section_idx, card_idx


def _locate_item(
    views: list[Any],
    view_ref_str: str,
    section_idx: int | None,
    card_idx: int | None,
) -> dict[str, Any] | None:
    """Retrouve une section ou une carte dans la liste de vues d un dashboard."""
    found = find_view(views, view_ref_str)
    if found is None:
        return None
    _, view = found
    if section_idx is not None:
        sections = view.get("sections")
        if not isinstance(sections, list) or section_idx >= len(sections):
            return None
        section = sections[section_idx]
        if not isinstance(section, dict):
            return None
        if card_idx is None:
            return section
        cards = section.get("cards")
        if not isinstance(cards, list) or card_idx >= len(cards):
            return None
        card = cards[card_idx]
        return card if isinstance(card, dict) else None
    if card_idx is not None:
        cards = view.get("cards")
        if not isinstance(cards, list) or card_idx >= len(cards):
            return None
        card = cards[card_idx]
        return card if isinstance(card, dict) else None
    return None


def _card_label(card: dict[str, Any], index: int) -> str:
    """Libellé lisible d une carte Lovelace."""
    for field in ("title", "name", "heading", "entity"):
        val = card.get(field)
        if isinstance(val, str) and val.strip():
            return val.strip()
    card_type = card.get("type")
    if isinstance(card_type, str) and card_type.strip():
        return f"{card_type} #{index + 1}"
    return f"Card #{index + 1}"


def _section_label(section: dict[str, Any], index: int) -> str:
    """Libellé lisible d une section Lovelace."""
    title = section.get("title")
    if isinstance(title, str) and title.strip():
        return title.strip()
    cards = section.get("cards")
    if (
        isinstance(cards, list)
        and cards
        and isinstance(cards[0], dict)
        and cards[0].get("type") == "heading"
    ):
        heading = cards[0].get("heading")
        if isinstance(heading, str) and heading.strip():
            return heading.strip()
    return f"Section #{index + 1}"


def view_ref(view: dict[str, Any], index: int) -> str:
    """Identifiant d une vue : son path ou, à défaut, son index."""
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


def _normalize_color(raw: Any) -> str:
    if isinstance(raw, str) and raw.strip():
        val = raw.strip()
        if val.startswith("#") and len(val) in (4, 7):
            return val
    return DEFAULT_COLOR


def _normalize_icon(raw: Any) -> str:
    if isinstance(raw, str) and raw.strip().startswith("mdi:"):
        return raw.strip()
    return DEFAULT_ICON


def entry_settings(entry: ConfigEntry) -> dict[str, Any]:
    """Retourne la configuration effective d un groupe (options > données)."""
    merged = {**entry.data, **entry.options}
    return {
        CONF_USERS: list(merged.get(CONF_USERS) or []),
        CONF_PERSONS: list(merged.get(CONF_PERSONS) or []),
        CONF_VIEWS: list(merged.get(CONF_VIEWS) or []),
        CONF_ITEMS: list(
            dict.fromkeys(str(i) for i in (merged.get(CONF_ITEMS) or []) if i)
        ),
        CONF_SIDEBAR_MANAGED: bool(merged.get(CONF_SIDEBAR_MANAGED, False)),
        CONF_SIDEBAR_PANELS: list(
            dict.fromkeys(str(p) for p in (merged.get(CONF_SIDEBAR_PANELS) or []) if p)
        ),
        CONF_DEFAULT_PANEL_MANAGED: bool(merged.get(CONF_DEFAULT_PANEL_MANAGED, False)),
        CONF_DEFAULT_PANEL: str(merged.get(CONF_DEFAULT_PANEL) or "").strip(),
        CONF_PRIORITY: int(merged.get(CONF_PRIORITY, DEFAULT_PRIORITY)),
        CONF_COLOR: _normalize_color(merged.get(CONF_COLOR)),
        CONF_ICON: _normalize_icon(merged.get(CONF_ICON)),
        CONF_SCHEDULE: normalize_schedule(merged.get(CONF_SCHEDULE)),
        CONF_NOTIFICATIONS: normalize_notifications(merged.get(CONF_NOTIFICATIONS)),
        CONF_GUEST: normalize_guest(merged.get(CONF_GUEST)),
    }


def _strip_condition(conditions: list[Any], target: dict[str, Any] | None) -> list[Any]:
    """Retire au plus une occurrence exacte de target dans conditions."""
    if not isinstance(target, dict):
        return list(conditions)
    removed = False
    out: list[Any] = []
    for cond in conditions:
        if not removed and cond == target:
            removed = True
            continue
        out.append(cond)
    return out


class LovelaceSync:
    """Gestionnaire central : groupes, membres, vues, cartes/sections, sidebar et horaires."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialise le gestionnaire."""
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._originals: dict[str, Any] | None = None
        self._item_originals: dict[str, Any] | None = None
        self._lock = asyncio.Lock()
        self.excluded_entries: set[str] = set()
        self.loaded_entries: set[str] = set()
        self.last_result: dict[str, Any] = {}
        self.last_missing_items: set[str] = set()
        self.sidebar = SidebarSync(hass)
        self.user_prefs = UserPrefsSync(hass)
        self.invites = InviteManager(hass)
        self.audit = AuditLogger(hass)
        self._unsub_schedule: CALLBACK_TYPE | None = None
        self._unsub_debounce: CALLBACK_TYPE | None = None
        self._tour_store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, TOUR_STORAGE_KEY
        )
        self._tour_seen: dict[str, bool] | None = None
        self._last_active_state: dict[str, bool] = {}
        self._handled_guest_expiries: set[tuple[str, str]] = set()
        self._migrating: bool = False

    # ------------------------------------------------------------------ groupes
    @callback
    def group_entries(self) -> list[ConfigEntry]:
        """Retourne toutes les entrées (groupes) configurées et activées."""
        return [
            entry
            for entry in self.hass.config_entries.async_entries(DOMAIN)
            if entry.entry_id not in self.excluded_entries and not entry.disabled_by
        ]

    @callback
    def is_entry_active(self, entry: ConfigEntry, now: datetime | None = None) -> bool:
        """Indique si un groupe est actif (horaires ET mode invité non expiré)."""
        ref = now or dt_util.now()
        settings = entry_settings(entry)
        if is_guest_expired(settings[CONF_GUEST], now=ref):
            return False
        return is_schedule_active(settings[CONF_SCHEDULE], now=ref)

    @callback
    def active_group_entries(self, now: datetime | None = None) -> list[ConfigEntry]:
        """Retourne les groupes actuellement actifs selon leurs horaires et mode invité."""
        ref = now or dt_util.now()
        return [e for e in self.group_entries() if self.is_entry_active(e, now=ref)]

    @callback
    def find_group(self, group: str) -> ConfigEntry | None:
        """Retrouve un groupe par entry_id, titre ou slug normalisé."""
        wanted = group.strip()
        for entry in self.hass.config_entries.async_entries(DOMAIN):
            if wanted in (entry.entry_id, entry.title) or normalize_group_name(
                entry.title
            ) == normalize_group_name(wanted):
                return entry
        return None

    @callback
    def person_for_user(self, user_id: str) -> str | None:
        """Retourne l entité person liée à un utilisateur, si elle existe."""
        for state in self.hass.states.async_all("person"):
            if state.attributes.get("user_id") == user_id:
                return state.entity_id
        return None

    @callback
    def entity_picture_for_user(self, user_id: str) -> str | None:
        """Retourne la photo (entity_picture) de la personne liée à un utilisateur."""
        person = self.person_for_user(user_id)
        if not person:
            return None
        state = self.hass.states.get(person)
        if state is None:
            return None
        pic = state.attributes.get("entity_picture")
        return pic if isinstance(pic, str) and pic else None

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
        """Liste triée des user_id d un groupe (users + persons -> user_id)."""
        settings = entry_settings(entry)
        user_ids = {u for u in settings[CONF_USERS] if isinstance(u, str) and u}
        for person in settings[CONF_PERSONS]:
            if (user_id := self.user_for_person(person)) is not None:
                user_ids.add(user_id)
            else:
                _LOGGER.debug(
                    "Groupe %s : la personne %s n est liée à aucun utilisateur, "
                    "elle ne peut pas être ajoutée à la visibilité d une vue",
                    entry.title,
                    person,
                )
        return sorted(user_ids)

    @callback
    def members(self, entry: ConfigEntry) -> list[dict[str, Any]]:
        """Décrit les membres d un groupe (pour le capteur, la carte et le panneau)."""
        settings = entry_settings(entry)
        result: list[dict[str, Any]] = []
        seen_persons: set[str] = set()
        for person in settings[CONF_PERSONS]:
            seen_persons.add(person)
            state = self.hass.states.get(person)
            pic = (
                state.attributes.get("entity_picture")
                if state and isinstance(state.attributes.get("entity_picture"), str)
                else None
            )
            result.append(
                {
                    "type": "person",
                    "id": person,
                    "name": state.name if state else person,
                    "user_id": self.user_for_person(person),
                    "state": state.state if state else None,
                    "entity_picture": pic,
                }
            )
        for user_id in settings[CONF_USERS]:
            person = self.person_for_user(user_id)
            if person and person in seen_persons:
                continue
            state = self.hass.states.get(person) if person else None
            pic = (
                state.attributes.get("entity_picture")
                if state and isinstance(state.attributes.get("entity_picture"), str)
                else None
            )
            result.append(
                {
                    "type": "user",
                    "id": user_id,
                    "name": state.name if state else user_id,
                    "person": person,
                    "state": state.state if state else None,
                    "entity_picture": pic,
                }
            )
        return result

    # --------------------------------------------------------------- planif
    async def async_is_tour_seen(self, user_id: str | None) -> bool:
        """Indique si l'utilisateur a déjà terminé ou passé la visite guidée."""
        if not user_id:
            return True
        if self._tour_seen is None:
            raw = await self._tour_store.async_load()
            self._tour_seen = (
                dict(raw.get("users", {}))
                if isinstance(raw, dict) and isinstance(raw.get("users"), dict)
                else {}
            )
        return bool(self._tour_seen.get(user_id, False))

    async def async_set_tour_seen(self, user_id: str, seen: bool = True) -> None:
        """Enregistre côté serveur l'état de la visite guidée pour un utilisateur."""
        await self.async_is_tour_seen(user_id)
        assert self._tour_seen is not None
        self._tour_seen[user_id] = bool(seen)
        await self._tour_store.async_save({"users": self._tour_seen})

    @callback
    def cancel_debounce(self) -> None:
        """Annule une resynchronisation groupée en attente."""
        if self._unsub_debounce is not None:
            self._unsub_debounce()
            self._unsub_debounce = None

    @callback
    def request_sync(self, delay: float = SYNC_DEBOUNCE_DELAY) -> None:
        """Regroupe (debounce) plusieurs demandes de resynchronisation rapprochées."""
        self.cancel_debounce()

        @callback
        def _fire(_now: datetime) -> None:
            self._unsub_debounce = None
            self.hass.async_create_task(self.async_sync(), "groupexa_debounced_sync")

        self._unsub_debounce = async_call_later(self.hass, max(0.0, delay), _fire)

    @callback
    def stop_scheduler(self) -> None:
        """Annule les minuteurs de bascule horaire et de debounce."""
        self.cancel_debounce()
        if self._unsub_schedule is not None:
            self._unsub_schedule()
            self._unsub_schedule = None

    @callback
    def reschedule(self) -> datetime | None:
        """Planifie la prochaine resynchronisation sur changement de plage horaire."""
        self.stop_scheduler()
        if not self.loaded_entries:
            return None
        now = dt_util.now()
        candidates: list[datetime] = []
        for entry in self.group_entries():
            settings = entry_settings(entry)
            nxt = next_schedule_change(settings[CONF_SCHEDULE], now=now)
            if nxt is not None:
                candidates.append(nxt)
            exp = parse_guest_expiry(settings[CONF_GUEST])
            if exp is not None and exp > now:
                candidates.append(exp)
        if not candidates:
            return None
        next_dt = min(candidates)

        @callback
        def _on_boundary(_triggered_at: datetime) -> None:
            self._unsub_schedule = None
            if self.loaded_entries:
                self.hass.async_create_task(
                    self.async_sync(), "groupexa_schedule_boundary"
                )

        self._unsub_schedule = async_track_point_in_time(
            self.hass, _on_boundary, next_dt
        )
        return next_dt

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
        """Liste tous les dashboards (storage et YAML) avec vues, sections et cartes."""
        labels = await async_get_labels(self.hass)
        _, item_originals = await self._async_load_originals()

        linked_by_view: dict[str, list[dict[str, str]]] = {}
        linked_by_item: dict[str, list[dict[str, str]]] = {}
        for entry in self.group_entries():
            settings = entry_settings(entry)
            g_meta = {
                "entry_id": entry.entry_id,
                "name": entry.title,
                "color": settings[CONF_COLOR],
                "icon": settings[CONF_ICON],
            }
            for raw_key in settings[CONF_VIEWS]:
                dash, view = split_view_key(raw_key)
                norm = make_view_key(dash, view)
                linked_by_view.setdefault(norm, []).append(g_meta)
            for raw_item in settings[CONF_ITEMS]:
                if is_stable_item_key(raw_item):
                    linked_by_item.setdefault(raw_item, []).append(g_meta)
                else:
                    parsed = parse_item_key(raw_item)
                    if parsed:
                        norm_item = make_item_key(
                            parsed[0],
                            parsed[1],
                            section_idx=parsed[2],
                            card_idx=parsed[3],
                        )
                        linked_by_item.setdefault(norm_item, []).append(g_meta)

        def _has_manual_vis(obj: dict[str, Any], item_key: str) -> bool:
            vis = obj.get("visibility")
            if not isinstance(vis, list) or not vis:
                return False
            last_cond = (item_originals.get(item_key) or {}).get("last_condition")
            remaining = _strip_condition(vis, last_cond)
            return len(remaining) > 0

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

                    indexed = index_view_items(url_path, ref, view)
                    legacy_to_stable = {
                        info["legacy_key"]: skey for skey, info in indexed.items()
                    }
                    sections_out: list[dict[str, Any]] = []
                    for s_idx, sec in enumerate(view.get("sections") or []):
                        if not isinstance(sec, dict):
                            continue
                        legacy_s = make_item_key(url_path, ref, section_idx=s_idx)
                        skey = legacy_to_stable.get(legacy_s, legacy_s)
                        sec_cards: list[dict[str, Any]] = []
                        for c_idx, card in enumerate(sec.get("cards") or []):
                            if not isinstance(card, dict):
                                continue
                            legacy_c = make_item_key(
                                url_path, ref, section_idx=s_idx, card_idx=c_idx
                            )
                            ckey = legacy_to_stable.get(legacy_c, legacy_c)
                            sec_cards.append(
                                {
                                    "key": ckey,
                                    "legacy_key": legacy_c,
                                    "index": c_idx,
                                    "type": str(card.get("type") or "card"),
                                    "title": _card_label(card, c_idx),
                                    "linked_groups": linked_by_item.get(ckey, [])
                                    or linked_by_item.get(legacy_c, []),
                                    "has_manual_visibility": _has_manual_vis(
                                        card, ckey
                                    ),
                                }
                            )
                        sections_out.append(
                            {
                                "key": skey,
                                "legacy_key": legacy_s,
                                "index": s_idx,
                                "title": _section_label(sec, s_idx),
                                "linked_groups": linked_by_item.get(skey, [])
                                or linked_by_item.get(legacy_s, []),
                                "has_manual_visibility": _has_manual_vis(sec, skey),
                                "cards": sec_cards,
                            }
                        )

                    direct_cards: list[dict[str, Any]] = []
                    for c_idx, card in enumerate(view.get("cards") or []):
                        if not isinstance(card, dict):
                            continue
                        legacy_c = make_item_key(url_path, ref, card_idx=c_idx)
                        ckey = legacy_to_stable.get(legacy_c, legacy_c)
                        direct_cards.append(
                            {
                                "key": ckey,
                                "legacy_key": legacy_c,
                                "index": c_idx,
                                "type": str(card.get("type") or "card"),
                                "title": _card_label(card, c_idx),
                                "linked_groups": linked_by_item.get(ckey, [])
                                or linked_by_item.get(legacy_c, []),
                                "has_manual_visibility": _has_manual_vis(card, ckey),
                            }
                        )

                    views_out.append(
                        {
                            "key": vkey,
                            "ref": ref,
                            "title": view.get("title") or ref,
                            "visible_mode": visible_mode,
                            "visible_users": visible_users,
                            "linked_groups": linked_by_view.get(vkey, []),
                            "sections": sections_out,
                            "cards": direct_cards,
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
        """Liste les sauvegardes de dashboards et de menus latéraux."""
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
        """Restaure une sauvegarde de dashboard ou de menu latéral."""
        async with self._lock:
            clean = filename.strip()
            if (
                not clean
                or "/" in clean
                or chr(92) in clean
                or not clean.endswith(".json")
            ):
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="backup_not_found",
                    translation_placeholders={"filename": filename},
                )
            backup_dir = Path(self.hass.config.path(BACKUP_DIR))

            def _read() -> Any:
                resolved_dir = backup_dir.resolve()
                target = (resolved_dir / clean).resolve()
                if target.parent != resolved_dir or not target.is_file():
                    raise FileNotFoundError(clean)
                return json.loads(target.read_text(encoding="utf-8"))

            try:
                raw = await self.hass.async_add_executor_job(_read)
            except FileNotFoundError as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="backup_not_found",
                    translation_placeholders={"filename": filename},
                ) from err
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
    async def _async_load_originals(
        self,
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        if self._originals is None or self._item_originals is None:
            data = await self._store.async_load()
            self._originals = dict((data or {}).get("views", {}))
            self._item_originals = dict((data or {}).get("items", {}))
        return self._originals, self._item_originals

    async def _async_save_originals(self) -> None:
        await self._store.async_save(
            {
                "views": self._originals or {},
                "items": self._item_originals or {},
            }
        )

    async def _async_backup(self, dashboard: str, config: dict[str, Any]) -> str:
        """Sauvegarde la configuration d un dashboard avant écriture."""
        backup_dir = Path(self.hass.config.path(BACKUP_DIR))
        safe = slugify(dashboard) or DEFAULT_DASHBOARD
        stamp = dt_util.now().strftime("%Y%m%d-%H%M%S-%f")
        path = backup_dir / f"{safe}_{stamp}.json"
        payload = {
            "dashboard": dashboard,
            "saved_at": dt_util.now().isoformat(),
            "config": config,
        }

        def _write() -> None:
            backup_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            existing = sorted(backup_dir.glob(f"{safe}_*.json"))
            for old in existing[:-BACKUP_KEEP]:
                old.unlink(missing_ok=True)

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
    def desired_visibility(self, now: datetime | None = None) -> dict[str, set[str]]:
        """Pour chaque vue liée à un groupe, les user_id des groupes actifs."""
        ref_now = now or dt_util.now()
        desired: dict[str, set[str]] = {}
        for entry in self.group_entries():
            settings = entry_settings(entry)
            if not settings[CONF_VIEWS]:
                continue
            active = self.is_entry_active(entry, now=ref_now)
            users = set(self.resolve_user_ids(entry)) if active else set()
            for key in settings[CONF_VIEWS]:
                dashboard, view = split_view_key(key)
                desired.setdefault(make_view_key(dashboard, view), set()).update(users)
        return desired

    @callback
    def desired_item_visibility(
        self, now: datetime | None = None
    ) -> dict[str, set[str]]:
        """Pour chaque section/carte liée à un groupe, les user_id des groupes actifs."""
        ref_now = now or dt_util.now()
        desired: dict[str, set[str]] = {}
        for entry in self.group_entries():
            settings = entry_settings(entry)
            if not settings[CONF_ITEMS]:
                continue
            active = self.is_entry_active(entry, now=ref_now)
            users = set(self.resolve_user_ids(entry)) if active else set()
            for raw_key in settings[CONF_ITEMS]:
                if is_stable_item_key(raw_key):
                    desired.setdefault(raw_key, set()).update(users)
                    continue
                parsed = parse_item_key(raw_key)
                if not parsed:
                    continue
                norm = make_item_key(
                    parsed[0], parsed[1], section_idx=parsed[2], card_idx=parsed[3]
                )
                desired.setdefault(norm, set()).update(users)
        return desired

    async def async_active_admin_ids(self) -> set[str]:
        """Retourne les user_id de tous les administrateurs actifs (hors système)."""
        users = await self.hass.auth.async_get_users()
        return {
            user.id
            for user in users
            if user.is_admin and user.is_active and not user.system_generated
        }

    async def _async_migrate_legacy_item_keys(
        self, item_originals: dict[str, Any]
    ) -> bool:
        """Migre automatiquement les clés d'éléments 0.3.0 (index) vers des empreintes stables."""
        entries = self.group_entries()
        has_legacy = any(
            is_legacy_index_item_key(k)
            for e in entries
            for k in entry_settings(e)[CONF_ITEMS]
        ) or any(is_legacy_index_item_key(k) for k in item_originals)
        if not has_legacy:
            return False

        mapping: dict[str, str] = {}
        for key, dashboard in self._dashboards().items():
            if not self._is_storage(dashboard):
                continue
            url_path = DEFAULT_DASHBOARD if key in (None, DEFAULT_DASHBOARD) else key
            try:
                config = await dashboard.async_load(False)
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug("Migration clés %s ignorée : %s", url_path, err)
                continue
            for idx, view in enumerate(config.get("views") or []):
                if not isinstance(view, dict):
                    continue
                v_ref = view_ref(view, idx)
                for stable_key, info in index_view_items(url_path, v_ref, view).items():
                    mapping[info["legacy_key"]] = stable_key

        if not mapping:
            return False

        migrated_orig = False
        for legacy_k, stable_k in mapping.items():
            if legacy_k in item_originals and stable_k not in item_originals:
                item_originals[stable_k] = item_originals.pop(legacy_k)
                migrated_orig = True

        self._migrating = True
        try:
            for entry in entries:
                items = entry_settings(entry)[CONF_ITEMS]
                new_items = list(dict.fromkeys(mapping.get(k, k) for k in items))
                if new_items != items:
                    self.hass.config_entries.async_update_entry(
                        entry,
                        options={**entry_settings(entry), CONF_ITEMS: new_items},
                    )
                    await self.audit.async_log(
                        "items_migrated",
                        entry.title,
                        details={"count": len(new_items)},
                    )
        finally:
            self._migrating = False
        return migrated_orig

    async def _async_replace_reconciled_key(self, old_key: str, new_key: str) -> None:
        """Met à jour les groupes qui référençaient une ancienne empreinte réconciliée."""
        self._migrating = True
        try:
            for entry in self.group_entries():
                items = entry_settings(entry)[CONF_ITEMS]
                if old_key in items:
                    updated = list(
                        dict.fromkeys(new_key if k == old_key else k for k in items)
                    )
                    self.hass.config_entries.async_update_entry(
                        entry,
                        options={**entry_settings(entry), CONF_ITEMS: updated},
                    )
        finally:
            self._migrating = False

    async def async_sync(self) -> dict[str, Any]:
        """Recalcule la visibilité des vues, sections/cartes et menus latéraux."""
        from .admin_group import async_get_admin_manager

        admin_manager = async_get_admin_manager(self.hass)
        if admin_manager is not None:
            await admin_manager.async_update_members()
        expired_to_delete: list[ConfigEntry] = []
        async with self._lock:
            now = dt_util.now()
            for entry in list(self.group_entries()):
                guest = entry_settings(entry)[CONF_GUEST]
                if is_guest_expired(guest, now=now):
                    if guest["auto_delete"]:
                        expired_to_delete.append(entry)
                    else:
                        token = (entry.entry_id, str(guest.get("expires_at") or ""))
                        if token not in self._handled_guest_expiries:
                            self._handled_guest_expiries.add(token)
                            await self.invites.async_cleanup_group_guests(
                                entry.entry_id
                            )
                            await self.audit.async_log(
                                "guest_expired_deactivated",
                                entry.title,
                                details={"expires_at": guest.get("expires_at")},
                            )
                            persistent_notification.async_create(
                                self.hass,
                                f"Le groupe invité « {entry.title} » a expiré et a été désactivé.",
                                title="Groupexa — Invité expiré",
                                notification_id=f"groupexa_guest_expired_{entry.entry_id}",
                            )
            if not expired_to_delete:
                return await self._async_sync_locked()

        for entry in expired_to_delete:
            guest = entry_settings(entry)[CONF_GUEST]
            await self.invites.async_cleanup_group_guests(entry.entry_id)
            await self.audit.async_log(
                "guest_expired_deleted",
                entry.title,
                details={"expires_at": guest.get("expires_at")},
            )
            persistent_notification.async_create(
                self.hass,
                f"Le groupe invité « {entry.title} » a expiré et a été supprimé automatiquement.",
                title="Groupexa — Invité expiré",
                notification_id=f"groupexa_guest_expired_{entry.entry_id}",
            )
            await self.hass.config_entries.async_remove(entry.entry_id)

        async with self._lock:
            return await self._async_sync_locked()

    async def _async_sync_locked(self) -> dict[str, Any]:
        now = dt_util.now()
        originals, item_originals = await self._async_load_originals()
        originals_changed = await self._async_migrate_legacy_item_keys(item_originals)
        desired = self.desired_visibility(now=now)
        desired_items = self.desired_item_visibility(now=now)
        admin_ids = await self.async_active_admin_ids()
        result: dict[str, Any] = {
            "updated": [],
            "restored": [],
            "unchanged": [],
            "updated_items": [],
            "restored_items": [],
            "unchanged_items": [],
            "missing_items": [],
            "warnings": [],
            "skipped": [],
            "backups": [],
        }

        views_by_dash: dict[str, set[str]] = {}
        for key in set(desired) | set(originals):
            dashboard, view = split_view_key(key)
            views_by_dash.setdefault(dashboard, set()).add(view)

        items_by_dash: dict[str, set[str]] = {}
        for ikey in set(desired_items) | set(item_originals):
            stable = parse_stable_item_key(ikey)
            if stable:
                items_by_dash.setdefault(stable[0], set()).add(ikey)
                continue
            parsed = parse_item_key(ikey)
            if parsed:
                items_by_dash.setdefault(parsed[0], set()).add(ikey)

        all_dashboards = sorted(set(views_by_dash) | set(items_by_dash))

        for dashboard_path in all_dashboards:
            dash_obj = self._get_dashboard(dashboard_path)
            if dash_obj is None:
                result["skipped"].append(
                    {"dashboard": dashboard_path, "reason": "dashboard_introuvable"}
                )
                continue
            if not self._is_storage(dash_obj):
                result["skipped"].append(
                    {"dashboard": dashboard_path, "reason": "mode_yaml"}
                )
                _LOGGER.warning(
                    "Dashboard %s en mode YAML : "
                    "Groupexa ne peut pas modifier ses vues ou cartes",
                    dashboard_path,
                )
                continue
            try:
                config = await dash_obj.async_load(False)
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

            # --- 1. Vues ---
            for ref in sorted(views_by_dash.get(dashboard_path, set())):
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
                _, view_obj = found
                current = view_obj.get("visible", _MISSING)

                if key in desired:
                    if key not in originals:
                        originals[key] = (
                            {"present": False}
                            if current is _MISSING
                            else {"present": True, "value": deepcopy(current)}
                        )
                        originals_changed = True
                    target: Any = [
                        {"user": uid} for uid in sorted(desired[key] | admin_ids)
                    ]
                    if current is not _MISSING and current == target:
                        result["unchanged"].append(key)
                        continue
                    view_obj["visible"] = target
                    changed = True
                    result["updated"].append(key)
                elif key in originals:
                    original = originals.pop(key)
                    originals_changed = True
                    if original.get("present"):
                        if current is not _MISSING and current == original.get("value"):
                            continue
                        view_obj["visible"] = deepcopy(original.get("value"))
                    else:
                        if current is _MISSING:
                            continue
                        view_obj.pop("visible", None)
                    changed = True
                    result["restored"].append(key)

            # --- 2. Sections et cartes (repérage stable + réconciliation tolérante) ---
            indexed_views: dict[str, dict[str, dict[str, Any]]] = {}
            for ikey in sorted(items_by_dash.get(dashboard_path, set())):
                stable = parse_stable_item_key(ikey)
                obj: dict[str, Any] | None = None
                effective_key = ikey
                matched_sig: dict[str, Any] | None = None

                if stable:
                    _, v_ref, _, _ = stable
                    if v_ref not in indexed_views:
                        v_found = find_view(new_views, v_ref)
                        indexed_views[v_ref] = (
                            index_view_items(dashboard_path, v_ref, v_found[1])
                            if v_found is not None
                            else {}
                        )
                    prev_meta = item_originals.get(ikey)
                    reconciled = reconcile_item_in_view(
                        ikey,
                        indexed_views[v_ref],
                        stored_meta=prev_meta,
                        last_condition=(prev_meta or {}).get("last_condition"),
                    )
                    if reconciled is not None:
                        effective_key, info = reconciled
                        obj = info["obj"]
                        matched_sig = info["sig"]
                        if effective_key != ikey:
                            if ikey in item_originals:
                                item_originals[effective_key] = item_originals.pop(ikey)
                                originals_changed = True
                            if ikey in desired_items:
                                desired_items[effective_key] = desired_items.pop(ikey)
                            await self._async_replace_reconciled_key(
                                ikey, effective_key
                            )
                else:
                    parsed = parse_item_key(ikey)
                    if parsed:
                        _, v_ref, s_idx, c_idx = parsed
                        obj = _locate_item(new_views, v_ref, s_idx, c_idx)

                if obj is None:
                    if effective_key in desired_items:
                        result["missing_items"].append(effective_key)
                    elif effective_key in item_originals:
                        item_originals.pop(effective_key, None)
                        originals_changed = True
                    continue

                raw_vis = obj.get("visibility", _MISSING)
                current_list = list(raw_vis) if isinstance(raw_vis, list) else []

                if effective_key in desired_items:
                    prev_meta = item_originals.get(effective_key)
                    if prev_meta is None:
                        prev_meta = {
                            "present": raw_vis is not _MISSING,
                            "original": (
                                deepcopy(raw_vis) if raw_vis is not _MISSING else None
                            ),
                            "last_condition": None,
                        }
                    if matched_sig is not None:
                        prev_meta["sig"] = matched_sig
                    manual_conds = _strip_condition(
                        current_list, prev_meta.get("last_condition")
                    )
                    if any(
                        isinstance(c, dict) and c.get("condition") == "user"
                        for c in manual_conds
                    ):
                        result["warnings"].append(
                            {"item": effective_key, "reason": "manual_user_condition"}
                        )
                    new_cond = {
                        "condition": "user",
                        "users": sorted(desired_items[effective_key] | admin_ids),
                    }
                    new_vis = [*manual_conds, new_cond]
                    prev_meta["last_condition"] = deepcopy(new_cond)
                    item_originals[effective_key] = prev_meta
                    originals_changed = True

                    if raw_vis is not _MISSING and raw_vis == new_vis:
                        result["unchanged_items"].append(effective_key)
                        continue
                    obj["visibility"] = new_vis
                    changed = True
                    result["updated_items"].append(effective_key)
                elif effective_key in item_originals:
                    meta = item_originals.pop(effective_key)
                    originals_changed = True
                    remaining = _strip_condition(
                        current_list, meta.get("last_condition")
                    )
                    if remaining:
                        if raw_vis != remaining:
                            obj["visibility"] = remaining
                            changed = True
                            result["restored_items"].append(effective_key)
                    elif meta.get("present"):
                        orig_val = deepcopy(meta.get("original"))
                        if raw_vis != orig_val:
                            obj["visibility"] = orig_val
                            changed = True
                            result["restored_items"].append(effective_key)
                    else:
                        if raw_vis is not _MISSING:
                            obj.pop("visibility", None)
                            changed = True
                            result["restored_items"].append(effective_key)

            if changed and new_config != config:
                backup = await self._async_backup(dashboard_path, config)
                result["backups"].append(backup)
                try:
                    await dash_obj.async_save(new_config)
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
            self.active_group_entries(now=now), self.resolve_user_ids
        )
        result["sidebar"] = sidebar_result
        result["backups"].extend(sidebar_result["backups"])

        user_prefs_result = await self.user_prefs.async_sync(
            self.active_group_entries(now=now), self.resolve_user_ids
        )
        result["user_prefs"] = user_prefs_result
        result["backups"].extend(user_prefs_result["backups"])

        for entry in self.group_entries():
            now_active = self.is_entry_active(entry, now=now)
            prev_active = self._last_active_state.get(entry.entry_id)
            self._last_active_state[entry.entry_id] = now_active
            if prev_active is not None and prev_active != now_active:
                self.hass.bus.async_fire(
                    EVENT_GROUP_ACTIVATED if now_active else EVENT_GROUP_DEACTIVATED,
                    {
                        "group": entry.title,
                        "entry_id": entry.entry_id,
                        "person": None,
                        "user_id": None,
                    },
                )

        self.last_missing_items = set(result["missing_items"])
        await async_sync_repairs(self.hass, self, result)

        self.reschedule()
        async_dispatcher_send(self.hass, SIGNAL_SCHEDULE_UPDATED)

        self.last_result = result
        return result

    # -------------------------------------------------------------- aperçu user
    async def async_preview_user(self, user_id: str) -> dict[str, Any]:
        """Calcule côté serveur (lecture seule) ce qu un utilisateur voit réellement."""
        now = dt_util.now()
        user = await self.hass.auth.async_get_user(user_id)
        if user is None or user.system_generated:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="user_not_found",
                translation_placeholders={"user": user_id},
            )

        is_admin = bool(user.is_admin)
        active_groups: list[dict[str, Any]] = []
        inactive_groups: list[dict[str, Any]] = []
        for entry in sorted(self.group_entries(), key=lambda e: e.title.lower()):
            if user.id not in self.resolve_user_ids(entry):
                continue
            settings = entry_settings(entry)
            schedule = settings[CONF_SCHEDULE]
            active = self.is_entry_active(entry, now=now)
            nxt = next_schedule_change(schedule, now=now)
            info = {
                "entry_id": entry.entry_id,
                "name": entry.title,
                "color": settings[CONF_COLOR],
                "icon": settings[CONF_ICON],
                "schedule_enabled": schedule["enabled"],
                "next_change": nxt.isoformat() if nxt else None,
            }
            if active:
                active_groups.append(info)
            else:
                inactive_groups.append(info)

        desired_views = self.desired_visibility(now=now)
        desired_items = self.desired_item_visibility(now=now)
        dashboards = await self.async_list_dashboards()

        dashboards_out: list[dict[str, Any]] = []
        for dash in dashboards:
            views_out: list[dict[str, Any]] = []
            for view in dash["views"]:
                vkey = view["key"]
                if is_admin:
                    v_visible = True
                elif vkey in desired_views:
                    v_visible = user.id in desired_views[vkey]
                elif view["visible_mode"] == "none":
                    v_visible = False
                elif view["visible_mode"] == "users":
                    v_visible = user.id in view["visible_users"]
                else:
                    v_visible = True

                sections_out: list[dict[str, Any]] = []
                for sec in view.get("sections") or []:
                    skey = sec["key"]
                    s_visible = (
                        True
                        if is_admin
                        else (
                            user.id in desired_items[skey]
                            if skey in desired_items
                            else True
                        )
                    )
                    cards_out = [
                        {
                            "key": c["key"],
                            "title": c["title"],
                            "type": c["type"],
                            "visible": (
                                True
                                if is_admin
                                else (
                                    user.id in desired_items[c["key"]]
                                    if c["key"] in desired_items
                                    else True
                                )
                            ),
                            "managed": c["key"] in desired_items,
                        }
                        for c in (sec.get("cards") or [])
                    ]
                    sections_out.append(
                        {
                            "key": skey,
                            "title": sec["title"],
                            "visible": s_visible,
                            "managed": skey in desired_items,
                            "cards": cards_out,
                        }
                    )

                direct_cards_out = [
                    {
                        "key": c["key"],
                        "title": c["title"],
                        "type": c["type"],
                        "visible": (
                            True
                            if is_admin
                            else (
                                user.id in desired_items[c["key"]]
                                if c["key"] in desired_items
                                else True
                            )
                        ),
                        "managed": c["key"] in desired_items,
                    }
                    for c in (view.get("cards") or [])
                ]

                views_out.append(
                    {
                        "key": vkey,
                        "ref": view["ref"],
                        "title": view["title"],
                        "visible": v_visible,
                        "managed": vkey in desired_views,
                        "sections": sections_out,
                        "cards": direct_cards_out,
                    }
                )
            dashboards_out.append(
                {
                    "url_path": dash["url_path"],
                    "title": dash["title"],
                    "mode": dash["mode"],
                    "editable": dash["editable"],
                    "views": views_out,
                }
            )

        desired_sidebar = await self.sidebar.async_desired_sidebar(
            self.active_group_entries(now=now), self.resolve_user_ids
        )
        sidebar_managed = (not is_admin) and (user.id in desired_sidebar)
        allowed_sidebar = desired_sidebar.get(user.id, set())
        sidebar_out: list[dict[str, Any]] = []
        for panel in list_sidebar_panels(self.hass):
            if is_admin:
                p_visible = True
            elif panel["require_admin"]:
                p_visible = False
            elif sidebar_managed:
                p_visible = panel["url_path"] in allowed_sidebar
            else:
                p_visible = True
            sidebar_out.append(
                {
                    "url_path": panel["url_path"],
                    "title": panel["title"],
                    "icon": panel["icon"],
                    "require_admin": panel["require_admin"],
                    "visible": p_visible,
                }
            )

        all_groups = [
            *({**g, "active": True} for g in active_groups),
            *({**g, "active": False} for g in inactive_groups),
        ]
        return {
            "user": {
                "id": user.id,
                "name": user.name or user.id,
                "is_admin": is_admin,
                "is_owner": user.is_owner,
                "entity_picture": self.entity_picture_for_user(user.id),
            },
            "is_admin": is_admin,
            "groups": all_groups,
            "active_groups": active_groups,
            "inactive_groups": inactive_groups,
            "dashboards": dashboards_out,
            "sidebar": {
                "managed": sidebar_managed,
                "panels": sidebar_out,
            },
            "sidebar_managed": sidebar_managed,
            "sidebar_panels": sidebar_out,
        }
