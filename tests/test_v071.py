"""Tests 0.7.2 : zip HACS, libellés et groupe Administrateurs automatique."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import shutil
import zipfile
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.groupexa.admin_group import (
    ADMIN_NAMES,
    async_admin_ids,
    async_get_admin_manager,
    is_admin_group,
)
from custom_components.groupexa.const import ADMIN_UNIQUE_ID, DOMAIN
from custom_components.groupexa.lovelace_sync import entry_settings

from .conftest import setup_lovelace, views_of

ROOT = Path(__file__).resolve().parent.parent
COMPONENT = ROOT / "custom_components" / "groupexa"


def load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def build_module() -> Any:
    spec = importlib.util.spec_from_file_location(
        "groupexa_build_release", ROOT / "scripts" / "build_release.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def admins(hass: HomeAssistant) -> list[Any]:
    return [e for e in hass.config_entries.async_entries(DOMAIN) if is_admin_group(e)]


async def setup(
    hass: HomeAssistant,
    title: str = "Famille",
    *,
    minor_version: int = 2,
    users: list[str] | None = None,
) -> MockConfigEntry:
    await setup_lovelace(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=title,
        unique_id=title.lower(),
        version=1,
        minor_version=minor_version,
        data={
            "name": title,
            "users": users or [],
            "persons": [],
            "views": ["lovelace|jardin"],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.fixture
def release_root(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    (root / "custom_components").mkdir(parents=True)
    shutil.copytree(COMPONENT, root / "custom_components" / "groupexa")
    shutil.copy(ROOT / "hacs.json", root / "hacs.json")
    return root


def test_release_zip_layout(release_root: Path, tmp_path: Path) -> None:
    module = build_module()
    source = release_root / "custom_components" / "groupexa"
    cache = source / "__pycache__"
    cache.mkdir(exist_ok=True)
    (cache / "x.pyc").write_bytes(b"x")
    (source / "orphan.pyc").write_bytes(b"x")
    (source / ".DS_Store").write_bytes(b"x")
    hacs = load(release_root / "hacs.json")
    assert hacs["zip_release"] is True
    assert hacs["filename"] == "groupexa.zip"
    version = load(source / "manifest.json")["version"]
    assert version == "0.7.3"

    out = module.build(tmp_path / "one", f"v{version}", release_root)
    assert out.name == "groupexa.zip"
    with zipfile.ZipFile(out) as archive:
        names = archive.namelist()
        assert {"manifest.json", "__init__.py", "frontend/groupexa-panel.js"} <= set(
            names
        )
        assert not any(n.startswith("custom_components/") for n in names)
        assert not any(
            "__pycache__" in n or n.endswith((".pyc", ".pyo", ".DS_Store"))
            for n in names
        )
        assert json.loads(archive.read("manifest.json"))["domain"] == DOMAIN
        expected = {
            p.relative_to(source).as_posix()
            for p in source.rglob("*")
            if p.is_file()
            and "__pycache__" not in p.parts
            and p.suffix not in (".pyc", ".pyo")
            and p.name != ".DS_Store"
        }
        assert set(names) == expected
    again = module.build(tmp_path / "two", version, release_root)
    assert out.read_bytes() == again.read_bytes()

    with pytest.raises(SystemExit, match="ne correspond pas"):
        module.build(tmp_path / "bad", "v9.9.9", release_root)
    assert not (tmp_path / "bad").exists()


def test_release_zip_rejects_invalid_content(
    release_root: Path, tmp_path: Path
) -> None:
    module = build_module()
    source = release_root / "custom_components" / "groupexa"
    link = source / "link.txt"
    link.symlink_to(source / "manifest.json")
    with pytest.raises(SystemExit, match="Lien symbolique"):
        module.build(tmp_path / "out", None, release_root)
    link.unlink()

    (source / "__init__.py").unlink()
    with pytest.raises(SystemExit, match="Fichiers manquants"):
        module.build(tmp_path / "out", None, release_root)

    (release_root / "hacs.json").write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit, match="zip_release"):
        module.build(tmp_path / "out", None, release_root)


def test_release_script_cli(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = build_module()
    monkeypatch.setattr(
        "sys.argv",
        ["build_release.py", "--tag", "v0.7.3", "--output-dir", str(tmp_path)],
    )
    module.main()
    assert (tmp_path / "groupexa.zip").is_file()
    assert "groupexa.zip" in capsys.readouterr().out


def test_add_button_labels_and_integration_type() -> None:
    expected = {
        "en": "Add group",
        "fr": "Ajouter un groupe",
        "de": "Gruppe hinzufügen",
        "es": "Añadir grupo",
        "it": "Aggiungi gruppo",
        "nl": "Groep toevoegen",
    }
    assert load(COMPONENT / "manifest.json")["integration_type"] == "service"
    en = load(COMPONENT / "translations" / "en.json")
    assert load(COMPONENT / "strings.json") == en
    frontend = load(COMPONENT / "frontend" / "translations.json")
    for lang, label in expected.items():
        data = load(COMPONENT / "translations" / f"{lang}.json")
        assert data["config"]["initiate_flow"]["user"] == label
        assert data["config"]["abort"]["admin_group_managed"]
        assert set(data["options"]["step"]["admins"]["data"]) == {
            "views",
            "icon",
            "color",
        }
        for key in ("admin_group_members", "admin_group_rename", "admin_group_delete"):
            assert data["exceptions"][key]["message"]
        for key in (
            "admin_group_managed",
            "admin_group_hint",
            "admin_group_delete",
            "admin_group_rename",
        ):
            assert frontend[lang][key]
        assert frontend[lang]["admin_group_managed"]


@pytest.mark.parametrize(
    ("language", "expected"),
    [*ADMIN_NAMES.items(), ("fr-CA", "Administrateurs"), ("pl", "Admins")],
)
async def test_first_group_creates_localized_admin_group(
    hass: HomeAssistant,
    lovelace_storage: dict[str, Any],
    hass_admin_user: Any,
    language: str,
    expected: str,
) -> None:
    hass.config.language = language
    await setup_lovelace(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}, data={"name": "Famille"}
    )
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    (admin,) = admins(hass)
    assert admin.title == expected
    assert admin.unique_id == ADMIN_UNIQUE_ID
    assert admin.state is ConfigEntryState.LOADED
    assert admin.data["icon"] == "mdi:shield-account"
    assert admin.data["color"] == "#5e35b1"
    assert entry_settings(admin)["users"] == await async_admin_ids(hass)
    assert hass_admin_user.id in entry_settings(admin)["users"]
    entities = er.async_entries_for_config_entry(er.async_get(hass), admin.entry_id)
    assert any(e.domain == "sensor" for e in entities)


@pytest.mark.parametrize("minor_version", [1, 2])
async def test_existing_installation_gets_single_admin_group(
    hass: HomeAssistant,
    lovelace_storage: dict[str, Any],
    hass_admin_user: Any,
    hass_read_only_user: Any,
    minor_version: int,
) -> None:
    await hass.auth.async_create_system_user("Système", group_ids=["system-admin"])
    inactive = await hass.auth.async_create_user("Inactif", group_ids=["system-admin"])
    await hass.auth.async_update_user(inactive, is_active=False)
    family = await setup(
        hass,
        "Famille",
        minor_version=minor_version,
        users=[hass_read_only_user.id],
    )
    (admin,) = admins(hass)
    assert entry_settings(family)["users"] == [hass_read_only_user.id]
    assert entry_settings(family)["views"] == ["lovelace|jardin"]
    members = entry_settings(admin)["users"]
    assert hass_admin_user.id in members
    assert hass_read_only_user.id not in members
    assert inactive.id not in members
    for uid in members:
        user = await hass.auth.async_get_user(uid)
        assert user is not None and user.is_admin and not user.system_generated

    second = await setup(hass, "Amis")
    duplicate = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": "admins"},
        data={"name": "Admins"},
    )
    assert duplicate["type"] == "abort"
    assert duplicate["reason"] == "already_configured"

    manager = async_get_admin_manager(hass)
    assert manager is not None
    await asyncio.gather(
        manager.async_ensure(create=True), manager.async_ensure(create=True)
    )
    assert await hass.config_entries.async_reload(admin.entry_id)
    await hass.async_block_till_done()
    assert [e.entry_id for e in admins(hass)] == [admin.entry_id]

    same_name = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}, data={"name": admin.title}
    )
    assert same_name["type"] == "abort"
    assert same_name["reason"] == "already_configured"
    assert second.entry_id


async def test_existing_name_conflict_preserves_manual_group(
    hass: HomeAssistant, lovelace_storage: dict[str, Any], hass_admin_user: Any
) -> None:
    hass.config.language = "fr"
    manual = await setup(hass, "Administrateurs", users=[hass_admin_user.id])
    (admin,) = admins(hass)
    assert manual.title == "Administrateurs (2)"
    # Recrée un conflit avec plusieurs suffixes déjà utilisés.
    hass.config_entries.async_update_entry(
        manual,
        title="Administrateurs",
        unique_id="administrateurs",
        data={**manual.data, "name": "Administrateurs"},
    )
    await hass.async_block_till_done()
    await setup(hass, "Administrateurs (2)")
    await hass.config_entries.async_remove(admin.entry_id)
    await hass.async_block_till_done()
    (admin,) = admins(hass)
    assert admin.title == "Administrateurs"
    assert manual.title.startswith("Administrateurs (")
    assert manual.title != "Administrateurs (2)"
    assert entry_settings(manual)["users"] == [hass_admin_user.id]
    assert entry_settings(manual)["views"] == ["lovelace|jardin"]


async def test_admin_membership_follows_users(
    hass: HomeAssistant,
    lovelace_storage: dict[str, Any],
    hass_admin_user: Any,
    hass_read_only_user: Any,
    hass_ws_client: Any,
) -> None:
    await setup(hass)
    (admin,) = admins(hass)
    assert hass_read_only_user.id not in entry_settings(admin)["users"]

    client = await hass_ws_client(hass)
    await client.send_json(
        {
            "id": 1,
            "type": "groupexa/group/update",
            "entry_id": admin.entry_id,
            "views": ["lovelace|prive"],
        }
    )
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()

    runtime = hass.data[DOMAIN]
    await hass.auth.async_update_user(hass_read_only_user, group_ids=["system-admin"])
    await hass.async_block_till_done()
    assert hass_read_only_user.id in entry_settings(admin)["users"]
    assert admin.state is ConfigEntryState.LOADED
    assert hass.data[DOMAIN] is runtime

    new = await hass.auth.async_create_user("Nouveau", group_ids=["system-admin"])
    await hass.async_block_till_done()
    assert new.id in entry_settings(admin)["users"]

    await hass.auth.async_update_user(new, is_active=False)
    await hass.async_block_till_done()
    assert new.id not in entry_settings(admin)["users"]
    await hass.auth.async_update_user(new, is_active=True)
    await hass.async_block_till_done()
    assert new.id in entry_settings(admin)["users"]

    await hass.auth.async_update_user(hass_read_only_user, group_ids=["system-users"])
    await hass.async_block_till_done()
    assert hass_read_only_user.id not in entry_settings(admin)["users"]

    await hass.auth.async_remove_user(new)
    await hass.async_block_till_done()
    assert new.id not in entry_settings(admin)["users"]

    # Repli : une synchronisation corrige un changement sans événement.
    await hass.auth.async_deactivate_user(
        await hass.auth.async_create_user("Autre", group_ids=["system-admin"])
    )
    await hass.async_block_till_done()
    quiet = await hass.auth.async_create_user("Silencieux", group_ids=["system-users"])
    await hass.async_block_till_done()
    await hass.auth._store.async_update_user(quiet, group_ids=["system-admin"])
    await runtime.async_sync()
    assert quiet.id in entry_settings(admin)["users"]
    visible = {
        v.get("user")
        for v in views_of(lovelace_storage)[2].get("visible", [])
        if isinstance(v, dict)
    }
    assert quiet.id in visible
    assert entry_settings(admin)["views"] == ["lovelace|prive"]

    for entry in list(hass.config_entries.async_entries(DOMAIN)):
        assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert async_get_admin_manager(hass) is None


async def test_admin_group_is_protected(
    hass: HomeAssistant,
    lovelace_storage: dict[str, Any],
    hass_admin_user: Any,
    hass_read_only_user: Any,
    hass_ws_client: Any,
) -> None:
    hass.config.language = "fr"
    family = await setup(hass)
    (admin,) = admins(hass)
    before = entry_settings(admin)["users"]
    client = await hass_ws_client(hass)
    counter = 0

    async def call(payload: dict[str, Any]) -> dict[str, Any]:
        nonlocal counter
        counter += 1
        await client.send_json({"id": counter, **payload})
        return await client.receive_json()

    state = await call({"type": "groupexa/state"})
    flags = {g["entry_id"]: g["is_admin_group"] for g in state["result"]["groups"]}
    assert flags == {family.entry_id: False, admin.entry_id: True}

    attempts = [
        {"type": "groupexa/group/delete", "entry_id": admin.entry_id},
        {"type": "groupexa/group/rename", "entry_id": admin.entry_id, "name": "X"},
        {"type": "groupexa/group/update", "entry_id": admin.entry_id, "users": []},
        {
            "type": "groupexa/group/update",
            "entry_id": admin.entry_id,
            "persons": ["person.x"],
        },
        {
            "type": "groupexa/group/update",
            "entry_id": admin.entry_id,
            "guest": {"enabled": True},
        },
        {
            "type": "groupexa/member/move",
            "member": hass_admin_user.id,
            "from_entry_id": admin.entry_id,
            "to_entry_id": family.entry_id,
        },
        {
            "type": "groupexa/member/move",
            "member": hass_read_only_user.id,
            "from_entry_id": family.entry_id,
            "to_entry_id": admin.entry_id,
        },
        {"type": "groupexa/invite/create", "entry_id": admin.entry_id},
    ]
    for attempt in attempts:
        response = await call(attempt)
        assert response["success"] is False, attempt
        assert response["error"]["code"] == "admin_group_protected", response
    assert "supprimé" in (await call(attempts[0]))["error"]["message"]

    for service, member in (
        ("add_member", hass_read_only_user.id),
        ("remove_member", hass_admin_user.id),
    ):
        with pytest.raises(ServiceValidationError) as err:
            await hass.services.async_call(
                DOMAIN,
                service,
                {"group": admin.title, "member": member},
                blocking=True,
            )
        assert err.value.translation_key == "admin_group_members"

    reconfigure = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": admin.entry_id}
    )
    assert reconfigure["type"] == "abort"
    assert reconfigure["reason"] == "admin_group_managed"
    assert hass_admin_user.name in reconfigure["description_placeholders"]["members"]

    options = await hass.config_entries.options.async_init(admin.entry_id)
    assert options["type"] == "form"
    assert options["step_id"] == "admins"
    fields = {str(key) for key in options["data_schema"].schema}
    assert fields == {"views", "icon", "color"}
    saved = await hass.config_entries.options.async_configure(
        options["flow_id"],
        user_input={"views": ["lovelace|accueil"], "color": "#123456"},
    )
    assert saved["type"] == "create_entry"
    await hass.async_block_till_done()
    assert entry_settings(admin)["views"] == ["lovelace|accueil"]

    imported = await call(
        {
            "type": "groupexa/import",
            "dry_run": False,
            "payload": {
                "schema_version": 1,
                "groups": [
                    {
                        "name": admin.title,
                        "users": [hass_read_only_user.id],
                        "persons": ["person.x"],
                        "views": ["lovelace|jardin"],
                        "guest": {"enabled": True},
                    }
                ],
            },
        }
    )
    assert imported["success"], imported
    assert imported["result"]["preview"]["warnings"]
    await hass.async_block_till_done()

    hass.config_entries.async_update_entry(admin, title="Autre nom")
    await hass.async_block_till_done()
    assert admin.title == "Administrateurs"
    assert entry_settings(admin)["users"] == before
    assert entry_settings(admin)["persons"] == []
    assert hass.config_entries.async_get_entry(admin.entry_id) is admin


async def test_native_removal_recreates_unless_uninstalling(
    hass: HomeAssistant, lovelace_storage: dict[str, Any], hass_admin_user: Any
) -> None:
    family = await setup(hass)
    (admin,) = admins(hass)
    await hass.config_entries.async_remove(admin.entry_id)
    await hass.async_block_till_done()
    (recreated,) = admins(hass)
    assert recreated.unique_id == ADMIN_UNIQUE_ID
    assert hass_admin_user.id in entry_settings(recreated)["users"]

    await hass.config_entries.async_remove(family.entry_id)
    await hass.async_block_till_done()
    assert admins(hass)
    await hass.config_entries.async_remove(recreated.entry_id)
    await hass.async_block_till_done()
    assert hass.config_entries.async_entries(DOMAIN) == []
    assert async_get_admin_manager(hass) is None


async def test_admin_manager_edge_cases(
    hass: HomeAssistant,
    lovelace_storage: dict[str, Any],
    hass_admin_user: Any,
    caplog: pytest.LogCaptureFixture,
) -> None:
    await setup(hass)
    (admin,) = admins(hass)
    manager = async_get_admin_manager(hass)
    assert manager is not None

    with patch(
        "custom_components.groupexa.admin_group.async_admin_ids",
        side_effect=RuntimeError("boom"),
    ):
        manager.schedule()
        manager.schedule()
        await hass.async_block_till_done()
    assert "Impossible de synchroniser" in caplog.text

    hass.config_entries.async_update_entry(
        admin,
        data={
            **admin.data,
            "persons": ["person.x"],
            "guest": {"enabled": True},
        },
    )
    await hass.async_block_till_done()
    await manager.async_update_members()
    await hass.async_block_till_done()
    assert entry_settings(admin)["persons"] == []
    assert not entry_settings(admin)["guest"].get("enabled")

    # Options : les valeurs remplacées sont également corrigées.
    hass.config_entries.async_update_entry(
        admin,
        options={
            **admin.options,
            "users": [],
            "persons": ["person.y"],
            "guest": {"enabled": True},
        },
    )
    await manager.async_update_members()
    await hass.async_block_till_done()
    assert entry_settings(admin)["users"] == await async_admin_ids(hass)
    assert entry_settings(admin)["persons"] == []
    assert not entry_settings(admin)["guest"].get("enabled")

    with patch.object(hass.auth, "async_get_users", return_value=[]):
        options = await hass.config_entries.options.async_init(admin.entry_id)
        assert options["description_placeholders"]["members"] == "No administrators"
        hass.config_entries.options.async_abort(options["flow_id"])


async def test_pending_admin_task_after_stop(
    hass: HomeAssistant, lovelace_storage: dict[str, Any]
) -> None:
    await setup(hass)
    manager = async_get_admin_manager(hass)
    assert manager is not None
    manager.schedule()
    for entry in list(hass.config_entries.async_entries(DOMAIN)):
        await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    manager.schedule()
    await manager.async_update_members()
    await manager.async_ensure(create=True)
    assert not manager.active
