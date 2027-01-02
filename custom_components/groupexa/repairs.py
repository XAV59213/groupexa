"""Gestion des problèmes et flux de réparation dans le registre Réparations HA."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Any

try:
    import probatio as vol
except ImportError:  # pragma: no cover
    import voluptuous as vol  # type: ignore[no-redef]
from homeassistant.components.repairs import RepairsFlow

if TYPE_CHECKING:
    from homeassistant.components.repairs import RepairsFlowResult
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from .const import (
    CONF_DEFAULT_PANEL_MANAGED,
    CONF_ITEMS,
    CONF_PERSONS,
    CONF_SIDEBAR_MANAGED,
    CONF_VIEWS,
    DOMAIN,
)
from .item_identity import parse_stable_item_key


def _short_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:10]


class GroupexaRepairFlow(RepairsFlow):
    """Flux de réparation simple : délier une vue, un élément ou un dashboard YAML."""

    def __init__(self, issue_id: str, data: dict[str, Any] | None) -> None:
        self._issue_id = issue_id
        self._data = data or {}

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        return await self.async_step_confirm(user_input)

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> RepairsFlowResult:
        if user_input is not None:
            kind = self._data.get("kind")
            entry_id = self._data.get("entry_id")
            entry = (
                self.hass.config_entries.async_get_entry(entry_id)
                if isinstance(entry_id, str)
                else None
            )
            if entry is not None:
                from .lovelace_sync import entry_settings

                opts = dict(entry_settings(entry))
                if kind == "missing_view":
                    target = self._data.get("view_key")
                    opts[CONF_VIEWS] = [
                        v for v in (opts.get(CONF_VIEWS) or []) if v != target
                    ]
                elif kind == "missing_item":
                    target = self._data.get("item_key")
                    opts[CONF_ITEMS] = [
                        i for i in (opts.get(CONF_ITEMS) or []) if i != target
                    ]
                elif kind == "yaml_dashboard":
                    dash = self._data.get("dashboard")
                    opts[CONF_VIEWS] = [
                        v
                        for v in (opts.get(CONF_VIEWS) or [])
                        if not str(v).startswith(f"{dash}|")
                    ]
                    opts[CONF_ITEMS] = [
                        i
                        for i in (opts.get(CONF_ITEMS) or [])
                        if not str(i).startswith(f"{dash}|")
                    ]
                self.hass.config_entries.async_update_entry(entry, options=opts)
            ir.async_delete_issue(self.hass, DOMAIN, self._issue_id)
            return self.async_create_entry(title="", data={})

        return self.async_show_form(
            step_id="confirm",
            data_schema=vol.Schema({}),
            description_placeholders={
                "group": str(self._data.get("group", "")),
                "target": str(self._data.get("target", "")),
            },
        )


async def async_create_fix_flow(
    hass: HomeAssistant,
    issue_id: str,
    data: dict[str, str | int | float | None] | None,
) -> RepairsFlow:
    """Crée le flux de réparation pour un problème Groupexa."""
    return GroupexaRepairFlow(issue_id, dict(data) if data else None)


async def async_sync_repairs(
    hass: HomeAssistant,
    manager: Any,
    sync_report: dict[str, Any],
) -> None:
    """Crée les problèmes actifs et supprime ceux qui sont résolus."""
    from .lovelace_sync import entry_settings, make_view_key, split_view_key

    active_ids: set[str] = set()
    entries = manager.group_entries()

    # 1. Vues ou dashboards manquants / YAML
    skipped_views: set[str] = set()
    yaml_dashboards: set[str] = set()
    for item in sync_report.get("skipped") or []:
        reason = item.get("reason")
        if reason == "mode_yaml" and item.get("dashboard"):
            yaml_dashboards.add(str(item["dashboard"]))
        elif reason in ("vue_introuvable", "dashboard_introuvable"):
            if item.get("view") and item.get("dashboard"):
                skipped_views.add(
                    make_view_key(str(item["dashboard"]), str(item["view"]))
                )
            elif item.get("view"):
                skipped_views.add(str(item["view"]))
            elif item.get("dashboard"):
                skipped_views.add(f"{item['dashboard']}|*")

    missing_items = set(sync_report.get("missing_items") or [])

    for entry in entries:
        settings = entry_settings(entry)
        # Vues manquantes ou YAML
        for raw_view in settings[CONF_VIEWS]:
            dash, ref = split_view_key(raw_view)
            norm = make_view_key(dash, ref)
            if dash in yaml_dashboards:
                iid = f"yaml_dashboard_{entry.entry_id}_{_short_hash(dash)}"
                active_ids.add(iid)
                ir.async_create_issue(
                    hass,
                    DOMAIN,
                    iid,
                    is_fixable=True,
                    severity=ir.IssueSeverity.WARNING,
                    translation_key="yaml_dashboard",
                    translation_placeholders={"group": entry.title, "dashboard": dash},
                    data={
                        "kind": "yaml_dashboard",
                        "entry_id": entry.entry_id,
                        "group": entry.title,
                        "dashboard": dash,
                        "target": dash,
                    },
                )
            elif norm in skipped_views or f"{dash}|*" in skipped_views:
                iid = f"missing_view_{entry.entry_id}_{_short_hash(norm)}"
                active_ids.add(iid)
                ir.async_create_issue(
                    hass,
                    DOMAIN,
                    iid,
                    is_fixable=True,
                    severity=ir.IssueSeverity.WARNING,
                    translation_key="missing_view",
                    translation_placeholders={"group": entry.title, "view": norm},
                    data={
                        "kind": "missing_view",
                        "entry_id": entry.entry_id,
                        "group": entry.title,
                        "view_key": raw_view,
                        "target": norm,
                    },
                )

        # Cartes/sections introuvables
        for item_key in settings[CONF_ITEMS]:
            parsed = parse_stable_item_key(item_key)
            if parsed and parsed[0] in yaml_dashboards:
                iid = f"yaml_dashboard_{entry.entry_id}_{_short_hash(parsed[0])}"
                active_ids.add(iid)
                ir.async_create_issue(
                    hass,
                    DOMAIN,
                    iid,
                    is_fixable=True,
                    severity=ir.IssueSeverity.WARNING,
                    translation_key="yaml_dashboard",
                    translation_placeholders={
                        "group": entry.title,
                        "dashboard": parsed[0],
                    },
                    data={
                        "kind": "yaml_dashboard",
                        "entry_id": entry.entry_id,
                        "group": entry.title,
                        "dashboard": parsed[0],
                        "target": parsed[0],
                    },
                )
            elif item_key in missing_items:
                iid = f"missing_item_{entry.entry_id}_{_short_hash(item_key)}"
                active_ids.add(iid)
                ir.async_create_issue(
                    hass,
                    DOMAIN,
                    iid,
                    is_fixable=True,
                    severity=ir.IssueSeverity.WARNING,
                    translation_key="missing_item",
                    translation_placeholders={"group": entry.title, "item": item_key},
                    data={
                        "kind": "missing_item",
                        "entry_id": entry.entry_id,
                        "group": entry.title,
                        "item_key": item_key,
                        "target": item_key,
                    },
                )

        # Personnes sans user_id : l'alerte ne concerne que les réglages liés aux comptes.
        # Un groupe utilisé uniquement pour la présence n'a pas besoin de compte.
        manages_accounts = bool(
            settings[CONF_VIEWS]
            or settings[CONF_ITEMS]
            or settings[CONF_SIDEBAR_MANAGED]
            or settings[CONF_DEFAULT_PANEL_MANAGED]
        )
        for person_id in settings[CONF_PERSONS]:
            if manager.user_for_person(person_id) is None:
                iid = f"person_no_user_{entry.entry_id}_{_short_hash(person_id)}"
                if not manages_accounts:
                    ir.async_delete_issue(hass, DOMAIN, iid)
                    continue
                active_ids.add(iid)
                ir.async_create_issue(
                    hass,
                    DOMAIN,
                    iid,
                    is_fixable=False,
                    severity=ir.IssueSeverity.WARNING,
                    translation_key="person_no_user",
                    translation_placeholders={
                        "group": entry.title,
                        "person": person_id,
                    },
                )

    # Conditions manuelles user en conflit
    for warn in sync_report.get("warnings") or []:
        if warn.get("reason") == "manual_user_condition" and warn.get("item"):
            item_key = str(warn["item"])
            iid = f"manual_user_condition_{_short_hash(item_key)}"
            active_ids.add(iid)
            ir.async_create_issue(
                hass,
                DOMAIN,
                iid,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="manual_user_condition",
                translation_placeholders={"item": item_key},
            )

    # Nettoyage des issues résolues
    registry = ir.async_get(hass)
    for domain, issue_id in list(registry.issues):
        if domain == DOMAIN and issue_id not in active_ids:
            ir.async_delete_issue(hass, DOMAIN, issue_id)
