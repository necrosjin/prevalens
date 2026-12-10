"""Topic lenses: ways into a thesis topic other than the topic map, and their starter items.

The wording and starter items now live in the field packs (research/packs). This module gives the lens
structure of any pack, with each lens's code prefix; with no pack named it gives the health pack, which
holds the original content.

Every starter item begins as "to verify". The text says what the item is, why a thesis on it could
matter, and example topics. It deliberately contains no figures (prevalence, dates of plans, counts):
those must come from sources found while verifying the item, so nothing here can be quoted as fact.

framing_hint says how an item fills a research question when topic ideas are combined:
  role          exposure | population | setting | data | method | economic | context
  question_type, design, measure, unit   suggestions for the Question & design tab (keys in design.py)
"""
from __future__ import annotations

from . import packs


def lenses_for(pack_key: str = "health") -> list[dict]:
    pack = packs.load(pack_key)
    return [{"key": k, "prefix": packs.LENS_PREFIX[k], **pack["lenses"][k]} for k in packs.LENS_KEYS]


def starter_for(pack_key: str = "health") -> dict[str, list[dict]]:
    return packs.load(pack_key)["lens_items"]


LENSES: list[dict] = lenses_for("health")
STARTER: dict[str, list[dict]] = starter_for("health")


def validate(pack_key: str = "health") -> None:
    """Raises if the pack breaks the format rules (see packs.validate)."""
    problems = packs.validate(packs.load(pack_key))
    if problems:
        raise AssertionError(f"Field pack {pack_key!r} has problems: " + "; ".join(problems[:5]))
