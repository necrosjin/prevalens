"""The student's profile: who they are, where they study, and which field pack the app is set up for.

Everything that used to be written into the app for one student (the university, the supervisor, the
country, the currency, the provinces) now comes from here, so any biology student can use the app.
"""
from __future__ import annotations

import re
import sqlite3
from datetime import date
from typing import Any

from ..db.connection import write_tx
from ..research import countries as C
from .audit import log_change
from .common import Actor, RuleViolation, dumps, loads, now_iso

# Setup offers the first three; the others stay for profiles saved with them.
DEGREES = ("Bachelor's", "Master's", "PhD", "BS", "MS", "M.Phil", "MSc", "Other")
FIELDS = ("student", "degree", "programme", "university", "department", "supervisor", "country", "currency",
          "region_label", "regions", "field_pack", "skills", "goal", "finish_by",
          "onboarded")

BLANK = {"student": "", "degree": "", "programme": "", "university": "", "department": "", "supervisor": "",
         "country": "", "currency": "", "region_label": "Region", "regions": [], "field_pack": "", "skills": "",
         "goal": "", "finish_by": "", "onboarded": False}


def _raw(conn: sqlite3.Connection) -> dict | None:
    row = conn.execute("SELECT value FROM settings WHERE key = 'profile'").fetchone()
    return None if row is None else loads(row["value"], {})


def get_profile(conn: sqlite3.Connection) -> dict:
    """The profile with every field present, plus what follows from it: country_name, world_region, studies (the
    degree and its subject in words) and plain (the field pack has no map, lenses or method check). None of these
    is stored."""
    p = {**BLANK, **(_raw(conn) or {})}
    try:
        c = C.country(p["country"])
        p["country_name"], p["world_region"] = c["name"], c["region"]
    except KeyError:
        p["country_name"], p["world_region"] = "", ""
    degree = "" if p["degree"] == "Other" else p["degree"]
    p["studies"] = (p["programme"] if p["programme"].startswith(degree) else
                    ", ".join(x for x in (degree, p["programme"]) if x))
    from ..research import packs
    p["plain"] = p["field_pack"] in packs.PACK_KEYS and bool(packs.load(p["field_pack"]).get("plain"))
    return p


# ------------------------------------------------------------------ a subject with no map or method check
METHOD_NOT_CHECKED = "Your method is not checked. Ask your supervisor."


def is_plain(conn: sqlite3.Connection) -> bool:
    return get_profile(conn)["plain"]


def refuse_plain(conn: sqlite3.Connection) -> None:
    """The one guard on everything that a plain field pack does not have."""
    if is_plain(conn):
        raise RuleViolation("The app does not offer this for the student's subject: tell them their method is not checked "
                            "and to ask their supervisor.")


def query_example(conn: sqlite3.Connection, usual: str) -> str:
    """An example search for a message: the usual one, or one that suits a plain pack's subjects."""
    from ..research import packs
    p = get_profile(conn)
    return packs.load(p["field_pack"])["query_example"] if p["plain"] else usual


def clean_profile(value: dict, *, old: dict | None = None) -> dict:
    """Checks a profile (merged over the old one) and returns it with only known fields."""
    if not isinstance(value, dict):
        raise RuleViolation("The profile is a set of named values.")
    p = {**BLANK, **(old or {}), **{k: v for k, v in value.items() if k in FIELDS}}
    for k in ("student", "degree", "programme", "university", "department", "supervisor", "region_label", "goal"):
        p[k] = " ".join(str(p.get(k) or "").split())
    # Lines become one line, since the answer is quoted inside sentences.
    skills = "\n".join(" ".join(x.split()) for x in str(p.get("skills") or "").splitlines() if x.strip())
    p["skills"] = re.sub(r"[,;]?\n", "; ", re.sub(r"(?<=[.!?:])\n", " ", skills))
    finish = str(p.get("finish_by") or "").strip()
    if finish and not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", finish):
        raise RuleViolation("The finish date is a month such as 2027-06.")
    if finish and finish != (old or {}).get("finish_by") and finish < f"{date.today():%Y-%m}":
        raise RuleViolation("The finish date is already in the past.")
    p["finish_by"] = finish
    code = str(p.get("country") or "").strip().upper()
    if code:
        try:
            C.country(code)
        except KeyError:
            raise RuleViolation(f"{code!r} is not a country code the app knows; choose the country from the list.") from None
    p["country"] = code
    cur = str(p.get("currency") or "").strip().upper()
    if cur and not (cur.isalpha() and 3 <= len(cur) <= 4):
        raise RuleViolation("The currency is a 3-letter code such as PKR, USD or EUR.")
    p["currency"] = cur or (C.country(code)["currency"] if code else "")
    regions = p.get("regions") or []
    if isinstance(regions, str):
        regions = regions.replace(";", "\n").splitlines()
    p["regions"] = list(dict.fromkeys(" ".join(str(r).split()) for r in regions if str(r).strip()))
    p["region_label"] = p["region_label"] or "Region"
    from ..research import packs
    if p.get("field_pack") and p["field_pack"] not in packs.PACK_KEYS:
        raise RuleViolation(f"Unknown field {p['field_pack']!r}. Fields: {', '.join(packs.PACK_KEYS)}.")
    p["field_pack"] = p.get("field_pack") or ""
    p["onboarded"] = bool(p.get("onboarded"))
    return {k: p[k] for k in FIELDS}


def save_profile(conn: sqlite3.Connection, actor: Actor, value: dict) -> dict:
    if actor.is_claude:
        raise RuleViolation("Claude cannot change the profile. Ask the student to change it in Settings.")
    old = _raw(conn)
    new = clean_profile(value, old=old)
    if old and old.get("field_pack") and new["field_pack"] != old["field_pack"]:
        raise RuleViolation("The field is set when the app is first set up; change it with a new database "
                            "(Settings > Data) so everything built on it stays consistent.")
    with write_tx(conn):
        conn.execute("""INSERT INTO settings (key, value, updated_at) VALUES ('profile', ?, ?)
                        ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at""",
                     (dumps(new), now_iso()))
        log_change(conn, actor, "setting", "profile", "create" if old is None else "update",
                   None if old is None else {"value": old}, {"value": new})
    return get_profile(conn)


def profile_from_hub_meta(meta: dict) -> dict:
    """A profile built from an old Thesis Hub's 'meta' block. The hub wrote the programme as
    "<programme>, <university>" and the supervisor as "<name>, <department>, <university>". Country,
    currency, skills and goal are read when the hub carries them; nothing is assumed when it does not."""
    meta = meta or {}
    programme, _, university = (meta.get("programme") or "").partition(", ")
    sup_parts = [x.strip() for x in (meta.get("supervisor") or "").split(",")]
    supervisor_name = sup_parts[0] if sup_parts else ""
    department = next((x for x in sup_parts[1:] if x.lower().startswith("department")), "")
    country = str(meta.get("country") or "").strip().upper()
    sub = C.SUBNATIONAL.get(country) or {}
    value = {"student": meta.get("student") or "", "degree": meta.get("degree") or "", "programme": programme,
             "university": meta.get("university") or university, "department": department,
             "supervisor": supervisor_name, "country": country, "currency": meta.get("currency") or "",
             "region_label": sub.get("label") or "Region", "regions": sub.get("regions") or [],
             # The hub format only ever held the health map.
             "field_pack": meta.get("field_pack") or "health",
             "skills": meta.get("skills") or "", "goal": meta.get("goal") or "", "onboarded": True}
    return clean_profile(value)


def ensure_profile(conn: sqlite3.Connection) -> bool:
    """A database made before profiles existed (imported from an old Thesis Hub) gets one, built from its
    'meta' setting. A database that already has a profile is never changed."""
    if _raw(conn) is not None:
        return False
    if not conn.execute("SELECT count(*) FROM settings").fetchone()[0]:
        return False                     # a brand-new database: onboarding makes the profile
    meta = loads((conn.execute("SELECT value FROM settings WHERE key = 'meta'").fetchone() or {"value": "{}"})["value"],
                 {}) or {}
    new = profile_from_hub_meta(meta)
    with write_tx(conn):
        conn.execute("INSERT INTO settings (key, value, updated_at) VALUES ('profile', ?, ?)", (dumps(new), now_iso()))
        log_change(conn, Actor("system", "system", tool="profile"), "setting", "profile", "create", None,
                   {"value": new, "note": "Profile made from the hub's details when profiles were added"})
    return True


# ------------------------------------------------------------------ helpers used across the app
def money(conn_or_profile: Any, amount: float | None) -> str:
    p = conn_or_profile if isinstance(conn_or_profile, dict) else get_profile(conn_or_profile)
    cur = p.get("currency") or ""
    if amount is None:
        return "no estimate yet"
    return f"{cur} {amount:,.0f}".strip()


def country_name(p: dict) -> str:
    """The country as a sentence needs it: "Nigeria", but "the United Kingdom"."""
    name = p.get("country_name") or "your country"
    the = re.search(r"^(United|Bahamas|Comoros|Gambia|Maldives|Netherlands|Philippines|Seychelles)\b|( Republic| Islands)$", name)
    return f"the {name}" if the else name


def supervisor(p: dict) -> str:
    return p.get("supervisor") or "your supervisor"


def student(p: dict) -> str:
    return p.get("student") or "the student"


def region_codes(p: dict) -> list[str]:
    return C.region_codes(p["country"]) if p.get("country") else []


def region_alias(p: dict, value: str) -> str | None:
    """A sub-national region in its standard form, or None when the profile lists regions and this is not one.
    With no regions listed, any name is accepted as written."""
    from .common import normalize_text
    text = " ".join(str(value or "").split())
    if not text:
        return None
    regions = p.get("regions") or []
    if not regions:
        return text
    key = normalize_text(text)
    for r in regions:
        if normalize_text(r) == key:
            return r
    alias = C.SUBNATIONAL.get(p.get("country") or "", {}).get("aliases", {}).get(key)
    return alias if alias in regions else None


def field_info(conn: sqlite3.Connection) -> dict:
    """What the topic map is called and how its rows and columns are labelled, for the profile's field pack."""
    from ..research import packs
    key = get_profile(conn).get("field_pack")
    if not key:
        return {"field_pack": None, "label": None, "name": "Topic map", "title": None, "intro": None,
                "rows_label": "Row", "columns_label": "Column"}
    pk = packs.load(key)
    m = pk.get("map")
    if m is None:
        return {"field_pack": key, "label": pk["label"], "name": None, "title": None, "intro": None, "rows_label": None,
                "columns_label": None}
    return {"field_pack": key, "label": pk["label"], "name": m.get("name") or "Topic map", "title": m["title"],
            "intro": m["intro"], "rows_label": m["rows_label"], "columns_label": m["columns_label"]}
