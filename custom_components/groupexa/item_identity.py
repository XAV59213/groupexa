"""Repérage stable des cartes et sections Lovelace par empreinte de contenu.

Pourquoi pas une clé personnalisée dans la config de la carte/section ?
Dans Home Assistant, les éditeurs visuels de cartes (superstruct) valident
strictement les clés de niveau supérieur et peuvent rejeter ou supprimer toute
clé inconnue. Groupexa n'injecte donc jamais de clé propriétaire dans le YAML
Lovelace : il calcule une empreinte déterministe du contenu (en excluant
`visibility`) et la réconcilie de façon tolérante après réordonnancement,
insertion ou modification mineure.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from .const import DEFAULT_DASHBOARD, VIEW_SEP

SECTION_FP_PREFIX = "sfp:"
CARD_FP_PREFIX = "cfp:"


def _normalize_entities(raw: Any) -> list[str]:
    """Extrait une liste triée d'identifiants d'entités d'une config de carte."""
    if not isinstance(raw, list):
        return []
    out: list[str] = []
    for item in raw:
        if isinstance(item, str) and item.strip():
            out.append(item.strip())
        elif isinstance(item, dict):
            ent = item.get("entity")
            if isinstance(ent, str) and ent.strip():
                out.append(ent.strip())
    return out


def card_semantic_signature(card: dict[str, Any]) -> dict[str, Any]:
    """Extrait les champs sémantiques stables d'une carte (hors visibility)."""
    sig: dict[str, Any] = {}
    for field in (
        "type",
        "title",
        "name",
        "heading",
        "entity",
        "content",
        "camera_image",
        "camera_view",
        "url",
        "chart_type",
        "icon",
    ):
        val = card.get(field)
        if isinstance(val, str) and val.strip():
            sig[field] = val.strip()
    entities = _normalize_entities(card.get("entities"))
    if entities:
        sig["entities"] = entities
    # Si la carte est un conteneur (stack, grid, conditional), inclure les types enfants
    nested = card.get("cards")
    if isinstance(nested, list) and nested:
        sig["child_fps"] = [card_fingerprint(c) for c in nested if isinstance(c, dict)]
    inner = card.get("card")
    if isinstance(inner, dict):
        sig["inner_fp"] = card_fingerprint(inner)
    return sig


def card_fingerprint(card: dict[str, Any]) -> str:
    """Calcule une empreinte stable (12 car. hex) d'une carte Lovelace."""
    sig = card_semantic_signature(card)
    payload = json.dumps(sig, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def section_semantic_signature(section: dict[str, Any]) -> dict[str, Any]:
    """Extrait les champs sémantiques stables d'une section (hors visibility)."""
    sig: dict[str, Any] = {}
    for field in ("type", "title"):
        val = section.get(field)
        if isinstance(val, str) and val.strip():
            sig[field] = val.strip()
    cards = section.get("cards")
    if isinstance(cards, list):
        if cards and isinstance(cards[0], dict) and cards[0].get("type") == "heading":
            heading = cards[0].get("heading")
            if isinstance(heading, str) and heading.strip():
                sig["heading"] = heading.strip()
        sig["card_fps"] = sorted(
            card_fingerprint(c) for c in cards if isinstance(c, dict)
        )
    return sig


def section_fingerprint(section: dict[str, Any]) -> str:
    """Calcule une empreinte stable (12 car. hex) d'une section Lovelace."""
    sig = section_semantic_signature(section)
    payload = json.dumps(sig, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:12]


def is_legacy_index_item_key(key: str) -> bool:
    """Indique si une clé d'élément provient du format 0.3.0 basé sur l'index."""
    parts = key.split(VIEW_SEP)
    if len(parts) < 3:
        return False
    return any(
        (p.startswith("s:") and p[2:].isdigit())
        or (p.startswith("c:") and p[2:].isdigit())
        for p in parts[2:]
    )


def is_stable_item_key(key: str) -> bool:
    """Indique si une clé d'élément utilise une empreinte stable (sfp:/cfp:)."""
    parts = key.split(VIEW_SEP)
    if len(parts) != 3:
        return False
    token = parts[2]
    return token.startswith((SECTION_FP_PREFIX, CARD_FP_PREFIX))


def parse_stable_item_key(key: str) -> tuple[str, str, str, str] | None:
    """Décompose 'dashboard|view|sfp:<hash>[~n]' en (dashboard, view, kind, token)."""
    parts = key.split(VIEW_SEP)
    if len(parts) != 3:
        return None
    dashboard = parts[0] or DEFAULT_DASHBOARD
    view = parts[1]
    token = parts[2]
    if token.startswith(SECTION_FP_PREFIX):
        return dashboard, view, "section", token
    if token.startswith(CARD_FP_PREFIX):
        return dashboard, view, "card", token
    return None


def index_view_items(
    dashboard: str, view_ref_str: str, view: dict[str, Any]
) -> dict[str, dict[str, Any]]:
    """Indexe toutes les sections et cartes d'une vue par clé stable unique.

    Retourne {stable_key: {"obj": dict, "kind": "section"|"card",
                           "section_idx": int|None, "card_idx": int|None,
                           "legacy_key": str, "sig": dict}}.
    """
    result: dict[str, dict[str, Any]] = {}
    seen_counts: dict[str, int] = {}

    def _alloc_key(prefix: str, fp: str) -> str:
        base = f"{dashboard}{VIEW_SEP}{view_ref_str}{VIEW_SEP}{prefix}{fp}"
        count = seen_counts.get(base, 0) + 1
        seen_counts[base] = count
        return base if count == 1 else f"{base}~{count}"

    sections = view.get("sections")
    if isinstance(sections, list):
        for s_idx, sec in enumerate(sections):
            if not isinstance(sec, dict):
                continue
            s_fp = section_fingerprint(sec)
            s_key = _alloc_key(SECTION_FP_PREFIX, s_fp)
            result[s_key] = {
                "obj": sec,
                "kind": "section",
                "section_idx": s_idx,
                "card_idx": None,
                "legacy_key": f"{dashboard}{VIEW_SEP}{view_ref_str}{VIEW_SEP}s:{s_idx}",
                "sig": section_semantic_signature(sec),
            }
            cards = sec.get("cards")
            if isinstance(cards, list):
                for c_idx, card in enumerate(cards):
                    if not isinstance(card, dict):
                        continue
                    c_fp = card_fingerprint(card)
                    c_key = _alloc_key(CARD_FP_PREFIX, c_fp)
                    result[c_key] = {
                        "obj": card,
                        "kind": "card",
                        "section_idx": s_idx,
                        "card_idx": c_idx,
                        "legacy_key": (
                            f"{dashboard}{VIEW_SEP}{view_ref_str}"
                            f"{VIEW_SEP}s:{s_idx}{VIEW_SEP}c:{c_idx}"
                        ),
                        "sig": card_semantic_signature(card),
                    }

    direct_cards = view.get("cards")
    if isinstance(direct_cards, list):
        for c_idx, card in enumerate(direct_cards):
            if not isinstance(card, dict):
                continue
            c_fp = card_fingerprint(card)
            c_key = _alloc_key(CARD_FP_PREFIX, c_fp)
            result[c_key] = {
                "obj": card,
                "kind": "card",
                "section_idx": None,
                "card_idx": c_idx,
                "legacy_key": f"{dashboard}{VIEW_SEP}{view_ref_str}{VIEW_SEP}c:{c_idx}",
                "sig": card_semantic_signature(card),
            }

    return result


def _similarity(sig_a: dict[str, Any], sig_b: dict[str, Any]) -> float:
    """Score de ressemblance [0..1] entre deux signatures sémantiques."""
    if not sig_a or not sig_b:
        return 0.0
    if sig_a.get("type") and sig_b.get("type") and sig_a["type"] != sig_b["type"]:
        return 0.0
    score = 0.0
    weight = 0.0
    for field, w in (
        ("type", 0.25),
        ("title", 0.35),
        ("name", 0.35),
        ("heading", 0.35),
        ("entity", 0.45),
    ):
        va, vb = sig_a.get(field), sig_b.get(field)
        if va or vb:
            weight += w
            if va and vb and va == vb:
                score += w
    for list_field, w in (("entities", 0.5), ("card_fps", 0.5)):
        la = set(sig_a.get(list_field) or [])
        lb = set(sig_b.get(list_field) or [])
        if la or lb:
            weight += w
            score += w * (len(la & lb) / len(la | lb))
    return score / weight if weight > 0 else 0.0


def reconcile_item_in_view(
    target_key: str,
    indexed: dict[str, dict[str, Any]],
    stored_meta: dict[str, Any] | None = None,
    last_condition: dict[str, Any] | None = None,
) -> tuple[str, dict[str, Any]] | None:
    """Retrouve un élément géré dans une vue, avec réconciliation tolérante.

    1. Correspondance exacte sur la clé stable (survit aux réordonnancements / insertions).
    2. Correspondance sur la condition Groupexa déjà présente sur un objet du même type.
    3. Correspondance floue sur la signature sémantique (modification mineure du titre/entités)
       uniquement si un candidat unique dépasse le seuil de confiance (0.6).
    """
    if target_key in indexed:
        return target_key, indexed[target_key]

    parsed = parse_stable_item_key(target_key)
    if parsed is None:
        return None
    _, _, expected_kind, _ = parsed
    candidates = [
        (k, info) for k, info in indexed.items() if info["kind"] == expected_kind
    ]
    if not candidates:
        return None

    # 2. Recherche par last_condition encore présente sur la carte/section
    if isinstance(last_condition, dict):
        cond_matches = [
            (k, info)
            for k, info in candidates
            if isinstance(info["obj"].get("visibility"), list)
            and last_condition in info["obj"]["visibility"]
        ]
        if len(cond_matches) == 1:
            return cond_matches[0]

    # 3. Réconciliation sémantique tolérante
    prev_sig = (stored_meta or {}).get("sig")
    if isinstance(prev_sig, dict):
        scored = [
            (_similarity(prev_sig, info["sig"]), k, info) for k, info in candidates
        ]
        scored.sort(key=lambda x: x[0], reverse=True)
        if (
            scored
            and scored[0][0] >= 0.6
            and (len(scored) == 1 or (scored[0][0] - scored[1][0]) >= 0.15)
        ):
            return scored[0][1], scored[0][2]

    return None
