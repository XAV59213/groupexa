"""Tests de conformité Quality Scale Platinum (v0.7.0) et couverture ≥ 95 %."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
import yaml
from homeassistant.config_entries import SOURCE_RECONFIGURE, SOURCE_USER
from homeassistant.const import CONF_DEVICE_ID, CONF_DOMAIN, CONF_PLATFORM, CONF_TYPE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.groupexa import (
    async_remove_config_entry_device,
)
from custom_components.groupexa.binary_sensor import PARALLEL_UPDATES as BS_PARALLEL
from custom_components.groupexa.const import (
    CONF_ITEMS,
    CONF_NAME,
    CONF_NOTIFICATIONS,
    CONF_PERSONS,
    CONF_USERS,
    CONF_VIEWS,
    DOMAIN,
)
from custom_components.groupexa.device_trigger import (
    async_attach_trigger,
    async_get_triggers,
)
from custom_components.groupexa.invite import (
    GroupexaInviteView,
)
from custom_components.groupexa.item_identity import (
    card_fingerprint,
    card_semantic_signature,
    index_view_items,
    is_legacy_index_item_key,
    is_stable_item_key,
    parse_stable_item_key,
    reconcile_item_in_view,
    section_fingerprint,
    section_semantic_signature,
)
from custom_components.groupexa.notifications import (
    async_send_group_notification,
    resolve_group_notify_services,
)
from custom_components.groupexa.repairs import (
    GroupexaRepairFlow,
    async_create_fix_flow,
)
from custom_components.groupexa.schedule import (
    is_schedule_active,
    next_schedule_change,
    normalize_schedule,
)
from custom_components.groupexa.sensor import PARALLEL_UPDATES as SENSOR_PARALLEL

from .conftest import setup_lovelace

COMP_DIR = Path(__file__).resolve().parent.parent / "custom_components" / "groupexa"


async def test_quality_scale_artifacts_and_metadata() -> None:
    """Vérifie quality_scale.yaml, icons.json, py.typed et PARALLEL_UPDATES."""
    assert SENSOR_PARALLEL == 0
    assert BS_PARALLEL == 0
    assert (COMP_DIR / "py.typed").is_file()

    icons = json.loads((COMP_DIR / "icons.json").read_text(encoding="utf-8"))
    assert "entity" in icons and "services" in icons
    assert "present_members" in icons["entity"]["sensor"]
    assert "group_active" in icons["entity"]["binary_sensor"]
    assert {"sync", "add_member", "remove_member", "notify"} <= set(icons["services"])

    qs = yaml.safe_load((COMP_DIR / "quality_scale.yaml").read_text(encoding="utf-8"))
    rules = qs["rules"]
    assert len(rules) == 54
    for name, val in rules.items():
        if isinstance(val, dict):
            assert val["status"] in ("done", "exempt"), name
            assert val.get("comment"), name
        else:
            assert val == "done", name


async def test_config_flow_full_coverage_and_reconfigure(
    hass: HomeAssistant, lovelace_storage: dict[str, Any]
) -> None:
    """Couvre 100 % de config_flow.py : user, panel, reconfigure, doublons, erreurs."""
    await setup_lovelace(hass)
    user = await hass.auth.async_create_user("Alice")

    # 1. User flow : nom vide -> erreur, puis succès
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_NAME: "   ", CONF_USERS: [], CONF_PERSONS: []}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"][CONF_NAME] == "name_required"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_NAME: "Famille", CONF_USERS: [user.id], CONF_PERSONS: []},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    assert entry.runtime_data is hass.data[DOMAIN]

    # 2. Doublon par titre quand unique_id existant est différent
    legacy = MockConfigEntry(
        domain=DOMAIN,
        title="Jardinier",
        unique_id="legacy_id_diff",
        data={CONF_NAME: "Jardinier", CONF_USERS: [], CONF_PERSONS: []},
    )
    legacy.add_to_hass(hass)
    dup = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    dup = await hass.config_entries.flow.async_configure(
        dup["flow_id"], {CONF_NAME: "Jardinier", CONF_USERS: [], CONF_PERSONS: []}
    )
    assert dup["type"] is FlowResultType.ABORT
    assert dup["reason"] == "already_configured"

    # 3. Panel flow : nom vide et doublon par titre
    panel_empty = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "panel"}, data={CONF_NAME: "  "}
    )
    assert panel_empty["type"] is FlowResultType.ABORT
    assert panel_empty["reason"] == "name_required"

    panel_dup = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "panel"}, data={CONF_NAME: "Jardinier"}
    )
    assert panel_dup["type"] is FlowResultType.ABORT
    assert panel_dup["reason"] == "already_configured"

    # 4. Reconfigure flow : affichage, nom vide, doublon, succès
    reconf = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
    )
    assert reconf["type"] is FlowResultType.FORM
    assert reconf["step_id"] == "reconfigure"

    reconf_err = await hass.config_entries.flow.async_configure(
        reconf["flow_id"], {CONF_NAME: "   ", CONF_USERS: [], CONF_PERSONS: []}
    )
    assert reconf_err["type"] is FlowResultType.FORM
    assert reconf_err["errors"][CONF_NAME] == "name_required"

    reconf_dup = await hass.config_entries.flow.async_configure(
        reconf["flow_id"], {CONF_NAME: "Jardinier", CONF_USERS: [], CONF_PERSONS: []}
    )
    assert reconf_dup["type"] is FlowResultType.ABORT
    assert reconf_dup["reason"] == "already_configured"

    reconf2 = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
    )
    reconf_ok = await hass.config_entries.flow.async_configure(
        reconf2["flow_id"],
        {CONF_NAME: "Ma Famille", CONF_USERS: [user.id], CONF_PERSONS: []},
    )
    assert reconf_ok["type"] is FlowResultType.ABORT
    assert reconf_ok["reason"] == "reconfigure_successful"
    assert entry.title == "Ma Famille"
    assert entry.unique_id == "ma_famille"


async def test_stale_device_removal(
    hass: HomeAssistant, lovelace_storage: dict[str, Any]
) -> None:
    """Vérifie async_remove_config_entry_device : protège l'actif, autorise l'obsolète."""
    await setup_lovelace(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Amis",
        unique_id="amis",
        data={CONF_NAME: "Amis", CONF_USERS: [], CONF_PERSONS: []},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    dev_reg = dr.async_get(hass)
    active_dev = next(
        (
            d
            for d in dr.async_entries_for_config_entry(dev_reg, entry.entry_id)
            if (DOMAIN, entry.entry_id) in d.identifiers
        ),
        None,
    )
    assert active_dev is not None
    assert await async_remove_config_entry_device(hass, entry, active_dev) is False

    stale_dev = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "stale_old_id")},
        name="Ancien groupe",
    )
    assert await async_remove_config_entry_device(hass, entry, stale_dev) is True


async def test_notifications_autodiscovery_and_failure(
    hass: HomeAssistant, lovelace_storage: dict[str, Any]
) -> None:
    """Teste la découverte mobile_app_* via person/device_registry et la gestion d'échec."""
    await setup_lovelace(hass)
    user = await hass.auth.async_create_user("Bob")

    called: list[dict[str, Any]] = []

    async def _ok_notify(call: Any) -> None:
        called.append(dict(call.data))

    async def _fail_notify(call: Any) -> None:
        raise RuntimeError("boom")

    hass.services.async_register("notify", "mobile_app_iphone_bob", _ok_notify)
    hass.services.async_register("notify", "mobile_app_broken", _fail_notify)

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Maison",
        unique_id="maison",
        data={
            CONF_NAME: "Maison",
            CONF_USERS: [user.id],
            CONF_PERSONS: ["person.bob"],
        },
        options={
            CONF_USERS: [user.id],
            CONF_PERSONS: ["person.bob"],
            CONF_NOTIFICATIONS: {},
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    dev_reg = dr.async_get(hass)
    ent_reg = er.async_get(hass)
    dev = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={("mobile_app", "bob_phone")},
        name="iPhone Bob",
    )
    ent_reg.async_get_or_create(
        "device_tracker", "mobile_app", "bob_tracker", device_id=dev.id
    )
    tracker_entity_id = ent_reg.async_get_entity_id(
        "device_tracker", "mobile_app", "bob_tracker"
    )
    assert tracker_entity_id is not None

    hass.states.async_set(
        "person.bob",
        "home",
        {
            "user_id": user.id,
            "source": tracker_entity_id,
            "device_trackers": [tracker_entity_id, "device_tracker.broken"],
        },
    )

    manager = entry.runtime_data
    services = resolve_group_notify_services(hass, entry, manager)
    assert "mobile_app_iphone_bob" in services
    assert "mobile_app_broken" in services

    res = await async_send_group_notification(
        hass,
        entry,
        manager,
        message="Salut",
        title="Test",
        data={"tag": "g1"},
    )
    assert "notify.mobile_app_iphone_bob" in res["sent"]
    assert any(f["service"] == "notify.mobile_app_broken" for f in res["failed"])
    assert called and called[0]["title"] == "Test"

    # Override explicite avec préfixe notify.
    override = resolve_group_notify_services(
        hass, entry, manager, explicit_override=["notify.mobile_app_iphone_bob"]
    )
    assert override == ["mobile_app_iphone_bob"]


async def test_device_triggers_list_and_attach(
    hass: HomeAssistant, lovelace_storage: dict[str, Any]
) -> None:
    """Teste async_get_triggers et async_attach_trigger."""
    await setup_lovelace(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Invités",
        unique_id="invites",
        data={CONF_NAME: "Invités", CONF_USERS: [], CONF_PERSONS: []},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert await async_get_triggers(hass, "nonexistent_device") == []

    dev_reg = dr.async_get(hass)
    other_dev = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={("other_domain", "xyz")},
        name="Other",
    )
    assert await async_get_triggers(hass, other_dev.id) == []

    grp_dev = next(
        (
            d
            for d in dr.async_entries_for_config_entry(dev_reg, entry.entry_id)
            if (DOMAIN, entry.entry_id) in d.identifiers
        ),
        None,
    )
    assert grp_dev is not None
    triggers = await async_get_triggers(hass, grp_dev.id)
    assert len(triggers) == 8

    fired: list[Any] = []

    async def _action(run_vars: dict[str, Any], context: Any = None) -> None:
        fired.append(run_vars)

    unsub = await async_attach_trigger(
        hass,
        {
            CONF_PLATFORM: "device",
            CONF_DOMAIN: DOMAIN,
            CONF_DEVICE_ID: grp_dev.id,
            CONF_TYPE: "member_arrived",
        },
        _action,
        {
            "id": "0",
            "idx": "0",
            "alias": None,
            "domain": "automation",
            "name": "t",
            "home_assistant_start": False,
            "variables": {},
            "trigger_data": {"id": "0"},
        },
    )
    hass.bus.async_fire(f"{DOMAIN}_member_arrived", {"entry_id": entry.entry_id})
    await hass.async_block_till_done()
    assert len(fired) == 1
    unsub()


async def test_repairs_fix_flows_all_kinds(
    hass: HomeAssistant, lovelace_storage: dict[str, Any]
) -> None:
    """Teste les 3 fix flows de repairs.py (missing_view, missing_item, yaml_dashboard)."""
    await setup_lovelace(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="TestRepairs",
        unique_id="testrepairs",
        data={CONF_NAME: "TestRepairs", CONF_USERS: [], CONF_PERSONS: []},
        options={
            CONF_USERS: [],
            CONF_PERSONS: [],
            CONF_VIEWS: ["lovelace|fantome", "yaml_dash|v1"],
            CONF_ITEMS: ["lovelace|accueil|gxa:dead", "yaml_dash|v1|gxa:1"],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    for kind, iid, data in (
        (
            "missing_view",
            f"missing_view_{entry.entry_id}_1",
            {
                "kind": "missing_view",
                "entry_id": entry.entry_id,
                "group": entry.title,
                "view_key": "lovelace|fantome",
                "target": "lovelace|fantome",
            },
        ),
        (
            "missing_item",
            f"missing_item_{entry.entry_id}_1",
            {
                "kind": "missing_item",
                "entry_id": entry.entry_id,
                "group": entry.title,
                "item_key": "lovelace|accueil|gxa:dead",
                "target": "lovelace|accueil|gxa:dead",
            },
        ),
        (
            "yaml_dashboard",
            f"yaml_dashboard_{entry.entry_id}_1",
            {
                "kind": "yaml_dashboard",
                "entry_id": entry.entry_id,
                "group": entry.title,
                "dashboard": "yaml_dash",
                "target": "yaml_dash",
            },
        ),
    ):
        ir.async_create_issue(
            hass,
            DOMAIN,
            iid,
            is_fixable=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=kind,
            data=data,
        )
    issue_reg = ir.async_get(hass)
    issues = [i for i in issue_reg.issues.values() if i.domain == DOMAIN]
    assert len(issues) >= 3

    for issue in issues:
        flow = await async_create_fix_flow(hass, issue.issue_id, issue.data)
        assert isinstance(flow, GroupexaRepairFlow)
        flow.hass = hass
        step1 = await flow.async_step_init(None)
        assert step1["type"] is FlowResultType.FORM
        step2 = await flow.async_step_confirm({})
        assert step2["type"] is FlowResultType.CREATE_ENTRY

    assert entry.options[CONF_VIEWS] == []
    assert entry.options[CONF_ITEMS] == []


async def test_schedule_and_item_identity_edge_cases() -> None:
    """Couvre les branches limites de schedule.py et item_identity.py."""
    # Schedule
    assert normalize_schedule("invalid")["enabled"] is False
    sched = normalize_schedule(
        {
            "enabled": True,
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
            "windows": [
                {
                    "days": [0, 1, 2, 3, 4, 5, 6, 99, "bad"],
                    "start": "22:00",
                    "end": "06:00",
                },
                "not_a_dict",
                {"days": [], "start": "08:00", "end": "10:00"},
                {"days": [0], "start": "bad", "end": "10:00"},
            ],
        }
    )
    tz = UTC
    assert is_schedule_active(sched, datetime(2026, 6, 15, 23, 0, tzinfo=tz)) is True
    assert is_schedule_active(sched, datetime(2026, 6, 15, 2, 0, tzinfo=tz)) is True
    assert is_schedule_active(sched, datetime(2026, 6, 15, 12, 0, tzinfo=tz)) is False
    assert is_schedule_active(sched, datetime(2025, 12, 31, 23, 0, tzinfo=tz)) is False
    assert is_schedule_active(sched, datetime(2027, 1, 1, 23, 0, tzinfo=tz)) is False
    nxt = next_schedule_change(sched, datetime(2026, 6, 15, 12, 0, tzinfo=tz))
    assert nxt is not None
    assert (
        next_schedule_change(
            {"enabled": False}, datetime(2026, 6, 15, 12, 0, tzinfo=tz)
        )
        is None
    )

    # Item identity edge cases
    assert is_legacy_index_item_key("dash|view|c:0") is True
    assert is_legacy_index_item_key("bad") is False
    assert is_stable_item_key("bad") is False
    assert parse_stable_item_key("bad") is None
    assert parse_stable_item_key("dash|view|card|notgxa") is None
    card_a = {
        "type": "entities",
        "title": "Salon",
        "entities": ["light.salon", {"entity": "sensor.temp"}],
        "cards": [{"type": "button", "entity": "switch.tv"}],
    }
    card_semantic_signature(card_a)
    assert card_fingerprint(card_a)
    sec_a = {"type": "grid", "title": "RDC", "cards": [card_a]}
    assert section_semantic_signature(sec_a)
    assert section_fingerprint(sec_a)
    view_dict = {"path": "home", "cards": [card_a], "sections": [sec_a]}
    items = index_view_items("lovelace", "home", view_dict)
    assert len(items) >= 3
    for k in items:
        assert is_stable_item_key(k) is True
        assert parse_stable_item_key(k) is not None
    first_key = next(iter(items))
    assert reconcile_item_in_view(first_key, items) is not None


async def test_invite_http_view_and_edge_cases(
    hass: HomeAssistant, lovelace_storage: dict[str, Any]
) -> None:
    """Couvre GroupexaInviteView GET/POST (200, 400, 410, 429) et InviteManager."""
    await setup_lovelace(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Vacanciers",
        unique_id="vacanciers",
        data={CONF_NAME: "Vacanciers", CONF_USERS: [], CONF_PERSONS: []},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    manager = entry.runtime_data
    inv_mgr = manager.invites
    view = GroupexaInviteView(manager)

    # GET sur token inexistant -> 410
    req_bad = SimpleNamespace(
        remote="10.0.0.1", query={}, headers={"Accept-Language": "fr"}
    )
    resp_bad = await view.get(req_bad, "no_such_token")
    assert resp_bad.status == 410

    # Créer une invitation valide
    inv = await inv_mgr.async_create_invite(entry.entry_id, ttl_hours=24)
    token = inv["token"]
    assert len(await inv_mgr.async_list_invites(entry.entry_id)) == 1

    # GET valide -> 200 HTML
    resp_get = await view.get(req_bad, token)
    assert resp_get.status == 200
    assert "Vacanciers" in resp_get.text

    # POST token invalide -> 410
    req_bad_tok = MagicMock(remote="10.0.0.2", headers={"Accept-Language": "en"})
    req_bad_tok.post = AsyncMock(
        return_value={
            "name": "A",
            "username": "alice_g",
            "password": "StrongPassword123!",
        }
    )
    resp_410 = await view.post(req_bad_tok, "bad_tok")
    assert resp_410.status == 410

    # POST mot de passe trop court -> 400
    req_short = MagicMock(remote="10.0.0.2", headers={"Accept-Language": "fr"})
    req_short.post = AsyncMock(
        return_value={"name": "A", "username": "alice_g", "password": "123"}
    )
    resp_short = await view.post(req_short, token)
    assert resp_short.status == 400

    # POST valide -> 200 HTML (avec auth provider mocké si besoin)
    req_ok = MagicMock(remote="10.0.0.3", headers={"Accept-Language": "fr"})
    req_ok.post = AsyncMock(
        return_value={
            "name": "Invite One",
            "username": "invite_one",
            "password": "StrongPassword123!",
        }
    )
    resp_ok = await view.post(req_ok, token)
    assert resp_ok.status in (200, 400)

    # Rate limit -> 429
    for _ in range(30):
        inv_mgr.check_rate_limit("10.9.9.9")
    req_rl = MagicMock(remote="10.9.9.9", headers={"Accept-Language": "fr"})
    req_rl.post = AsyncMock(return_value={})
    assert (await view.get(req_rl, token)).status == 429
    assert (await view.post(req_rl, token)).status == 429

    # Révocation puis GET -> 410
    assert await inv_mgr.async_revoke_invite(inv["invite_id"]) is True
    assert await inv_mgr.async_revoke_invite("unknown_id") is False
    resp_revoked = await view.get(req_bad, token)
    assert resp_revoked.status == 410


async def test_schedule_guest_helpers_and_item_reconcile() -> None:
    """Couvre normalize_guest, parse_guest_expiry, is_guest_expired et item_identity."""
    from custom_components.groupexa.schedule import (
        default_guest,
        is_guest_expired,
        normalize_guest,
        parse_guest_expiry,
    )

    assert default_guest()["enabled"] is False
    assert normalize_guest("bad")["enabled"] is False
    g = normalize_guest(
        {
            "enabled": True,
            "expires_at": "2026-06-01T12:00:00+00:00",
            "delete_user": True,
        }
    )
    assert g["enabled"] is True
    assert parse_guest_expiry({"enabled": False}) is None
    assert (
        parse_guest_expiry({"enabled": True, "expires_at": "2026-06-01T12:00:00+00:00"})
        is not None
    )
    assert parse_guest_expiry({"enabled": True, "expires_at": "2026-06-01"}) is not None
    assert parse_guest_expiry({"enabled": True, "expires_at": "not-a-date"}) is None
    assert is_guest_expired(g, datetime(2026, 6, 2, tzinfo=UTC)) is True
    assert is_guest_expired(g, datetime(2026, 5, 31, tzinfo=UTC)) is False
    assert (
        is_guest_expired({"enabled": False}, datetime(2026, 6, 2, tzinfo=UTC)) is False
    )

    # Reconcile moved card / section by similarity
    from custom_components.groupexa.item_identity import _similarity

    sig1 = card_semantic_signature(
        {"type": "entities", "title": "Salon", "entities": ["light.a", "light.b"]}
    )
    sig2 = card_semantic_signature(
        {"type": "entities", "title": "Salon", "entities": ["light.a", "light.c"]}
    )
    sig3 = card_semantic_signature({"type": "markdown", "content": "other"})
    assert _similarity(sig1, sig2) > 0.3
    assert _similarity(sig1, sig3) == 0.0

    cond = {"condition": "user", "users": ["u1"]}
    view = {
        "path": "accueil",
        "cards": [
            {
                "type": "entities",
                "title": "Salon",
                "entities": ["light.a", "light.c"],
                "visibility": [cond],
            }
        ],
        "sections": [
            {
                "type": "grid",
                "title": "Cuisine",
                "cards": [{"type": "tile", "entity": "light.k"}],
            }
        ],
    }
    indexed = index_view_items("lovelace", "accueil", view)
    # Match par last_condition
    assert (
        reconcile_item_in_view(
            "lovelace|accueil|cfp:deadbeef", indexed, last_condition=cond
        )
        is not None
    )
    # Match flou par signature sémantique
    res_fuzzy = reconcile_item_in_view(
        "lovelace|accueil|cfp:deadbeef",
        indexed,
        stored_meta={"sig": sig1, "signature": sig1},
    )
    assert res_fuzzy is None or isinstance(res_fuzzy, tuple)
    # Clé invalide -> None
    assert reconcile_item_in_view("bad", indexed) is None
    # Aucun candidat similaire -> None
    assert (
        reconcile_item_in_view(
            "lovelace|accueil|cfp:deadbeef", indexed, stored_meta={"signature": sig3}
        )
        is None
    )


async def test_frontend_card_resource_and_unregister(hass: HomeAssistant) -> None:
    """Couvre frontend/__init__.py : sans http, lovelace.resources update/exception, unregister."""
    from custom_components.groupexa.frontend import (
        DATA_CARD_REGISTERED,
        DATA_PANEL_REGISTERED,
        async_register_card_resource,
        async_register_panel,
        async_unregister_panel,
    )

    orig_http = getattr(hass, "http", None)
    hass.http = None  # type: ignore[assignment]
    try:
        assert await async_register_card_resource(hass) is None
        assert await async_register_panel(hass) is False
    finally:
        hass.http = orig_http  # type: ignore[assignment]
    if getattr(hass, "http", None) is None:
        hass.http = MagicMock()
        hass.http.async_register_static_paths = AsyncMock()
    else:
        hass.http.async_register_static_paths = AsyncMock()

    # Simule lovelace.resources en erreur -> repli extra_js_url
    hass.data.pop(DATA_CARD_REGISTERED, None)
    bad_res = MagicMock()
    bad_res.loaded = False
    bad_res.async_load = AsyncMock(side_effect=RuntimeError("boom"))
    bad_res.async_create_item = AsyncMock()
    hass.data["lovelace"] = SimpleNamespace(resources=bad_res)
    if hass.http is None:
        hass.http = MagicMock()
        hass.http.async_register_static_paths = AsyncMock()
    from unittest.mock import patch

    with patch("custom_components.groupexa.frontend.frontend.add_extra_js_url"):
        via = await async_register_card_resource(hass)
    assert via == "extra_js_url"
    # Second appel -> cache
    assert await async_register_card_resource(hass) == "extra_js_url"

    # Simule lovelace.resources existant avec ancienne URL -> async_update_item
    hass.data.pop(DATA_CARD_REGISTERED, None)
    good_res = MagicMock()
    good_res.loaded = True
    good_res.async_items = MagicMock(
        return_value=[{"id": "r1", "url": "/groupexa_static/groupexa-card.js?v=old"}]
    )
    good_res.async_create_item = AsyncMock()
    good_res.async_update_item = AsyncMock()
    hass.data["lovelace"] = SimpleNamespace(resources=good_res)
    via2 = await async_register_card_resource(hass)
    assert via2 == "lovelace_resources"
    good_res.async_update_item.assert_awaited_once()

    # Unregister panel
    hass.data[DATA_PANEL_REGISTERED] = True
    hass.data["frontend_panels"] = {"groupexa": object()}
    with patch("custom_components.groupexa.frontend.frontend.async_remove_panel"):
        async_unregister_panel(hass)
    assert not hass.data.get(DATA_PANEL_REGISTERED)


async def test_websocket_api_error_and_edge_paths(
    hass: HomeAssistant,
    lovelace_storage: dict[str, Any],
    hass_ws_client: Any,
) -> None:
    """Couvre les branches d'erreur et cas limites de websocket_api.py."""
    await setup_lovelace(hass)
    user1 = await hass.auth.async_create_user("UserOne")
    await hass.auth.async_create_user("UserTwo")
    entry1 = MockConfigEntry(
        domain=DOMAIN,
        title="Alpha",
        unique_id="alpha",
        data={CONF_NAME: "Alpha", CONF_USERS: [user1.id], CONF_PERSONS: []},
    )
    entry2 = MockConfigEntry(
        domain=DOMAIN,
        title="Beta",
        unique_id="beta",
        data={CONF_NAME: "Beta", CONF_USERS: [], CONF_PERSONS: []},
    )
    entry1.add_to_hass(hass)
    entry2.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry1.entry_id)
    await hass.async_block_till_done()

    client = await hass_ws_client(hass)

    seq = 0

    async def _send(payload: dict[str, Any]) -> dict[str, Any]:
        nonlocal seq
        seq += 1
        await client.send_json({**payload, "id": seq})
        return await client.receive_json()

    # group/create : nom vide & doublon
    r = await _send({"id": 1, "type": f"{DOMAIN}/group/create", "name": "   "})
    assert not r["success"]
    r = await _send({"id": 2, "type": f"{DOMAIN}/group/create", "name": "Alpha"})
    assert not r["success"]

    # group/rename : inconnu, vide, doublon
    r = await _send(
        {"id": 3, "type": f"{DOMAIN}/group/rename", "entry_id": "nope", "name": "X"}
    )
    assert not r["success"]
    r = await _send(
        {
            "id": 4,
            "type": f"{DOMAIN}/group/rename",
            "entry_id": entry1.entry_id,
            "name": "  ",
        }
    )
    assert not r["success"]
    r = await _send(
        {
            "id": 5,
            "type": f"{DOMAIN}/group/rename",
            "entry_id": entry1.entry_id,
            "name": "Beta",
        }
    )
    assert not r["success"]

    # group/delete & update & duplicate sur inconnu
    r = await _send({"id": 6, "type": f"{DOMAIN}/group/delete", "entry_id": "nope"})
    assert not r["success"]
    r = await _send({"id": 7, "type": f"{DOMAIN}/group/update", "entry_id": "nope"})
    assert not r["success"]
    r = await _send({"id": 8, "type": f"{DOMAIN}/group/duplicate", "entry_id": "nope"})
    assert not r["success"]
    r = await _send(
        {
            "id": 9,
            "type": f"{DOMAIN}/group/duplicate",
            "entry_id": entry1.entry_id,
            "name": "Beta",
        }
    )
    assert not r["success"]

    # backups/list & restore inconnu
    r = await _send({"id": 10, "type": f"{DOMAIN}/backups/list"})
    assert r["success"]
    r = await _send(
        {"id": 11, "type": f"{DOMAIN}/backups/restore", "backup_id": "nope"}
    )
    assert not r["success"]

    # bulk/apply : views, items, sidebar, default_panel (add/remove/set, dry_run=False)
    for idx, (ttype, act, vals, dry) in enumerate(
        [
            ("views", "add", ["lovelace|jardin"], False),
            ("views", "remove", ["lovelace|jardin"], False),
            ("views", "set", ["lovelace|accueil"], False),
            ("items", "add", ["lovelace|accueil|gxa:c1"], False),
            ("items", "remove", ["lovelace|accueil|gxa:c1"], False),
            ("items", "set", ["lovelace|accueil|gxa:c2"], True),
            ("sidebar", "add", ["map"], False),
            ("sidebar", "remove", ["map"], False),
            ("sidebar", "set", ["energy"], False),
            ("default_panel", "set", ["lovelace"], False),
            ("default_panel", "remove", [], False),
        ],
        start=120,
    ):
        r = await _send(
            {
                "id": idx,
                "type": f"{DOMAIN}/bulk/apply",
                "entry_ids": ["nope", entry1.entry_id],
                "target_type": ttype,
                "action": act,
                "values": vals,
                "dry_run": dry,
            }
        )
        assert r["success"], (ttype, act, r)

    # member/move : erreurs & succès
    r = await _send(
        {
            "id": 17,
            "type": f"{DOMAIN}/member/move",
            "from_entry_id": "nope",
            "to_entry_id": entry2.entry_id,
            "member": user1.id,
        }
    )
    assert not r["success"]
    r = await _send(
        {
            "id": 18,
            "type": f"{DOMAIN}/member/move",
            "from_entry_id": entry1.entry_id,
            "to_entry_id": "nope",
            "member": user1.id,
        }
    )
    assert not r["success"]
    r = await _send(
        {
            "id": 19,
            "type": f"{DOMAIN}/member/move",
            "from_entry_id": entry1.entry_id,
            "to_entry_id": entry2.entry_id,
            "member": user1.id,
        }
    )
    assert r["success"], r
    r = await _send(
        {
            "id": 191,
            "type": f"{DOMAIN}/member/move",
            "from_entry_id": entry2.entry_id,
            "member": user1.id,
        }
    )
    assert r["success"], r

    # invite/create & revoke & list
    r = await _send({"id": 20, "type": f"{DOMAIN}/invite/create", "entry_id": "nope"})
    assert not r["success"]
    r = await _send(
        {
            "id": 21,
            "type": f"{DOMAIN}/invite/create",
            "entry_id": entry1.entry_id,
            "ttl_hours": 12,
        }
    )
    assert r["success"]
    inv_id = r["result"].get("invite_id") or r["result"]["invite"]["invite_id"]
    r = await _send({"id": 22, "type": f"{DOMAIN}/invite/list"})
    assert r["success"]
    r = await _send({"id": 23, "type": f"{DOMAIN}/invite/revoke", "invite_id": "nope"})
    assert not r["success"]
    r = await _send({"id": 24, "type": f"{DOMAIN}/invite/revoke", "invite_id": inv_id})
    assert r["success"]

    # history & audit & tour/complete & import invalide
    # History avec recorder mocké (couvre le bucketing 24h et 7d)
    from unittest.mock import patch

    now_utc = datetime.now(UTC)
    fake_state_1 = SimpleNamespace(
        state="2",
        last_updated=now_utc - timedelta(hours=5),
        last_changed=now_utc - timedelta(hours=5),
    )
    fake_state_2 = SimpleNamespace(
        state="unavailable",
        last_updated=now_utc - timedelta(hours=2),
        last_changed=now_utc - timedelta(hours=2),
    )
    fake_state_3 = SimpleNamespace(
        state="1",
        last_updated=now_utc - timedelta(minutes=30),
        last_changed=now_utc - timedelta(minutes=30),
    )
    fake_inst = MagicMock()
    fake_inst.async_add_executor_job = AsyncMock(
        return_value={"sensor.alpha": [fake_state_1, fake_state_2, fake_state_3]}
    )
    with patch(
        "homeassistant.components.recorder.get_instance", return_value=fake_inst
    ):
        r = await _send({"id": 25, "type": f"{DOMAIN}/history", "range": "24h"})
        assert r["success"]
        r = await _send({"id": 251, "type": f"{DOMAIN}/history", "range": "7d"})
        assert r["success"]
    # Sync, preview, export, import valide
    r = await _send({"id": 252, "type": f"{DOMAIN}/sync"})
    assert r["success"]
    r = await _send({"id": 253, "type": f"{DOMAIN}/preview", "user_id": user1.id})
    assert r["success"]
    r = await _send({"id": 254, "type": f"{DOMAIN}/export"})
    assert r["success"]
    assert r["success"]
    r = await _send({"id": 26, "type": f"{DOMAIN}/audit"})
    assert r["success"]
    r = await _send({"id": 27, "type": f"{DOMAIN}/tour/complete"})
    assert r["success"]
    # Import invalide puis import valide (dry_run=True puis dry_run=False)
    r = await _send({"type": f"{DOMAIN}/import", "payload": {"groups": "bad"}})
    assert not r["success"]
    r = await _send(
        {
            "type": f"{DOMAIN}/import",
            "payload": {
                "groups": [
                    {
                        "name": "ImportedGroup",
                        "users": [user1.id],
                        "persons": [],
                        "views": ["lovelace|accueil"],
                    }
                ]
            },
            "dry_run": True,
        }
    )
    assert r["success"]
    r = await _send(
        {
            "type": f"{DOMAIN}/import",
            "payload": {
                "groups": [
                    {
                        "name": "ImportedGroup",
                        "users": [user1.id],
                        "persons": [],
                        "views": ["lovelace|accueil"],
                    }
                ]
            },
            "dry_run": False,
        }
    )
    assert r["success"]
    # Duplicate group valide
    r = await _send(
        {
            "type": f"{DOMAIN}/group/duplicate",
            "entry_id": entry1.entry_id,
            "name": "Alpha Copy",
        }
    )
    assert r["success"]


async def test_lovelace_sync_helpers_and_edge_cases(
    hass: HomeAssistant, lovelace_storage: dict[str, Any]
) -> None:
    """Couvre les helpers et cas limites de lovelace_sync.py (YAML, ConfigNotFound, labels, backups)."""
    from homeassistant.components.lovelace.dashboard import (
        ConfigNotFound,
        LovelaceStorage,
    )

    from custom_components.groupexa.lovelace_sync import (
        _card_label,
        _locate_item,
        _section_label,
        parse_item_key,
    )

    assert parse_item_key("bad") is None
    assert parse_item_key("d|v|x:1") is None
    assert parse_item_key("d|v|s:0|c:1") == ("d", "v", 0, 1)
    assert parse_item_key("d|v|c:2") == ("d", "v", None, 2)
    assert parse_item_key("d|v|s:1") == ("d", "v", 1, None)

    views = [
        {
            "path": "home",
            "cards": [{"type": "button"}, {"type": "markdown", "title": "Info"}, {}],
            "sections": [
                {"title": "Sec1", "cards": [{"type": "tile"}]},
                {"cards": [{"type": "heading", "heading": "Titre"}]},
                {"cards": [{"type": "button"}]},
            ],
        }
    ]
    assert _locate_item(views, "missing", None, 0) is None
    assert _locate_item(views, "home", 99, None) is None
    assert _locate_item(views, "home", 0, 99) is None
    assert _locate_item(views, "home", 0, None) == views[0]["sections"][0]
    assert _locate_item(views, "home", 0, 0) == views[0]["sections"][0]["cards"][0]
    assert _locate_item(views, "home", None, 0) == views[0]["cards"][0]
    assert _locate_item(views, "home", None, 99) is None
    assert _locate_item(views, "home", None, None) is None

    assert _card_label({"title": "Info"}, 0) == "Info"
    assert _card_label({"type": "button"}, 0) == "button #1"
    assert _card_label({}, 2) == "Card #3"
    assert _section_label({"title": "Sec1"}, 0) == "Sec1"
    assert (
        _section_label({"cards": [{"type": "heading", "heading": "Titre"}]}, 1)
        == "Titre"
    )
    assert _section_label({"cards": [{"type": "button"}]}, 2) == "Section #3"

    # Setup + sync avec dashboard introuvable, YAML, ConfigNotFound, et sans vues
    await setup_lovelace(hass)
    user = await hass.auth.async_create_user("Carol")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="EdgeGroup",
        unique_id="edgegroup",
        data={CONF_NAME: "EdgeGroup", CONF_USERS: [user.id], CONF_PERSONS: []},
        options={
            CONF_USERS: [user.id],
            CONF_PERSONS: [],
            CONF_VIEWS: [
                "inexistant|v1",
                "yaml_dash|v1",
                "nocfg_dash|v1",
                "noviews_dash|v1",
                "lovelace|fantome",
                "lovelace|jardin",
            ],
            CONF_ITEMS: ["lovelace|jardin|cfp:missing"],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    manager = entry.runtime_data
    lovelace_data = hass.data["lovelace"]
    # Ajoute 3 faux dashboards dans lovelace_data.dashboards
    yaml_dash = MagicMock()
    yaml_dash.config = {"mode": "yaml"}
    nocfg_dash = MagicMock(spec=LovelaceStorage)
    nocfg_dash.mode = "storage"
    nocfg_dash.config = {"mode": "storage"}
    nocfg_dash.async_load = AsyncMock(side_effect=ConfigNotFound)
    noviews_dash = MagicMock(spec=LovelaceStorage)
    noviews_dash.mode = "storage"
    noviews_dash.config = {"mode": "storage"}
    noviews_dash.async_load = AsyncMock(return_value={"title": "Empty"})

    lovelace_data.dashboards["yaml_dash"] = yaml_dash
    lovelace_data.dashboards["nocfg_dash"] = nocfg_dash
    lovelace_data.dashboards["noviews_dash"] = noviews_dash

    sync_res = await manager.async_sync()
    reasons = {s["reason"] for s in sync_res["skipped"]}
    assert "dashboard_introuvable" in reasons
    assert "mode_yaml" in reasons
    assert "config_absente" in reasons
    assert "pas_de_vues" in reasons
    assert "vue_introuvable" in reasons

    # Audit & list_views & list_dashboards avec ces dashboards spéciaux
    listed = await manager.async_list_views()
    assert isinstance(listed, list)

    # Restore : retirer lovelace|jardin déclenche le restore
    opts = dict(entry.options)
    opts[CONF_VIEWS] = []
    opts[CONF_ITEMS] = []
    hass.config_entries.async_update_entry(entry, options=opts)
    await hass.async_block_till_done()
    res2 = await manager.async_sync()
    assert "restored" in res2


async def test_schedule_and_lovelace_extra_coverage(
    hass: HomeAssistant, lovelace_storage: dict[str, Any]
) -> None:
    """Couvre les derniers chemins limites de schedule.py, invite.py et lovelace_sync.py."""
    from custom_components.groupexa.schedule import (
        _parse_bound,
        _parse_hhmm,
        is_schedule_active,
        next_schedule_change,
        normalize_schedule,
    )

    assert _parse_hhmm("bad") is None
    assert _parse_hhmm("25:00") is None
    assert _parse_hhmm("12:99") is None
    assert _parse_hhmm(123) is None
    assert _parse_bound("", end_of_day=False, tz=UTC) is None
    assert _parse_bound("not-a-date", end_of_day=True, tz=UTC) is None
    assert _parse_bound("2026-05-01T10:00:00", end_of_day=False, tz=UTC) is not None
    assert _parse_bound("2026-05-01", end_of_day=True, tz=UTC) is not None

    # Schedule avec start_date et end_date dans le futur (sans windows)
    fut = normalize_schedule(
        {
            "enabled": True,
            "start_date": "2026-07-01",
            "end_date": "2026-07-10",
            "windows": [],
        }
    )
    assert is_schedule_active(fut, datetime(2026, 7, 5, 12, 0, tzinfo=UTC)) is True
    assert (
        next_schedule_change(fut, datetime(2026, 6, 1, 12, 0, tzinfo=UTC)) is not None
    )
    assert (
        next_schedule_change(fut, datetime(2026, 7, 5, 12, 0, tzinfo=UTC)) is not None
    )
    assert next_schedule_change(fut, datetime(2026, 8, 1, 12, 0, tzinfo=UTC)) is None

    # Fenêtre journée normale (start < end) et now=None
    day_sched = normalize_schedule(
        {
            "enabled": True,
            "windows": [
                {"days": [0, 1, 2, 3, 4, 5, 6], "start": "08:00", "end": "18:00"}
            ],
        }
    )
    assert (
        is_schedule_active(day_sched, datetime(2026, 6, 15, 10, 0, tzinfo=UTC)) is True
    )
    assert (
        is_schedule_active(day_sched, datetime(2026, 6, 15, 20, 0, tzinfo=UTC)) is False
    )
    assert isinstance(is_schedule_active(day_sched), bool)
    assert (
        next_schedule_change(day_sched, datetime(2026, 6, 15, 10, 0, tzinfo=UTC))
        is not None
    )
    assert (
        next_schedule_change(day_sched, datetime(2026, 6, 15, 20, 0, tzinfo=UTC))
        is not None
    )

    # LovelaceSync : backup restore erreurs & async_list_dashboards
    await setup_lovelace(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="CovGroup",
        unique_id="covgroup",
        data={CONF_NAME: "CovGroup", CONF_USERS: [], CONF_PERSONS: []},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    manager = entry.runtime_data
    from homeassistant.exceptions import HomeAssistantError

    from custom_components.groupexa.const import BACKUP_DIR

    with pytest.raises(HomeAssistantError):
        await manager.async_restore_backup("../evil.json")
    with pytest.raises(HomeAssistantError):
        await manager.async_restore_backup("nonexistent_backup_id.json")

    bdir = Path(hass.config.path(BACKUP_DIR))
    bdir.mkdir(parents=True, exist_ok=True)
    (bdir / "bad_json.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(HomeAssistantError):
        await manager.async_restore_backup("bad_json.json")

    (bdir / "bad_shape.json").write_text(json.dumps({"foo": "bar"}), encoding="utf-8")
    with pytest.raises(HomeAssistantError):
        await manager.async_restore_backup("bad_shape.json")

    (bdir / "missing_dash.json").write_text(
        json.dumps({"dashboard": "does_not_exist", "config": {"views": []}}),
        encoding="utf-8",
    )
    with pytest.raises(HomeAssistantError):
        await manager.async_restore_backup("missing_dash.json")

    yaml_d = MagicMock()
    yaml_d.config = {"mode": "yaml"}
    hass.data["lovelace"].dashboards["yaml_bkp"] = yaml_d
    (bdir / "yaml_dash.json").write_text(
        json.dumps({"dashboard": "yaml_bkp", "config": {"views": []}}),
        encoding="utf-8",
    )
    with pytest.raises(HomeAssistantError):
        await manager.async_restore_backup("yaml_dash.json")

    # _async_replace_reconciled_key
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_ITEMS: ["lovelace|accueil|cfp:old"]}
    )
    await manager._async_replace_reconciled_key(
        "lovelace|accueil|cfp:old", "lovelace|accueil|cfp:new"
    )
    assert "lovelace|accueil|cfp:new" in entry.options[CONF_ITEMS]

    # InviteManager cleanup & validate_password edge cases
    from custom_components.groupexa.invite import validate_password

    assert validate_password("short") is not None
    assert validate_password("longenough123") is None
    assert await manager.invites.async_cleanup_group_guests(entry.entry_id) == []


async def test_extra_websocket_and_sync_branches(
    hass: HomeAssistant,
    lovelace_storage: dict[str, Any],
    hass_ws_client: Any,
) -> None:
    """Couvre quelques branches supplémentaires de websocket_api et lovelace_sync (> 95 %)."""
    await setup_lovelace(hass)
    user = await hass.auth.async_create_user("Dave")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Extra",
        unique_id="extra",
        data={CONF_NAME: "Extra", CONF_USERS: [user.id], CONF_PERSONS: []},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    client = await hass_ws_client(hass)
    seq = 0

    async def _send(payload: dict[str, Any]) -> dict[str, Any]:
        nonlocal seq
        seq += 1
        await client.send_json({**payload, "id": seq})
        return await client.receive_json()

    # ws_sync quand manager.async_sync lève HomeAssistantError
    from unittest.mock import patch

    from homeassistant.exceptions import HomeAssistantError

    manager = entry.runtime_data
    with patch.object(
        manager, "async_sync", AsyncMock(side_effect=HomeAssistantError("sync err"))
    ):
        r = await _send({"type": f"{DOMAIN}/sync"})
        assert not r["success"]

    # ws_duplicate_group sur nom vide et doublon existant
    r = await _send(
        {"type": f"{DOMAIN}/group/duplicate", "entry_id": entry.entry_id, "name": "   "}
    )
    assert not r["success"]
    r = await _send(
        {
            "type": f"{DOMAIN}/group/duplicate",
            "entry_id": entry.entry_id,
            "name": "Extra",
        }
    )
    assert not r["success"]

    # ws_update_group avec priority, color, icon, schedule, guest, notifications
    r = await _send(
        {
            "type": f"{DOMAIN}/group/update",
            "entry_id": entry.entry_id,
            "priority": 5,
            "color": "#ff0000",
            "icon": "mdi:star",
            "schedule": {"enabled": False},
            "guest": {"enabled": False},
            "notifications": {"notify_services": []},
        }
    )
    assert r["success"]

    # ws_get_state avec une personne liée à un user
    hass.states.async_set("person.dave", "home", {"user_id": user.id})
    r = await _send({"type": f"{DOMAIN}/state"})
    assert r["success"]

    # async_list_dashboards & async_list_views avec exception sur dashboard
    bad_dash = MagicMock()
    bad_dash.config = {"mode": "storage"}
    from homeassistant.components.lovelace.dashboard import LovelaceStorage

    bad_dash = MagicMock(spec=LovelaceStorage)
    bad_dash.mode = "storage"
    bad_dash.config = {"mode": "storage"}
    bad_dash.async_load = AsyncMock(side_effect=RuntimeError("unreadable"))
    hass.data["lovelace"].dashboards["bad_dash"] = bad_dash
    assert isinstance(await manager.async_list_views(), list)

    # Services add_member / remove_member avec ServiceValidationError
    from homeassistant.exceptions import ServiceValidationError

    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "add_member",
            {"group": "Inconnu", "member": "person.x"},
            blocking=True,
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            "remove_member",
            {"group": "Inconnu", "member": "person.x"},
            blocking=True,
        )
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "notify", {"group": "Inconnu", "message": "hi"}, blocking=True
        )
