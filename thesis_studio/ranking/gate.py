"""The feasibility gate. Pure functions: no database.

Every check is pass, fail or unknown. Unknown is never treated as a pass.
"""
from __future__ import annotations

from datetime import date
from typing import Iterable, Mapping

PASS, FAIL, UNKNOWN = "pass", "fail", "unknown"
OVERALL_PASS, OVERALL_FAIL, OVERALL_PENDING = "pass", "fail", "pending"


def budget_check(cost_low: float | None, cost_high: float | None,
                 budget: float | None, currency: str = "", provisional: bool = False) -> tuple[str, str]:
    """Computed budget check.

    pass    if the high estimate is within the budget;
    fail    if even the low estimate is over the budget, and the budget is firm;
    unknown if the estimate straddles the budget, if there is no estimate or budget, or if the estimate is
            over a provisional budget (a ceiling still to be confirmed cannot fail a topic).
    """
    def _pkr(x: float) -> str:
        return f"{currency} {x:,.0f}".strip()

    if budget is None:
        return UNKNOWN, "No budget has been set."
    if cost_low is None and cost_high is None:
        return UNKNOWN, "No cost estimate yet."
    low = cost_low if cost_low is not None else cost_high
    high = cost_high if cost_high is not None else cost_low
    if high <= budget:
        return PASS, f"High estimate {_pkr(high)} is within the budget of {_pkr(budget)}."
    if low > budget:
        if provisional:
            return UNKNOWN, (f"Even the low estimate {_pkr(low)} is over the provisional budget of {_pkr(budget)}. "
                             "The ceiling is provisional, so this is not a fail until the real budget is known.")
        return FAIL, f"Even the low estimate {_pkr(low)} is over the budget of {_pkr(budget)}."
    return UNKNOWN, (f"Estimate {_pkr(low)}–{_pkr(high)} straddles the budget of {_pkr(budget)}; "
                     "narrow the estimate or get a quote.")


def months_left(finish_by: str, today: date) -> int:
    """Whole months from today to the end of the finish month ("2027-10"); 0 once it is too late for one."""
    year, month = map(int, finish_by.split("-"))
    return max(0, (year - today.year) * 12 + month - today.month + (today.day == 1))


def timeline_check(duration_months: float | None, finish_by: str, today: date) -> tuple[str, str]:
    """Computed time check: pass when the topic fits in the months left, fail when it does not, and unknown
    while nobody has said how long the topic takes."""
    left = months_left(finish_by, today)
    month = f"{date.fromisoformat(finish_by + '-01'):%B %Y}"
    room = (f"the finish date, {month}, has passed" if finish_by < f"{today:%Y-%m}" else
            f"{left} left until the end of {month}")
    if duration_months is None:
        return UNKNOWN, f"Add how many months this topic needs; {room}."
    return (PASS if duration_months <= left else FAIL,
            f"Needs {duration_months:g} month{'' if duration_months == 1 else 's'}; {room}.")


def overall(results: Mapping[str, str], active_checks: Iterable[str]) -> str:
    """Combine per-check results into pass, fail or pending.

    fail    if any active check failed;
    pass    only if every active check passed;
    pending otherwise (some check unknown or not yet assessed).
    """
    active = list(active_checks)
    values = [results.get(k) for k in active]
    if any(v == FAIL for v in values):
        return OVERALL_FAIL
    if active and all(v == PASS for v in values):
        return OVERALL_PASS
    return OVERALL_PENDING
