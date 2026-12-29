"""Gestion des horaires récurrents et périodes datées d'activation d'un groupe."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import Any

from homeassistant.util import dt as dt_util


def default_schedule() -> dict[str, Any]:
    """Retourne un planning désactivé (groupe toujours actif)."""
    return {
        "enabled": False,
        "start_date": None,
        "end_date": None,
        "windows": [],
    }


def _parse_hhmm(raw: Any) -> time | None:
    if not isinstance(raw, str):
        return None
    parts = raw.strip().split(":")
    if len(parts) < 2:
        return None
    try:
        hour = int(parts[0])
        minute = int(parts[1])
        if 0 <= hour <= 23 and 0 <= minute <= 59:
            return time(hour, minute)
    except ValueError:
        return None
    return None


def _parse_bound(
    raw: Any, *, end_of_day: bool, tz: Any | None = None
) -> datetime | None:
    """Parse une date YYYY-MM-DD ou un horodatage ISO dans le fuseau cible."""
    if not isinstance(raw, str) or not raw.strip():
        return None
    text = raw.strip()
    tz = tz or dt_util.get_default_time_zone()
    if len(text) == 10 and text[4] == "-" and text[7] == "-":
        try:
            year, month, day = (int(p) for p in text.split("-"))
            if end_of_day:
                return datetime(year, month, day, 23, 59, 59, tzinfo=tz)
            return datetime(year, month, day, 0, 0, 0, tzinfo=tz)
        except ValueError:
            return None
    parsed = dt_util.parse_datetime(text)
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=tz)
    return parsed.astimezone(tz)


def normalize_schedule(raw: Any) -> dict[str, Any]:
    """Normalise la structure d'horaires d'un groupe."""
    if not isinstance(raw, dict):
        return default_schedule()
    enabled = bool(raw.get("enabled", False))
    start_date = (
        str(raw["start_date"]).strip()
        if isinstance(raw.get("start_date"), str) and raw["start_date"].strip()
        else None
    )
    end_date = (
        str(raw["end_date"]).strip()
        if isinstance(raw.get("end_date"), str) and raw["end_date"].strip()
        else None
    )
    windows: list[dict[str, Any]] = []
    for win in raw.get("windows") or []:
        if not isinstance(win, dict):
            continue
        start_t = _parse_hhmm(win.get("start"))
        end_t = _parse_hhmm(win.get("end"))
        if start_t is None or end_t is None or start_t == end_t:
            continue
        days = sorted(
            {
                int(d)
                for d in (win.get("days") or [])
                if isinstance(d, int) and 0 <= d <= 6
            }
        )
        if not days:
            continue
        windows.append(
            {
                "days": days,
                "start": f"{start_t.hour:02d}:{start_t.minute:02d}",
                "end": f"{end_t.hour:02d}:{end_t.minute:02d}",
            }
        )
    return {
        "enabled": enabled,
        "start_date": start_date,
        "end_date": end_date,
        "windows": windows,
    }


def _in_windows(windows: list[dict[str, Any]], now: datetime) -> bool:
    if not windows:
        return True
    cur_day = now.weekday()
    prev_day = (cur_day - 1) % 7
    cur_time = now.time().replace(second=0, microsecond=0)
    for win in windows:
        days = win["days"]
        start_t = _parse_hhmm(win["start"])
        end_t = _parse_hhmm(win["end"])
        if start_t is None or end_t is None:
            continue
        if start_t < end_t:
            if cur_day in days and start_t <= cur_time < end_t:
                return True
        else:
            # Plage à cheval sur minuit (ex. 22:00 -> 06:00).
            if (cur_day in days and cur_time >= start_t) or (
                prev_day in days and cur_time < end_t
            ):
                return True
    return False


def is_schedule_active(raw: Any, now: datetime | None = None) -> bool:
    """Indique si le groupe est actif à l'instant now (fuseau de HA)."""
    schedule = normalize_schedule(raw)
    if not schedule["enabled"]:
        return True

    current = now if now is not None else dt_util.now()
    tz = current.tzinfo or dt_util.get_default_time_zone()
    if current.tzinfo is None:
        current = current.replace(tzinfo=tz)

    start_dt = _parse_bound(schedule["start_date"], end_of_day=False, tz=tz)
    if start_dt is not None and current < start_dt:
        return False

    end_dt = _parse_bound(schedule["end_date"], end_of_day=True, tz=tz)
    if end_dt is not None and current > end_dt:
        return False

    return _in_windows(schedule["windows"], current)


def next_schedule_change(raw: Any, now: datetime | None = None) -> datetime | None:
    """Retourne le prochain instant où l'état d'activité peut changer."""
    schedule = normalize_schedule(raw)
    if not schedule["enabled"]:
        return None

    current = now if now is not None else dt_util.now()
    tz = current.tzinfo or dt_util.get_default_time_zone()
    if current.tzinfo is None:
        current = current.replace(tzinfo=tz)

    candidates: list[datetime] = []

    start_dt = _parse_bound(schedule["start_date"], end_of_day=False, tz=tz)
    if start_dt is not None and start_dt > current:
        candidates.append(start_dt)

    end_dt = _parse_bound(schedule["end_date"], end_of_day=True, tz=tz)
    if end_dt is not None:
        after_end = end_dt + timedelta(seconds=1)
        if after_end > current:
            candidates.append(after_end)
        elif current > end_dt:
            # Période définitivement terminée.
            return None

    windows = schedule["windows"]
    if windows:
        base_date = current.date()
        for offset in range(8):
            day_date = base_date + timedelta(days=offset)
            wd = day_date.weekday()
            for win in windows:
                start_t = _parse_hhmm(win["start"])
                end_t = _parse_hhmm(win["end"])
                if start_t is None or end_t is None:
                    continue
                if wd in win["days"]:
                    s_dt = datetime.combine(day_date, start_t, tzinfo=tz)
                    if s_dt > current:
                        candidates.append(s_dt)
                    if start_t < end_t:
                        e_dt = datetime.combine(day_date, end_t, tzinfo=tz)
                        if e_dt > current:
                            candidates.append(e_dt)
                    else:
                        e_dt = datetime.combine(
                            day_date + timedelta(days=1), end_t, tzinfo=tz
                        )
                        if e_dt > current:
                            candidates.append(e_dt)
                elif start_t > end_t and ((wd - 1) % 7) in win["days"]:
                    e_dt = datetime.combine(day_date, end_t, tzinfo=tz)
                    if e_dt > current:
                        candidates.append(e_dt)

    if not candidates:
        return None
    return min(candidates)


def default_guest() -> dict[str, Any]:
    """Retourne un mode invité temporaire désactivé."""
    return {
        "enabled": False,
        "expires_at": None,
        "auto_delete": True,
    }


def normalize_guest(raw: Any) -> dict[str, Any]:
    """Normalise la configuration du mode invité temporaire."""
    if not isinstance(raw, dict):
        return default_guest()
    enabled = bool(raw.get("enabled", False))
    expires_at = (
        str(raw["expires_at"]).strip()
        if isinstance(raw.get("expires_at"), str) and raw["expires_at"].strip()
        else None
    )
    auto_delete = bool(raw.get("auto_delete", True))
    return {
        "enabled": enabled,
        "expires_at": expires_at,
        "auto_delete": auto_delete,
    }


def parse_guest_expiry(raw: Any, *, tz: Any | None = None) -> datetime | None:
    """Parse la date/heure d'expiration d'un groupe invité dans le fuseau de HA."""
    guest = normalize_guest(raw)
    if not guest["enabled"] or not guest["expires_at"]:
        return None
    target_tz = tz or dt_util.get_default_time_zone()
    parsed = dt_util.parse_datetime(guest["expires_at"])
    if parsed is None:
        return _parse_bound(guest["expires_at"], end_of_day=True, tz=target_tz)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=target_tz)
    return parsed.astimezone(target_tz)


def is_guest_expired(raw: Any, now: datetime | None = None) -> bool:
    """Indique si un groupe invité a atteint ou dépassé sa date/heure de fin."""
    current = now if now is not None else dt_util.now()
    tz = current.tzinfo or dt_util.get_default_time_zone()
    if current.tzinfo is None:
        current = current.replace(tzinfo=tz)
    exp = parse_guest_expiry(raw, tz=tz)
    if exp is None:
        return False
    return current >= exp
