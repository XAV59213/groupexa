"""Tests des fonctionnalités Groupexa 0.6.0 (styles carte, visite guidée serveur, 6 langues, debounce, test de charge)."""

from __future__ import annotations

import asyncio
import json
import re
import time
from pathlib import Path
from unittest.mock import AsyncMock

from homeassistant.auth.const import GROUP_ID_USER
from homeassistant.components.lovelace.const import LOVELACE_DATA, MODE_STORAGE
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.groupexa.const import CONF_NAME, CONF_USERS, CONF_VIEWS, DOMAIN

from .conftest import setup_lovelace


async def test_guided_tour_server_side_per_user_and_admin_only(
    hass: HomeAssistant,
    lovelace_storage,
    hass_ws_client,
    hass_admin_user,
    hass_read_only_access_token,
) -> None:
    """La visite guidée est mémorisée par utilisateur côté serveur et réservée aux admins."""
    await setup_lovelace(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Famille",
        unique_id="famille",
        data={CONF_NAME: "Famille"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    # Non-admin refusé
    client_ro = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    await client_ro.send_json(
        {"id": 1, "type": f"{DOMAIN}/tour/complete", "seen": True}
    )
    resp_ro = await client_ro.receive_json()
    assert resp_ro["success"] is False
    assert resp_ro["error"]["code"] == "unauthorized"

    # Admin : tour_seen False par défaut, puis True après groupexa/tour/complete
    client = await hass_ws_client(hass)
    await client.send_json({"id": 2, "type": f"{DOMAIN}/state"})
    s1 = await client.receive_json()
    assert s1["success"] is True
    assert s1["result"]["tour_seen"] is False

    await client.send_json({"id": 3, "type": f"{DOMAIN}/tour/complete", "seen": True})
    c1 = await client.receive_json()
    assert c1["success"] is True
    assert c1["result"]["tour_seen"] is True

    await client.send_json({"id": 4, "type": f"{DOMAIN}/state"})
    s2 = await client.receive_json()
    assert s2["result"]["tour_seen"] is True


async def test_debounced_sync_coalesces_and_cancels_cleanly(
    hass: HomeAssistant,
    lovelace_storage,
) -> None:
    """request_sync regroupe plusieurs appels rapprochés et stop_scheduler annule sans fuite."""
    await setup_lovelace(hass)
    entry = MockConfigEntry(
        domain=DOMAIN, title="Famille", unique_id="famille", data={CONF_NAME: "Famille"}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    manager = hass.data[DOMAIN]
    sync_spy = AsyncMock(return_value={})
    orig_sync = manager.async_sync
    manager.async_sync = sync_spy
    try:
        for _ in range(5):
            manager.request_sync(delay=0.05)
        await asyncio.sleep(0.12)
        await hass.async_block_till_done()
        assert sync_spy.await_count == 1

        # Annulation propre avant exécution
        manager.request_sync(delay=60.0)
        manager.stop_scheduler()
        assert manager._unsub_debounce is None
    finally:
        manager.async_sync = orig_sync


async def test_load_performance_30_groups_50_users_20_dashboards_no_redundant_writes(
    hass: HomeAssistant,
    lovelace_storage,
) -> None:
    """Test de charge : 30 groupes, 50 utilisateurs, 20 dashboards x 10 vues, 0 écriture inutile au 2e sync."""
    await setup_lovelace(hass)

    class _MemDashboard:
        mode = MODE_STORAGE

        def __init__(self, url_path: str, views: list[dict]) -> None:
            self.url_path = url_path
            self.config = {"title": url_path, "views": views}
            self.save_calls = 0

        async def async_load(self, force: bool = False) -> dict:
            return self.config

        async def async_save(self, config: dict) -> None:
            self.save_calls += 1
            self.config = config

    # 20 dashboards x 10 vues = 200 vues
    dashboards: dict[str, _MemDashboard] = {}
    all_view_keys: list[str] = []
    for d in range(20):
        dpath = f"dash-{d}"
        views = [{"title": f"Vue {v}", "path": f"v{v}", "cards": []} for v in range(10)]
        dashboards[dpath] = _MemDashboard(dpath, views)
        for v in range(10):
            all_view_keys.append(f"{dpath}|v{v}")
    hass.data[LOVELACE_DATA].dashboards.clear()
    hass.data[LOVELACE_DATA].dashboards.update(dashboards)

    # 50 utilisateurs non-admin
    user_ids: list[str] = []
    for i in range(50):
        u = await hass.auth.async_create_user(f"User {i}", group_ids=[GROUP_ID_USER])
        user_ids.append(u.id)

    # 30 groupes (sans lancer async_setup sur chacun pour mesurer la sync globale proprement)
    first_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Groupe 0",
        unique_id="groupe_0",
        data={CONF_NAME: "Groupe 0"},
        options={CONF_USERS: user_ids[0:5], CONF_VIEWS: all_view_keys[0:10]},
    )
    first_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(first_entry.entry_id)
    await hass.async_block_till_done()

    for g in range(1, 30):
        e = MockConfigEntry(
            domain=DOMAIN,
            title=f"Groupe {g}",
            unique_id=f"groupe_{g}",
            data={CONF_NAME: f"Groupe {g}"},
            options={
                CONF_USERS: user_ids[(g * 2) % 45 : ((g * 2) % 45) + 5],
                CONF_VIEWS: all_view_keys[(g * 6) % 190 : ((g * 6) % 190) + 10],
            },
        )
        e.add_to_hass(hass)

    manager = hass.data[DOMAIN]
    for dash in dashboards.values():
        dash.save_calls = 0

    t0 = time.perf_counter()
    res1 = await manager.async_sync()
    dt1 = time.perf_counter() - t0
    assert dt1 < 10.0, f"Première sync trop lente : {dt1:.2f}s"
    assert len(res1["updated"]) > 0

    # Deuxième sync identique : 0 écriture de dashboard et 0 sauvegarde supplémentaire
    for dash in dashboards.values():
        dash.save_calls = 0
    t1 = time.perf_counter()
    res2 = await manager.async_sync()
    dt2 = time.perf_counter() - t1
    assert dt2 < 5.0, f"Deuxième sync trop lente : {dt2:.2f}s"
    assert sum(d.save_calls for d in dashboards.values()) == 0
    assert res2["updated"] == []
    assert res2["backups"] == []


def test_frontend_6_languages_styles_a11y_and_perf_guards() -> None:
    """Parité 6 langues frontend/carte + styles classic/glass/minimal + A11y + shouldUpdate."""
    fe = Path("custom_components/groupexa/frontend")
    tr = json.loads((fe / "translations.json").read_text(encoding="utf-8"))
    langs = ["fr", "en", "de", "es", "it", "nl"]
    assert set(tr.keys()) == set(langs)
    base_keys = set(tr["en"].keys())
    for lang in langs:
        assert set(tr[lang].keys()) == base_keys
        for k, v in tr[lang].items():
            assert isinstance(v, str) and v.strip(), f"{lang}.{k}"
            assert set(re.findall(r"\{(\w+)\}", v)) == set(
                re.findall(r"\{(\w+)\}", tr["en"][k])
            ), f"{lang}.{k}"

    card_src = (fe / "groupexa-card.js").read_text(encoding="utf-8")
    for st in ('"classic"', '"glass"', '"minimal"'):
        assert st in card_src
    assert "@supports not (backdrop-filter:" in card_src
    assert "shouldUpdate(" in card_src
    assert "prefers-reduced-motion" in card_src
    for lang in langs:
        assert f"  {lang}: {{" in card_src

    panel_src = (fe / "groupexa-panel.js").read_text(encoding="utf-8")
    assert 'role="tablist"' in panel_src
    assert "prefers-reduced-motion" in panel_src
    assert "groupexa/tour/complete" in panel_src
    assert "gx-tour-btn" in panel_src
