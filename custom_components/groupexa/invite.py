"""Liens d'invitation sécurisés pour le mode invité Groupexa.

Mesures de sécurité :
- Génération réservée aux administrateurs (WS require_admin).
- Jeton aléatoire 256 bits (secrets.token_urlsafe(32)), stocké uniquement sous
  forme de condensat SHA-256 dans .storage/groupexa.invites (jamais en clair,
  jamais écrit dans les logs).
- Usage unique (marqué utilisé de façon atomique avant création du compte),
  expiration courte configurable (défaut 48 h, max 7 j) et révocation immédiate.
- Vue HTTP publique (/api/groupexa/invite/{token}, requires_auth=False) protégée
  par limitation de débit par IP (10 requêtes / 15 min -> HTTP 429).
- Crée exclusivement un utilisateur NON administrateur (groupe system-users,
  provider homeassistant) avec politique minimale de mot de passe (>= 10 car.,
  au moins une lettre et un chiffre), option local_only, ajouté au groupe invité.
- À l'expiration du groupe invité, le compte créé est désactivé (ou supprimé si
  delete_user_on_expiry=True) et les liens en attente sont révoqués.
"""

from __future__ import annotations

import hashlib
import html
import logging
import re
import secrets
import time
from datetime import timedelta
from typing import Any

from aiohttp import web
from homeassistant.auth.const import GROUP_ID_USER
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

_LOGGER = logging.getLogger(__name__)

from .const import (
    CONF_USERS,
    DOMAIN,
    INVITE_DEFAULT_TTL_HOURS,
    INVITE_MAX_TTL_HOURS,
    INVITE_RATE_LIMIT_MAX,
    INVITE_RATE_LIMIT_WINDOW_S,
    INVITE_URL_PREFIX,
    INVITES_STORAGE_KEY,
    STORAGE_VERSION,
)

_USERNAME_RE = re.compile(r"^[a-zA-Z0-9._-]{3,32}$")
_HAS_LETTER_RE = re.compile(r"[A-Za-z]")
_HAS_DIGIT_RE = re.compile(r"[0-9]")


def hash_invite_token(token: str) -> str:
    """Condensat SHA-256 d'un jeton d'invitation (le jeton en clair n'est jamais stocké)."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def validate_password(password: str) -> str | None:
    """Vérifie la politique minimale de mot de passe. Retourne une clé d'erreur ou None."""
    if not isinstance(password, str) or len(password) < 10:
        return "password_too_short"
    if not _HAS_LETTER_RE.search(password) or not _HAS_DIGIT_RE.search(password):
        return "password_weak"
    return None


class InviteManager:
    """Gère le cycle de vie des liens d'invitation sécurisés."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, INVITES_STORAGE_KEY
        )
        self._invites: dict[str, dict[str, Any]] | None = None
        self._rate_hits: dict[str, list[float]] = {}

    async def _async_load(self) -> dict[str, dict[str, Any]]:
        if self._invites is None:
            raw = await self._store.async_load()
            if isinstance(raw, dict) and isinstance(raw.get("invites"), dict):
                self._invites = dict(raw["invites"])
            else:
                self._invites = {}
        return self._invites

    async def _async_save(self) -> None:
        if self._invites is not None:
            await self._store.async_save({"invites": self._invites})

    def check_rate_limit(self, client_ip: str) -> bool:
        """Retourne True si l'IP est autorisée, False si la limite est dépassée."""
        now = time.monotonic()
        cutoff = now - INVITE_RATE_LIMIT_WINDOW_S
        hits = [t for t in self._rate_hits.get(client_ip, []) if t > cutoff]
        if len(hits) >= INVITE_RATE_LIMIT_MAX:
            self._rate_hits[client_ip] = hits
            return False
        hits.append(now)
        self._rate_hits[client_ip] = hits
        return True

    async def async_create_invite(
        self,
        entry_id: str,
        *,
        ttl_hours: int = INVITE_DEFAULT_TTL_HOURS,
        local_only: bool = True,
        delete_user_on_expiry: bool = False,
        created_by: str | None = None,
    ) -> dict[str, Any]:
        """Crée un lien d'invitation à usage unique (retourne le jeton UNE seule fois)."""
        invites = await self._async_load()
        ttl = max(1, min(int(ttl_hours), INVITE_MAX_TTL_HOURS))
        token = secrets.token_urlsafe(32)
        token_hash = hash_invite_token(token)
        invite_id = secrets.token_hex(8)
        now = dt_util.now()
        expires_at = (now + timedelta(hours=ttl)).isoformat()

        record: dict[str, Any] = {
            "invite_id": invite_id,
            "entry_id": entry_id,
            "created_at": now.isoformat(),
            "expires_at": expires_at,
            "created_by": created_by,
            "local_only": bool(local_only),
            "delete_user_on_expiry": bool(delete_user_on_expiry),
            "used": False,
            "revoked": False,
            "used_at": None,
            "created_user_id": None,
        }
        invites[token_hash] = record
        await self._async_save()
        return {
            "invite_id": invite_id,
            "entry_id": entry_id,
            "url_path": f"{INVITE_URL_PREFIX}/{token}",
            "token": token,
            "expires_at": expires_at,
            "local_only": record["local_only"],
            "delete_user_on_expiry": record["delete_user_on_expiry"],
        }

    async def async_list_invites(
        self, entry_id: str | None = None
    ) -> list[dict[str, Any]]:
        """Liste les métadonnées des invitations (jamais de jeton ni de condensat)."""
        invites = await self._async_load()
        now = dt_util.now()
        out: list[dict[str, Any]] = []
        for rec in invites.values():
            if entry_id is not None and rec.get("entry_id") != entry_id:
                continue
            exp = dt_util.parse_datetime(str(rec.get("expires_at") or ""))
            expired = bool(exp is not None and now >= exp)
            out.append(
                {
                    "invite_id": rec["invite_id"],
                    "entry_id": rec["entry_id"],
                    "created_at": rec["created_at"],
                    "expires_at": rec["expires_at"],
                    "local_only": rec.get("local_only", True),
                    "delete_user_on_expiry": rec.get("delete_user_on_expiry", False),
                    "used": bool(rec.get("used")),
                    "revoked": bool(rec.get("revoked")),
                    "expired": expired,
                    "created_user_id": rec.get("created_user_id"),
                }
            )
        out.sort(key=lambda x: x["created_at"], reverse=True)
        return out

    async def async_revoke_invite(self, invite_id: str) -> bool:
        """Révoque un lien d'invitation par son identifiant public."""
        invites = await self._async_load()
        for rec in invites.values():
            if rec.get("invite_id") == invite_id:
                rec["revoked"] = True
                await self._async_save()
                return True
        return False

    async def _async_lookup_valid(
        self, token: str
    ) -> tuple[str, dict[str, Any]] | None:
        if not token or len(token) < 20:
            return None
        invites = await self._async_load()
        token_hash = hash_invite_token(token)
        rec = invites.get(token_hash)
        if rec is None or rec.get("used") or rec.get("revoked"):
            return None
        exp = dt_util.parse_datetime(str(rec.get("expires_at") or ""))
        if exp is None or dt_util.now() >= exp:
            return None
        entry = self.hass.config_entries.async_get_entry(rec["entry_id"])
        if entry is None or entry.domain != DOMAIN:
            return None
        return token_hash, rec

    async def async_redeem(
        self,
        token: str,
        *,
        display_name: str,
        username: str,
        password: str,
    ) -> dict[str, Any]:
        """Consomme un jeton valide et crée un utilisateur HA non-admin dans le groupe."""
        found = await self._async_lookup_valid(token)
        if found is None:
            raise ValueError("invalid_or_expired_token")
        _, rec = found

        clean_name = display_name.strip()
        clean_user = username.strip().lower()
        if not clean_name or len(clean_name) > 64:
            raise ValueError("invalid_name")
        if not _USERNAME_RE.match(clean_user):
            raise ValueError("invalid_username")
        if err := validate_password(password):
            raise ValueError(err)

        provider = next(
            (p for p in self.hass.auth.auth_providers if p.type == "homeassistant"),
            None,
        )
        if provider is None:
            raise RuntimeError("homeassistant_auth_provider_unavailable")

        rec["used"] = True
        rec["used_at"] = dt_util.now().isoformat()
        await self._async_save()

        user = None
        auth_added = False
        try:
            # Créer le login d'abord : un nom déjà pris échoue avant tout compte.
            await provider.async_add_auth(clean_user, password)  # type: ignore[attr-defined]
            auth_added = True
            user = await self.hass.auth.async_create_user(
                clean_name,
                group_ids=[GROUP_ID_USER],
                local_only=bool(rec.get("local_only", True)),
            )
            creds = await provider.async_get_or_create_credentials(
                {"username": clean_user}
            )
            await self.hass.auth.async_link_user(user, creds)
        except Exception:
            # Ne pas laisser un compte orphelin ni un login créé par cette tentative.
            if user is not None and not user.is_owner:
                try:
                    await self.hass.auth.async_remove_user(user)
                except Exception:
                    _LOGGER.exception(
                        "Impossible de supprimer l'utilisateur créé par une invitation échouée"
                    )
            elif user is not None:
                try:
                    await self.hass.auth.async_deactivate_user(user)
                except Exception:
                    _LOGGER.exception(
                        "Impossible de désactiver l'utilisateur créé par une invitation échouée"
                    )
            if auth_added:
                try:
                    await provider.async_remove_auth(clean_user)  # type: ignore[attr-defined]
                except Exception:
                    _LOGGER.exception(
                        "Impossible de supprimer le login créé par une invitation échouée"
                    )
            rec["used"] = False
            rec["used_at"] = None
            await self._async_save()
            raise

        rec["created_user_id"] = user.id
        await self._async_save()

        entry = self.hass.config_entries.async_get_entry(rec["entry_id"])
        if entry is not None and not entry.data.get("admin_group"):
            from .lovelace_sync import entry_settings

            settings = entry_settings(entry)
            users = list(dict.fromkeys([*settings[CONF_USERS], user.id]))
            self.hass.config_entries.async_update_entry(
                entry, options={**settings, CONF_USERS: users}
            )
            manager = self.hass.data.get(DOMAIN)
            if manager is not None:
                await manager.audit.async_log(
                    "invite_redeemed",
                    entry.title,
                    details={"user_id": user.id, "local_only": rec["local_only"]},
                )
        return {"user_id": user.id, "name": clean_name, "entry_id": rec["entry_id"]}

    async def async_cleanup_group_guests(self, entry_id: str) -> list[str]:
        """À l'expiration d'un groupe invité : désactive/supprime les comptes créés et révoque les liens."""
        invites = await self._async_load()
        affected: list[str] = []
        changed = False
        for rec in invites.values():
            if rec.get("entry_id") != entry_id:
                continue
            if not rec.get("used") and not rec.get("revoked"):
                rec["revoked"] = True
                changed = True
            uid = rec.get("created_user_id")
            if isinstance(uid, str) and uid:
                user = await self.hass.auth.async_get_user(uid)
                if user is not None and not user.is_admin:
                    if rec.get("delete_user_on_expiry"):
                        await self.hass.auth.async_remove_user(user)
                    elif user.is_active:
                        await self.hass.auth.async_update_user(user, is_active=False)
                    affected.append(uid)
        if changed:
            await self._async_save()
        return affected


def _render_invite_html(
    *,
    group_name: str = "",
    error: str = "",
    success: bool = False,
    is_fr: bool = True,
) -> str:
    title = "Invitation Groupexa" if is_fr else "Groupexa Invitation"
    if success:
        body = (
            f"<h2>{'Compte créé' if is_fr else 'Account created'}</h2>"
            f"<p>{'Votre compte invité est prêt. Vous pouvez maintenant vous connecter à Home Assistant.' if is_fr else 'Your guest account is ready. You can now sign in to Home Assistant.'}</p>"
            f"<p><a href='/'>{'Aller à Home Assistant' if is_fr else 'Go to Home Assistant'}</a></p>"
        )
    else:
        err_html = f"<div class='err'>{html.escape(error)}</div>" if error else ""
        body = f"""
          <h2>{html.escape(title)} — {html.escape(group_name)}</h2>
          <p>{"Créez votre compte invité (accès standard non administrateur)." if is_fr else "Create your guest account (standard non-admin access)."}</p>
          {err_html}
          <form method="post">
            <label>{"Nom affiché" if is_fr else "Display name"}<input name="name" required maxlength="64" /></label>
            <label>{"Identifiant (3-32 car.)" if is_fr else "Username (3-32 chars)"}<input name="username" required pattern="[A-Za-z0-9._-]{{3,32}}" /></label>
            <label>{"Mot de passe (10+ car., lettres et chiffres)" if is_fr else "Password (10+ chars, letters & digits)"}<input type="password" name="password" required minlength="10" /></label>
            <button type="submit">{"Créer mon compte" if is_fr else "Create my account"}</button>
          </form>
        """
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<style>
  body {{ font-family: system-ui, sans-serif; background: #f5f7fa; color: #1f2937; display: flex; justify-content: center; padding: 32px 16px; margin: 0; }}
  .box {{ background: #fff; padding: 24px; border-radius: 14px; max-width: 420px; width: 100%; box-shadow: 0 4px 20px rgba(0,0,0,0.08); }}
  label {{ display: block; font-size: 13px; font-weight: 600; margin: 12px 0 4px; }}
  input {{ width: 100%; padding: 9px 10px; border-radius: 8px; border: 1px solid #cbd5e1; box-sizing: border-box; margin-top: 4px; }}
  button {{ margin-top: 16px; width: 100%; padding: 10px; border: 0; border-radius: 8px; background: #03a9f4; color: #fff; font-weight: 600; cursor: pointer; }}
  .err {{ background: #fee2e2; color: #991b1b; padding: 10px; border-radius: 8px; margin-bottom: 12px; font-size: 13px; }}
</style></head><body><div class="box">{body}</div></body></html>"""


class GroupexaInviteView(HomeAssistantView):
    """Vue HTTP publique (rate-limitée) pour accepter un lien d'invitation."""

    url = f"{INVITE_URL_PREFIX}/{{token}}"
    name = "api:groupexa:invite"
    requires_auth = False

    def __init__(self, manager: Any) -> None:
        self._manager = manager

    async def get(self, request: web.Request, token: str) -> web.Response:
        ip = request.remote or "unknown"
        if not self._manager.invites.check_rate_limit(ip):
            return web.Response(status=429, text="Too many requests")
        is_fr = "fr" in (request.headers.get("Accept-Language") or "fr").lower()
        found = await self._manager.invites._async_lookup_valid(token)
        if found is None:
            return web.Response(status=410, text="Invalid or expired invitation")
        _, rec = found
        entry = self._manager.hass.config_entries.async_get_entry(rec["entry_id"])
        group_name = entry.title if entry else ""
        return web.Response(
            text=_render_invite_html(group_name=group_name, is_fr=is_fr),
            content_type="text/html",
        )

    async def post(self, request: web.Request, token: str) -> web.Response:
        ip = request.remote or "unknown"
        if not self._manager.invites.check_rate_limit(ip):
            return web.Response(status=429, text="Too many requests")
        is_fr = "fr" in (request.headers.get("Accept-Language") or "fr").lower()
        data = await request.post()
        try:
            await self._manager.invites.async_redeem(
                token,
                display_name=str(data.get("name") or ""),
                username=str(data.get("username") or ""),
                password=str(data.get("password") or ""),
            )
        except ValueError as err:
            code = str(err)
            if code == "invalid_or_expired_token":
                return web.Response(status=410, text="Invalid or expired invitation")
            return web.Response(
                status=400,
                text=_render_invite_html(error=code, is_fr=is_fr),
                content_type="text/html",
            )
        except Exception as err:  # noqa: BLE001
            return web.Response(
                status=400,
                text=_render_invite_html(error=str(err), is_fr=is_fr),
                content_type="text/html",
            )
        return web.Response(
            text=_render_invite_html(success=True, is_fr=is_fr),
            content_type="text/html",
        )
