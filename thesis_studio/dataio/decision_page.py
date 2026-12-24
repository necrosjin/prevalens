"""The decision as one web page for the supervisor: no scripts, nothing fetched from outside, prints on A4.

It shows what services/decision.py worked out and adds nothing. All text is escaped by the template engine.
"""
from __future__ import annotations

from datetime import date

from jinja2 import Environment

from ..config import APP_NAME
from ..services.profile import METHOD_NOT_CHECKED

# The reader is the supervisor, so "you" in the app becomes "the student" here.
GIVEN_BY = {"me": "The student", "claude_accepted": "Claude, accepted by the student",
            "claude_unreviewed": "Claude, not reviewed yet"}


def _voice(label: str) -> str:
    return label.replace("Your ", "The student's ").replace("your ", "the student's ")


_ENV = Environment(autoescape=True, trim_blocks=True, lstrip_blocks=True)
_ENV.filters["voice"] = _voice
_PAGE = _ENV.from_string("""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Topic decision{% if d.leader %}: {{ d.leader }}{% endif %}</title>
<style>
@page { size: A4; margin: 15mm 14mm; }
* { box-sizing: border-box; }
body { margin: 0 auto; max-width: 1040px; padding: 32px 24px; background: #fff; color: #15303a;
  font: 14px/1.5 "Segoe UI", system-ui, -apple-system, "Helvetica Neue", sans-serif; font-variant-numeric: tabular-nums; }
h1 { font-size: 26px; line-height: 1.2; margin: 0 0 6px; letter-spacing: -0.01em; }
h2 { font-size: 18px; margin: 34px 0 10px; break-after: avoid; }
h3 { font-size: 15px; margin: 0 0 6px; break-after: avoid; }
h4 { font-size: 13px; margin: 12px 0 4px; break-after: avoid; }
p { margin: 0 0 8px; }
a { color: #1c6675; }
ul { margin: 0; padding-left: 18px; }
li { margin-bottom: 5px; break-inside: avoid; }
.muted { color: #526a72; }
.small { font-size: 12.5px; }
.summary { border: 1px solid #b9d3d8; border-left: 4px solid #23798a; padding: 10px 14px; margin: 16px 0 0; }
table { width: 100%; border-collapse: collapse; table-layout: fixed; }
th, td { border: 1px solid #cfdfe2; padding: 8px 10px; text-align: left; vertical-align: top; font-weight: 400;
  overflow-wrap: anywhere; }
thead th { background: #eef6f7; }
thead { display: table-header-group; }
tr { break-inside: avoid; }
.name th { background: #f6fafb; font-weight: 600; break-after: avoid; }
.name { break-after: avoid; }
.lead { font-weight: 600; color: #1c6675; }
.score { font-weight: 600; font-size: 15px; }
.fail { color: #9c3b2f; font-weight: 600; }
.open { color: #7a5405; font-weight: 600; }
.not_checked { color: #526a72; font-weight: 600; }
.other { border-top: 1px solid #cfdfe2; padding-top: 14px; margin-top: 16px; }
footer { margin-top: 34px; border-top: 1px solid #cfdfe2; padding-top: 10px; }
@media print { body { max-width: none; padding: 0; font-size: 10pt; } h1 { font-size: 18pt; } h2 { font-size: 13pt; }
  .small { font-size: 9pt; } a { color: inherit; } * { print-color-adjust: exact; -webkit-print-color-adjust: exact; } }
</style>
</head>
<body>
{% set who = d.prepared_by %}
{% set papers = {} %}{% for p in d.papers %}{% set _ = papers.update({p.code: p}) %}{% endfor %}
<h1>Which thesis topic, and why</h1>
<p class="muted">{{ [who.student, who.studies, who.university] | select | join(", ") }}
{% if who.supervisor %}<br>For {{ who.supervisor }}{% endif %}<br>{{ day }}</p>
<p class="summary">{{ d.summary }}</p>

{% if d.topics %}
<h2>The topics, score by score</h2>
<table>
<thead><tr>{% for t in d.topics %}<th scope="col">{% if t.code == d.leader %}<span class="lead">{{ t.code }}, leading</span>
{% else %}{{ t.code }}{% endif %}<br><strong>{{ t.title }}</strong></th>{% endfor %}</tr></thead>
<tbody>
<tr class="name"><th colspan="{{ d.topics | length }}">Question</th></tr>
<tr>{% for t in d.topics %}<td>{{ t.question or "No question written yet." }}</td>{% endfor %}</tr>
<tr class="name"><th colspan="{{ d.topics | length }}">Weighted score</th></tr>
<tr>{% for t in d.topics %}<td>{% if t.total is none %}Not scored yet{% else %}<span class="score">{{ "%.1f" | format(t.total) }}</span> out of 100
{% if t.missing %}<br><span class="small">On {{ t.scored }} of {{ t.criteria }} criteria. The full score could be
{{ "%.1f" | format(t.range[0]) }} to {{ "%.1f" | format(t.range[1]) }}.</span>{% endif %}{% endif %}</td>{% endfor %}</tr>
{% for c in d.topics[0].scores %}
{% set row = loop.index0 %}
<tr class="name"><th colspan="{{ d.topics | length }}">{{ c.label | voice }}
<span class="muted small">{{ "counts for %g of 100" | format(c.weight) if c.weight else "not counted" }}</span></th></tr>
<tr>{% for t in d.topics %}{% set s = t.scores[row] %}<td>
{% if s.value is none %}{{ "Not scored yet" if c.weight else "No score needed" }}{% else %}
<span class="score">{{ "%g" | format(s.value) }}</span> out of 5<br>
{{ s.reason }}
<p class="small muted" style="margin: 6px 0 0">Given by: {{ given_by[s.given_by] }}<br>
{% if s.papers %}Papers: {% for code in s.papers %}<a href="#{{ code }}">{{ code }}</a>{{ ", " if not loop.last }}{% endfor %}
{% else %}No paper attached{% endif %}</p>{% endif %}</td>{% endfor %}</tr>
{% endfor %}
<tr class="name"><th colspan="{{ d.topics | length }}">Cost</th></tr>
<tr>{% for t in d.topics %}<td>{{ t.cost }}</td>{% endfor %}</tr>
<tr class="name"><th colspan="{{ d.topics | length }}">Checks not passed</th></tr>
<tr>{% for t in d.topics %}<td>{{ checks(t.checks) or "None. Every check is passed." }}</td>{% endfor %}</tr>
</tbody>
</table>
{% endif %}

{% if d.why_not or d.dropped %}
<h2>Why not the others</h2>
{% endif %}
{% for w in d.why_not %}
<div class="other">
<h3>{{ w.code }}: {{ w.title }}</h3>
<p>{{ w.verdict }}</p>
{% for heading, items in (("Where it lost most", w.behind), ("Where it is better than " ~ d.leader, w.ahead)) if items %}
<h4>{{ heading }}</h4>
<ul>{% for x in items %}<li><strong>{{ x.label | voice }}:</strong> {{ x.text }}<br>
<span class="muted">Reason ({{ given_by[x.given_by] }}): {{ x.reason }}</span></li>{% endfor %}</ul>
{% endfor %}
{% if w.checks %}<h4>Checks that failed or are still open</h4>{{ checks(w.checks) }}{% endif %}
{% if w.missing %}<h4>Not scored yet</h4><p>{{ w.missing | map("voice") | join(", ") }}</p>{% endif %}
</div>
{% endfor %}
{% if d.dropped %}
<div class="other">
<h3>Dropped earlier</h3>
<ul>{% for t in d.dropped %}<li><strong>{{ t.code }}: {{ t.title }}</strong><br>{{ t.reason or "No reason was recorded." }}</li>{% endfor %}</ul>
</div>
{% endif %}

{% if d.papers %}
<h2>Papers behind the scores</h2>
<ul>{% for p in d.papers %}<li id="{{ p.code }}"><strong>{{ p.code }}</strong> {{ p.reference }}
{% if p.link %}<a href="{{ p.link }}">{{ p.link }}</a>{% else %}<span class="muted">No link recorded.</span>{% endif %}</li>{% endfor %}</ul>
{% endif %}

<footer class="small muted">
<p>Scores go from 0 to 5. The weighted score adds them up by how much each criterion counts, out of 100. They record a
judgement and its reasons; they do not prove that a topic is new or will succeed.</p>
<p>Made with {{ app }} on {{ day }}.</p>
</footer>
</body>
</html>
""")
_CHECKS = _ENV.from_string("""{% if items %}<ul>{% for c in items %}<li><span class="{{ c.result }}">
{{- {"fail": "Failed", "open": "Not settled", "not_checked": "Not checked"}[c.result] }}:</span> {{ c.label | voice }}. <span class="muted">{{ c.why if c.why != no_method_check else "The app did not check the method. Please judge it yourself." }}</span></li>
{%- endfor %}</ul>{% endif %}""")


def render(decision: dict) -> str:
    from markupsafe import Markup
    d = date.fromisoformat(decision["date"])
    return _PAGE.render(d=decision, day=f"{d.day} {d:%B %Y}", app=APP_NAME, given_by=GIVEN_BY,
                        checks=lambda items: Markup(_CHECKS.render(items=items, no_method_check=METHOD_NOT_CHECKED)))
