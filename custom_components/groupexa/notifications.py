"""Notifications par groupe Groupexa (service groupexa.notify + règles arrivée/départ)."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import slugify

from .const import CONF_NOTIFICATIONS, CONF_PERSONS, CONF_USERS

_LOGGER = logging.getLogger(__name__)


def default_notifications() -> dict[str, Any]:
    """Configuration par défaut des notifications d'un groupe."""
    return {
        "on_arrive": False,
        "on_leave": False,
        "target_groups": [],
        "notify_services": [],
        "message_arrive": "",
        "message_leave": "",
    }


def normalize_notifications(raw: Any) -> dict[str, Any]:
    """Normalise la configuration de notifications d'un groupe."""
    if not isinstance(raw, dict):
        return default_notifications()
    targets = list(
        dict.fromkeys(
            str(g).strip()
            for g in (raw.get("target_groups") or [])
            if isinstance(g, str) and g.strip()
        )
    )
    services = list(
        dict.fromkeys(
            str(s).strip()
            for s in (raw.get("notify_services") or [])
            if isinstance(s, str) and s.strip()
        )
    )
    return {
        "on_arrive": bool(raw.get("on_arrive", False)),
        "on_leave": bool(raw.get("on_leave", False)),
        "target_groups": targets,
        "notify_services": services,
        "message_arrive": (
            str(raw.get("message_arrive") or "").strip()
            if isinstance(raw.get("message_arrive"), str)
            else ""
        ),
        "message_leave": (
            str(raw.get("message_leave") or "").strip()
            if isinstance(raw.get("message_leave"), str)
            else ""
        ),
    }


def list_notify_services(hass: HomeAssistant) -> list[str]:
    """Liste les services notify.* disponibles dans Home Assistant."""
    services = hass.services.async_services().get("notify", {})
    return sorted(f"notify.{name}" for name in services if name != "send_message")


def resolve_group_notify_services(
    hass: HomeAssistant,
    entry: ConfigEntry,
    manager: Any,
    explicit_override: list[str] | None = None,
) -> list[str]:
    """Résout les services notify.* cibles pour un groupe.

    1. Si explicit_override est fourni, l'utilise en priorité.
    2. Si le groupe a des notify_services configurés, les utilise.
    3. Sinon, découvre automatiquement les services notify.mobile_app_* des membres
       via user -> person -> device_trackers -> device_registry -> slugify(device.name).
    """
    available = set(hass.services.async_services().get("notify", {}).keys())

    def _clean(items: list[str]) -> list[str]:
        out: list[str] = []
        for raw in items:
            svc = raw.strip()
            if svc.startswith("notify."):
                svc = svc.split(".", 1)[1]
            if svc and svc in available and svc not in out:
                out.append(svc)
        return out

    if explicit_override:
        return _clean(explicit_override)

    from .lovelace_sync import entry_settings

    settings = entry_settings(entry)
    configured = settings[CONF_NOTIFICATIONS].get("notify_services") or []
    if configured:
        return _clean(configured)

    # Découverte automatique mobile_app_* via person -> device_trackers -> device_registry
    person_ids: set[str] = set(settings[CONF_PERSONS])
    for uid in settings[CONF_USERS]:
        p = manager.person_for_user(uid)
        if p:
            person_ids.add(p)

    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)
    discovered: list[str] = []

    for person_id in sorted(person_ids):
        state = hass.states.get(person_id)
        if state is None:
            continue
        trackers: list[str] = []
        src = state.attributes.get("source")
        if isinstance(src, str) and src:
            trackers.append(src)
        for tr in state.attributes.get("device_trackers") or []:
            if isinstance(tr, str) and tr and tr not in trackers:
                trackers.append(tr)

        for tracker_id in trackers:
            ent = ent_reg.async_get(tracker_id)
            candidates: list[str] = []
            if ent is not None and ent.device_id:
                dev = dev_reg.async_get(ent.device_id)
                if dev is not None:
                    for raw_name in (dev.name_by_user, dev.name):
                        if raw_name:
                            candidates.append(f"mobile_app_{slugify(raw_name)}")
            if "." in tracker_id:
                candidates.append(f"mobile_app_{tracker_id.split('.', 1)[1]}")

            for cand in candidates:
                if cand in available and cand not in discovered:
                    discovered.append(cand)

    return discovered


async def async_send_group_notification(
    hass: HomeAssistant,
    entry: ConfigEntry,
    manager: Any,
    *,
    message: str,
    title: str | None = None,
    data: dict[str, Any] | None = None,
    notify_services: list[str] | None = None,
) -> dict[str, Any]:
    """Envoie une notification aux services résolus pour un groupe."""
    targets = resolve_group_notify_services(
        hass, entry, manager, explicit_override=notify_services
    )
    sent: list[str] = []
    failed: list[dict[str, str]] = []
    payload: dict[str, Any] = {"message": message}
    if title:
        payload["title"] = title
    if data:
        payload["data"] = data

    for svc_name in targets:
        try:
            await hass.services.async_call(
                "notify", svc_name, dict(payload), blocking=True
            )
            sent.append(f"notify.{svc_name}")
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Échec notify.%s : %s", svc_name, err)
            failed.append({"service": f"notify.{svc_name}", "error": str(err)})

    return {"group": entry.title, "sent": sent, "failed": failed}
