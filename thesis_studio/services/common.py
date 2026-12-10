"""Shared pieces of the service layer: who is acting, errors, codes, time, JSON."""
from __future__ import annotations

import json
import re
import sqlite3
import unicodedata
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from itertools import count
from typing import Any, Iterator

WHO = ("me", "claude", "import", "system")
CHANNELS = ("app", "mcp", "cli", "import", "system")


class StudioError(ValueError):
    """A rule was broken. The message is written to be shown to you or to Claude as is."""


class NotFound(StudioError):
    pass


class RuleViolation(StudioError):
    pass


@dataclass(frozen=True)
class Actor:
    """Who is making a change, through what, and from which source.

    who:     me | claude | import | system
    channel: app | mcp | cli | import | system
    tool:    the MCP tool, page or command
    source:  where the data came from (PubMed, Elicit, a lab quote ...)
    reason:  why, when a rule asks for one (for example a status change)
    """

    who: str
    channel: str
    tool: str | None = None
    source: str | None = None
    reason: str | None = None

    def __post_init__(self) -> None:
        if self.who not in WHO:
            raise ValueError(f"Unknown actor {self.who!r}; expected one of {WHO}")
        if self.channel not in CHANNELS:
            raise ValueError(f"Unknown channel {self.channel!r}; expected one of {CHANNELS}")

    @property
    def is_me(self) -> bool:
        return self.who == "me"

    @property
    def is_claude(self) -> bool:
        return self.who == "claude"

    def with_(self, **changes: Any) -> "Actor":
        data = {"who": self.who, "channel": self.channel, "tool": self.tool,
                "source": self.source, "reason": self.reason}
        data.update(changes)
        return Actor(**data)


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def today_iso() -> str:
    return date.today().isoformat()


def dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, default=str)


def loads(text: str | None, default: Any = None) -> Any:
    if text is None or text == "":
        return default
    return json.loads(text)


def row_to_dict(row: sqlite3.Row | None) -> dict | None:
    return None if row is None else {k: row[k] for k in row.keys()}


def normalize_text(text: str | None) -> str:
    """Lower case, accents removed, punctuation dropped, spaces collapsed."""
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^a-z0-9]+", " ", text.lower())
    return " ".join(text.split())


def clean(value: Any) -> Any:
    """Strip strings; turn empty strings into None."""
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


def next_code(conn: sqlite3.Connection, table: str, prefix: str, width: int) -> str:
    """Next free code such as T-004, based on the highest existing number (not the row id)."""
    start = len(prefix) + 2
    row = conn.execute(
        f"SELECT MAX(CAST(substr(code, {start}) AS INTEGER)) FROM {table} WHERE code LIKE ?",
        (f"{prefix}-%",)).fetchone()
    return f"{prefix}-{(row[0] or 0) + 1:0{width}d}"


_savepoint_ids = count(1)


@contextmanager
def savepoint(conn: sqlite3.Connection) -> Iterator[None]:
    """Undo just this block on error, keeping the surrounding transaction."""
    name = f"sp_{next(_savepoint_ids)}"
    conn.execute(f"SAVEPOINT {name}")
    try:
        yield
    except BaseException:
        conn.execute(f"ROLLBACK TO {name}")
        conn.execute(f"RELEASE {name}")
        raise
    else:
        conn.execute(f"RELEASE {name}")


def require_text(value: str | None, what: str) -> str:
    value = clean(value)
    if not value:
        raise RuleViolation(f"{what} is required.")
    return value
