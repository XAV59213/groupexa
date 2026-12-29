"""Vérifie que l'intégration est entièrement traduite en français et en anglais."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import translation
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.groupexa.const import DOMAIN

from .conftest import setup_lovelace

BASE = Path(__file__).parent.parent / "custom_components" / DOMAIN


def flat(data: dict, prefix: str = "") -> dict[str, str]:
    """Aplatit un arbre de traduction."""
    result: dict[str, str] = {}
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            result.update(flat(value, path))
        else:
            result[path] = value
    return result


def load(name: str) -> dict:
    return json.loads((BASE / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("language", ["fr", "en", "de", "es", "it", "nl"])
def test_translation_keys_match(language: str) -> None:
    """Mêmes clés et mêmes variables que strings.json, sans texte vide."""
    strings = flat(load("strings.json"))
    translated = flat(load(f"translations/{language}.json"))
    assert translated.keys() == strings.keys()
    for key, value in translated.items():
        assert isinstance(value, str) and value.strip(), key
        assert set(re.findall(r"{(w+)}", value)) == set(
            re.findall(r"{(w+)}", strings[key])
        ), key


def test_services_are_translated() -> None:
    """Les textes des services sont dans les traductions, pas dans services.yaml."""
    services = yaml.safe_load((BASE / "services.yaml").read_text(encoding="utf-8"))
    strings = load("strings.json")["services"]
    assert services.keys() == strings.keys()
    for name, service in services.items():
        assert "name" not in service and "description" not in service
        fields = service.get("fields") or {}
        assert fields.keys() == (strings[name].get("fields") or {}).keys()
        for field in fields.values():
            assert "name" not in field and "description" not in field


@pytest.mark.parametrize(
    ("language", "sensor_name", "attribute", "admin_message"),
    [
        (
            "fr",
            "Membres présents",
            "Nombre de membres",
            (
                "Seuls les administrateurs peuvent gérer les groupes "
                "et les vues de Groupexa."
            ),
        ),
        (
            "en",
            "Members present",
            "Number of members",
            "Only administrators can manage Groupexa groups and views.",
        ),
    ],
)
async def test_entity_and_errors_follow_language(
    hass: HomeAssistant,
    lovelace_storage,
    hass_read_only_user,
    language: str,
    sensor_name: str,
    attribute: str,
    admin_message: str,
) -> None:
    """Le nom du capteur, ses attributs et les erreurs suivent la langue de HA."""
    hass.config.language = language
    await setup_lovelace(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Famille",
        unique_id="famille",
        data={
            "name": "Famille",
            "users": ["unknown-user"],
            "persons": [],
            "views": ["lovelace|disparue"],
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    entity_id = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_present_members"
    )
    assert entity_id
    assert hass.states.get(entity_id).attributes["friendly_name"] == (
        f"Famille {sensor_name}"
    )
    entities = await translation.async_get_translations(
        hass, language, "entity", {DOMAIN}
    )
    assert (
        entities[
            f"component.{DOMAIN}.entity.sensor.present_members.state_attributes."
            "member_count.name"
        ]
        == attribute
    )

    labels = await translation.async_get_translations(
        hass, language, "exceptions", {DOMAIN}
    )
    assert (
        labels[f"component.{DOMAIN}.exceptions.admin_required.message"] == admin_message
    )
    with pytest.raises(Unauthorized) as exc:
        await hass.services.async_call(
            DOMAIN,
            "sync",
            {},
            blocking=True,
            context=Context(user_id=hass_read_only_user.id),
        )
    assert exc.value.translation_domain == DOMAIN
    assert exc.value.translation_key == "admin_required"

    expected = load(f"translations/{language}.json")["selector"]
    assert (
        hass.data[DOMAIN].last_result["skipped"][0]["message"]
        == (expected["skip_reason"]["options"]["vue_introuvable"])
    )
    result = await hass.config_entries.options.async_init(entry.entry_id)
    schema = result["data_schema"].schema
    views = next(v for k, v in schema.items() if str(k) == "views")
    assert {
        "value": "lovelace|disparue",
        "label": expected["labels"]["options"]["missing_view"].format(
            view="lovelace|disparue"
        ),
    } in views.config["options"]


def test_panel_translations_parity() -> None:
    """Les traductions du panneau latéral (fr, en, de, es, it, nl) ont exactement les mêmes clés."""
    panel_i18n = json.loads(
        (BASE / "frontend" / "translations.json").read_text(encoding="utf-8")
    )
    expected_langs = {"fr", "en", "de", "es", "it", "nl"}
    assert set(panel_i18n.keys()) == expected_langs
    en = panel_i18n["en"]
    for lang in expected_langs:
        cur = panel_i18n[lang]
        assert cur.keys() == en.keys(), lang
        for key in en:
            assert isinstance(cur[key], str) and cur[key].strip(), f"{lang}.{key}"
            assert set(re.findall(r"\{(\w+)\}", cur[key])) == set(
                re.findall(r"\{(\w+)\}", en[key])
            ), f"{lang}.{key}"
