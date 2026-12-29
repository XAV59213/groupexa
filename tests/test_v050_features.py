"""Tests des fonctionnalités Groupexa 0.5.0 (default_panel, invitations sécurisées, règles groupées, move, historique, carte)."""

from __future__ import annotations

import json
import logging
from datetime import timedelta
from pathlib import Path

import pytest
from homeassistant.auth.const import GROUP_ID_USER
from homeassistant.components.frontend import storage as frontend_storage
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.groupexa.const import (
    BACKUP_DIR,
    CONF_DEFAULT_PANEL,
    CONF_DEFAULT_PANEL_MANAGED,
    CONF_GUEST,
    CONF_NAME,
    CONF_PRIORITY,
    CONF_USERS,
    CONF_VIEWS,
    DOMAIN,
    FRONTEND_CORE_KEY,
    INVITE_RATE_LIMIT_MAX,
)
from custom_components.groupexa.invite import hash_invite_token, validate_password

from .conftest import setup_lovelace


async def _add_group(
    hass: HomeAssistant,
    name: str,
    *,
    users: list[str] | None = None,
    views: list[str] | None = None,
    default_panel_managed: bool = False,
    default_panel: str = "",
    priority: int = 100,
    guest: dict | None = None,
) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=name,
        unique_id=name.lower().replace(" ", "_"),
        data={CONF_NAME: name},
        options={
            CONF_USERS: users or [],
            CONF_VIEWS: views or [],
            CONF_DEFAULT_PANEL_MANAGED: default_panel_managed,
            CONF_DEFAULT_PANEL: default_panel,
            CONF_PRIORITY: priority,
            CONF_GUEST: guest
            or {"enabled": False, "expires_at": None, "auto_delete": False},
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_default_panel_priority_backup_restore_and_admin_excluded(
    hass: HomeAssistant,
    lovelace_storage,
    hass_admin_user,
) -> None:
    """core.default_panel respecte la priorité, sauvegarde/restaure, et ne touche jamais un admin."""
    await setup_lovelace(hass)
    bob = await hass.auth.async_create_user("Bob", group_ids=[GROUP_ID_USER])

    # Valeur initiale pour Bob et pour l'admin
    bob_store = await frontend_storage.async_user_store(hass, bob.id)
    await bob_store.async_set_item(FRONTEND_CORE_KEY, {"default_panel": "map"})
    admin_store = await frontend_storage.async_user_store(hass, hass_admin_user.id)
    await admin_store.async_set_item(FRONTEND_CORE_KEY, {"default_panel": "lovelace"})

    e_low = await _add_group(
        hass,
        "Basse prio",
        users=[bob.id, hass_admin_user.id],
        default_panel_managed=True,
        default_panel="energy",
        priority=50,
    )
    e_high = await _add_group(
        hass,
        "Haute prio",
        users=[bob.id],
        default_panel_managed=True,
        default_panel="lovelace-jardin",
        priority=10,
    )

    # Bob reçoit le panel du groupe de plus haute priorité (10 < 50), l'admin reste intact
    assert bob_store.data[FRONTEND_CORE_KEY]["default_panel"] == "lovelace-jardin"
    assert admin_store.data[FRONTEND_CORE_KEY]["default_panel"] == "lovelace"

    # Une sauvegarde core_*.json a bien été créée
    backups = list(Path(hass.config.path(BACKUP_DIR)).glob("core_*.json"))
    assert len(backups) >= 1

    # Suppression des deux groupes -> restauration de "map" pour Bob
    await hass.config_entries.async_remove(e_high.entry_id)
    await hass.config_entries.async_remove(e_low.entry_id)
    await hass.async_block_till_done()
    assert bob_store.data[FRONTEND_CORE_KEY]["default_panel"] == "map"


async def test_invite_security_lifecycle_and_rate_limit(
    hass: HomeAssistant,
    lovelace_storage,
    hass_ws_client,
    hass_admin_user,
    hass_read_only_access_token,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Sécurité complète des liens d'invitation : non-admin refusé, hachage SHA-256, usage unique, révocation, expiration, rate-limit, aucune fuite log."""
    await setup_lovelace(hass)
    guest_entry = await _add_group(hass, "Invités week-end")
    manager = hass.data[DOMAIN]

    # 1. Non-admin ne peut pas générer de lien
    client_user = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    await client_user.send_json(
        {"id": 1, "type": f"{DOMAIN}/invite/create", "entry_id": guest_entry.entry_id}
    )
    resp = await client_user.receive_json()
    assert resp["success"] is False
    assert resp["error"]["code"] == "unauthorized"

    # 2. Admin génère un lien fort
    caplog.set_level(logging.DEBUG, logger="custom_components.groupexa")
    client_admin = await hass_ws_client(hass)
    await client_admin.send_json(
        {
            "id": 2,
            "type": f"{DOMAIN}/invite/create",
            "entry_id": guest_entry.entry_id,
            "ttl_hours": 24,
            "local_only": True,
            "delete_user_on_expiry": False,
        }
    )
    resp = await client_admin.receive_json()
    assert resp["success"] is True
    inv = resp["result"]["invite"]
    token = inv["token"]
    assert len(token) >= 40

    # Le jeton en clair n'est ni dans la liste, ni dans le stockage (seul le hash SHA-256 y est), ni dans les logs
    await client_admin.send_json({"id": 3, "type": f"{DOMAIN}/invite/list"})
    list_resp = await client_admin.receive_json()
    assert token not in json.dumps(list_resp)
    stored = await manager.invites._async_load()
    assert hash_invite_token(token) in stored
    assert token not in json.dumps(stored)
    groupexa_logs = "\n".join(
        r.getMessage()
        for r in caplog.records
        if r.name.startswith("custom_components.groupexa")
    )
    assert token not in groupexa_logs
    assert token not in json.dumps(await manager.audit.async_list())

    # 3. Mot de passe faible refusé
    assert validate_password("short") == "password_too_short"
    assert validate_password("onlylettersonly") == "password_weak"
    with pytest.raises(ValueError, match="password_too_short"):
        await manager.invites.async_redeem(
            token, display_name="Paul", username="paul_guest", password="123"
        )

    # 4. Utilisation valide -> crée un utilisateur NON-admin local_only dans le groupe
    redeemed = await manager.invites.async_redeem(
        token,
        display_name="Paul Invité",
        username="paul_guest",
        password="SuperPassword2026!",
    )
    created_user = await hass.auth.async_get_user(redeemed["user_id"])
    assert created_user is not None
    assert created_user.is_admin is False
    assert created_user.local_only is True
    assert created_user.is_active is True
    updated_entry = hass.config_entries.async_get_entry(guest_entry.entry_id)
    assert created_user.id in updated_entry.options[CONF_USERS]
    groupexa_logs = "\n".join(
        r.getMessage()
        for r in caplog.records
        if r.name.startswith("custom_components.groupexa")
    )
    assert token not in groupexa_logs

    # 5. Réutilisation du même jeton -> refusée
    with pytest.raises(ValueError, match="invalid_or_expired_token"):
        await manager.invites.async_redeem(
            token,
            display_name="Intrus",
            username="intrus2",
            password="SuperPassword2026!",
        )

    # 6. Lien révoqué -> refusé
    inv2 = await manager.invites.async_create_invite(guest_entry.entry_id, ttl_hours=12)
    assert await manager.invites.async_revoke_invite(inv2["invite_id"]) is True
    with pytest.raises(ValueError, match="invalid_or_expired_token"):
        await manager.invites.async_redeem(
            inv2["token"],
            display_name="Revoked",
            username="revoked_u",
            password="SuperPassword2026!",
        )

    # 7. Lien expiré -> refusé
    inv3 = await manager.invites.async_create_invite(guest_entry.entry_id, ttl_hours=1)
    stored[hash_invite_token(inv3["token"])]["expires_at"] = (
        dt_util.now() - timedelta(minutes=5)
    ).isoformat()
    with pytest.raises(ValueError, match="invalid_or_expired_token"):
        await manager.invites.async_redeem(
            inv3["token"],
            display_name="Expired",
            username="expired_u",
            password="SuperPassword2026!",
        )

    # 8. Rate-limit anti brute-force
    ip = "198.51.100.42"
    for _ in range(INVITE_RATE_LIMIT_MAX):
        assert manager.invites.check_rate_limit(ip) is True
    assert manager.invites.check_rate_limit(ip) is False

    # 9. À l'expiration du groupe invité -> compte désactivé
    past = (dt_util.now() - timedelta(minutes=1)).isoformat()
    hass.config_entries.async_update_entry(
        updated_entry,
        options={
            **updated_entry.options,
            CONF_GUEST: {"enabled": True, "expires_at": past, "auto_delete": False},
        },
    )
    await hass.async_block_till_done()
    await manager.async_sync()
    refreshed_user = await hass.auth.async_get_user(created_user.id)
    assert refreshed_user is not None
    assert refreshed_user.is_active is False


async def test_ws_bulk_apply_move_member_and_history(
    hass: HomeAssistant,
    lovelace_storage,
    hass_ws_client,
    hass_admin_user,
) -> None:
    """Règles groupées (dry_run + apply), déplacement de membre et historique 24h/7j."""
    await setup_lovelace(hass)
    u1 = await hass.auth.async_create_user("Alice", group_ids=[GROUP_ID_USER])
    e1 = await _add_group(hass, "Famille", users=[u1.id])
    e2 = await _add_group(hass, "Amis")

    client = await hass_ws_client(hass)

    # 1. Bulk dry_run ne modifie rien
    await client.send_json(
        {
            "id": 10,
            "type": f"{DOMAIN}/bulk/apply",
            "entry_ids": [e1.entry_id, e2.entry_id],
            "target_type": "views",
            "action": "add",
            "values": ["lovelace|jardin"],
            "dry_run": True,
        }
    )
    r_dry = await client.receive_json()
    assert r_dry["success"] is True
    assert r_dry["result"]["changed_count"] == 2
    assert hass.config_entries.async_get_entry(e1.entry_id).options[CONF_VIEWS] == []

    # 2. Bulk apply applique aux 2 groupes
    await client.send_json(
        {
            "id": 11,
            "type": f"{DOMAIN}/bulk/apply",
            "entry_ids": [e1.entry_id, e2.entry_id],
            "target_type": "views",
            "action": "add",
            "values": ["lovelace|jardin"],
            "dry_run": False,
        }
    )
    r_app = await client.receive_json()
    assert r_app["success"] is True
    assert (
        "lovelace|jardin"
        in hass.config_entries.async_get_entry(e1.entry_id).options[CONF_VIEWS]
    )
    assert (
        "lovelace|jardin"
        in hass.config_entries.async_get_entry(e2.entry_id).options[CONF_VIEWS]
    )

    # 3. Déplacement d'Alice de Famille -> Amis
    await client.send_json(
        {
            "id": 12,
            "type": f"{DOMAIN}/member/move",
            "member": u1.id,
            "from_entry_id": e1.entry_id,
            "to_entry_id": e2.entry_id,
        }
    )
    r_mv = await client.receive_json()
    assert r_mv["success"] is True
    assert (
        u1.id
        not in hass.config_entries.async_get_entry(e1.entry_id).options[CONF_USERS]
    )
    assert u1.id in hass.config_entries.async_get_entry(e2.entry_id).options[CONF_USERS]

    # 4. Retrait d'Alice de Amis (to_entry_id=None)
    await client.send_json(
        {
            "id": 13,
            "type": f"{DOMAIN}/member/move",
            "member": u1.id,
            "from_entry_id": e2.entry_id,
            "to_entry_id": None,
        }
    )
    r_rm = await client.receive_json()
    assert r_rm["success"] is True
    assert (
        u1.id
        not in hass.config_entries.async_get_entry(e2.entry_id).options[CONF_USERS]
    )

    # 5. Historique 24h et 7j (repli gracieux sans recorder)
    for idx, rng in enumerate(("24h", "7d"), start=20):
        await client.send_json({"id": idx, "type": f"{DOMAIN}/history", "range": rng})
        r_h = await client.receive_json()
        assert r_h["success"] is True
        assert r_h["result"]["range"] == rng
        assert len(r_h["result"]["series"]) == 3  # + groupe Administrateurs


def test_frontend_v050_card_modes_and_templates() -> None:
    """Vérifie les nouveaux modes de la carte (timeline/zones) et les 12 modèles du panneau."""
    fe = Path("custom_components/groupexa/frontend")
    card_src = (fe / "groupexa-card.js").read_text(encoding="utf-8")
    panel_src = (fe / "groupexa-panel.js").read_text(encoding="utf-8")
    tr = json.loads((fe / "translations.json").read_text(encoding="utf-8"))

    # Parité FR/EN stricte
    assert set(tr["fr"]) == set(tr["en"])

    # Carte : timeline + zones + API standard history/period (zéro WS admin)
    assert '"timeline"' in card_src
    assert '"zones"' in card_src
    assert "history/period/" in card_src
    assert "groupexa/" not in card_src

    # Panneau : 12 modèles de Xavier + disconnectedCallback
    for key in (
        "tpl_family",
        "tpl_friends",
        "tpl_neighbor",
        "tpl_doctor",
        "tpl_cleaner",
        "tpl_nurse",
        "tpl_gardener",
        "tpl_guest",
        "tpl_tablets",
        "tpl_car",
        "tpl_technical",
        "tpl_custom",
    ):
        assert key in panel_src
        assert key in tr["fr"] and key in tr["en"]
    assert "disconnectedCallback()" in panel_src
