"""Builds Thesis Hub.html from data/hub_data.json and exports CSV copies.

Run from the Thesis folder:  python build_hub.py
"""
import csv
import html
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data" / "hub_data.json"
OUT = HERE / "Thesis Hub.html"

TOPIC_FIELDS = ["id", "date_added", "title", "question", "tier", "system", "design",
                "cost_low_pkr_k", "cost_high_pkr_k", "sample_availability",
                "sample_cost_pkr", "sample_source", "gate", "total_score", "status", "notes"]
LOG_FIELDS = ["date", "tool", "query", "filters", "hits", "relevant", "for", "notes"]
SCORE_KEYS = {
    "Novelty": "novelty",
    "Publishability (indexed journal)": "publishability",
    "PhD-lab fit (US / Europe)": "phd_fit",
    "Uses your AI / GIS edge": "edge",
    "Your interest": "interest",
    "Vet-department appeal": "vet_appeal",
}


def e(x):
    return html.escape("" if x is None else str(x))


def criterion_key(w):
    """Prevalens writes a "key" for each weight; older data only has the label."""
    return w.get("key") or SCORE_KEYS.get(w["criterion"])


def weighted_total(topic, weights):
    scores = topic.get("scores") or {}
    if not scores:
        return None
    total = 0.0
    weight_sum = sum(w["weight"] for w in weights) or 100
    for w in weights:
        value = scores.get(criterion_key(w))
        if value is None:
            return None  # an unscored criterion is not a 0: no total until every criterion is scored
        total += (value / 5.0) * w["weight"]
    return round(total * 100 / weight_sum)


def badge(text, kind):
    return f'<span class="badge {kind}">{e(text)}</span>'


def status_badge(s):
    kind = {"done": "ok", "next": "acc", "current": "acc", "to verify": "muted",
            "verified": "ok", "promising": "acc", "dropped": "bad",
            "Open": "warn", "Later": "muted", "Done": "ok"}.get(s, "muted")
    return badge(s, kind)


def render(d):
    m = d["meta"]
    weights = d["scoring"]["weights"]
    tiers = d["framework"]["tiers"]
    for t in d["topics"]:
        t["total_score"] = weighted_total(t, weights)

    parts = []
    a = parts.append

    a(f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(m['title'])}</title>
<style>
:root{{--bg:#faf9f5;--card:#fff;--text:#1f1e1d;--sub:#5f5e5a;--muted:#8a8984;--line:#e6e4dc;
--acc:#185fa5;--acc-bg:#e6f1fb;--ok:#3b6d11;--ok-bg:#eaf3de;--warn:#854f0b;--warn-bg:#faeeda;
--bad:#a32d2d;--bad-bg:#fcebeb;--neu:#f1efe8}}
@media (prefers-color-scheme:dark){{:root{{--bg:#1a1a19;--card:#232322;--text:#ecebe6;--sub:#b4b2a9;
--muted:#888780;--line:#3a3a38;--acc:#85b7eb;--acc-bg:#0c2c4c;--ok:#97c459;--ok-bg:#1f3308;
--warn:#fac775;--warn-bg:#3f2a06;--bad:#f09595;--bad-bg:#4a1616;--neu:#2c2c2a}}}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--text);font:15px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}}
.wrap{{max-width:1080px;margin:0 auto;padding:32px 20px 64px}}
h1{{font-size:26px;font-weight:600;margin:0 0 4px}} h2{{font-size:19px;font-weight:600;margin:40px 0 12px}}
h3{{font-size:16px;font-weight:600;margin:0 0 4px}}
.sub{{color:var(--sub)}} .muted{{color:var(--muted)}} .small{{font-size:13px}}
nav{{display:flex;flex-wrap:wrap;gap:6px;margin:18px 0 0}}
nav a{{font-size:13px;color:var(--sub);text-decoration:none;border:1px solid var(--line);padding:3px 10px;border-radius:999px}}
nav a:hover{{color:var(--text);border-color:var(--muted)}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin-top:20px}}
.stat{{background:var(--neu);border-radius:10px;padding:12px 14px}}
.stat .l{{font-size:12px;color:var(--muted)}} .stat .v{{font-size:17px;font-weight:600}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px 18px}}
.grid{{display:grid;gap:12px}}
.phases{{grid-template-columns:repeat(auto-fit,minmax(230px,1fr))}}
table{{width:100%;border-collapse:collapse;font-size:14px;background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}}
th,td{{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line);vertical-align:top}}
th{{font-size:12px;color:var(--muted);font-weight:600;background:var(--neu)}}
tr:last-child td{{border-bottom:0}}
.badge{{display:inline-block;font-size:12px;padding:1px 9px;border-radius:999px;white-space:nowrap}}
.acc{{background:var(--acc-bg);color:var(--acc)}} .ok{{background:var(--ok-bg);color:var(--ok)}}
.warn{{background:var(--warn-bg);color:var(--warn)}} .bad{{background:var(--bad-bg);color:var(--bad)}}
.muted.badge{{background:var(--neu);color:var(--sub)}}
.fw{{display:grid;grid-template-columns:150px repeat(3,minmax(0,1fr));gap:6px;font-size:14px}}
.fw .h{{padding:8px 10px;border-radius:8px;font-weight:600}}
.fw .s{{padding:8px 4px;color:var(--sub);font-weight:600}}
.fw .c{{padding:8px 10px;background:var(--card);border:1px solid var(--line);border-radius:8px}}
.fw .f{{padding:8px 10px;background:var(--neu);border-radius:8px;font-size:12px;color:var(--sub)}}
.topics{{grid-template-columns:repeat(auto-fill,minmax(320px,1fr))}}
.metrics{{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:12px 0}}
.metric{{background:var(--neu);border-radius:8px;padding:8px 10px}}
.metric .l{{font-size:12px;color:var(--muted)}} .metric .v{{font-weight:600}}
.scores{{display:grid;grid-template-columns:1fr 1fr;gap:2px 14px;font-size:12px;color:var(--sub);border-top:1px solid var(--line);padding-top:8px}}
.scores span b{{float:right;color:var(--text);font-weight:600}}
.empty{{border:1px dashed var(--line);border-radius:12px;padding:22px;text-align:center;color:var(--muted)}}
ul.plain{{margin:0;padding-left:18px}}
footer{{margin-top:48px;font-size:12px;color:var(--muted)}}
</style></head><body><div class="wrap">""")

    a(f"""<h1>{e(m['title'])}</h1>
<div class="sub">{e(m['student'])} · {e(m['programme'])}</div>
<div class="sub">Supervisor: {e(m['supervisor'])}</div>
<nav><a href="#plan">Plan</a><a href="#framework">Disease map</a><a href="#scoring">Scoring</a>
<a href="#topics">Topic cards</a><a href="#searches">Search log</a><a href="#questions">Open questions</a>
<a href="#decisions">Decisions</a><a href="#folders">Folders</a></nav>
<div class="stats">
<div class="stat"><div class="l">Current phase</div><div class="v">{e(m['current_phase'])}</div></div>
<div class="stat"><div class="l">Next step</div><div class="v">{e(m['next_step'])}</div></div>
<div class="stat"><div class="l">Topics logged</div><div class="v">{len(d['topics'])}</div></div>
<div class="stat"><div class="l">Searches logged</div><div class="v">{len(d['search_log'])}</div></div>
<div class="stat"><div class="l">Last updated</div><div class="v">{e(m['last_updated'])}</div></div>
</div>
<p class="small muted">{e(m['timeline_note'])}</p>""")

    # Plan
    a('<h2 id="plan">Plan</h2><div class="grid phases">')
    for p in d["phases"]:
        a(f"""<div class="card"><div style="display:flex;justify-content:space-between;gap:8px">
<h3>{e(p['name'])}</h3>{status_badge(p['status'])}</div>
<div class="small muted">{e(p['when'])}</div><p class="small">{e(p['work'])}</p>
<div class="small"><span class="muted">Output:</span> {e(p['output'])}</div></div>""")
    a("</div>")

    # Framework
    tier_cls = {"severe": "bad", "intermediate": "warn", "low": "ok"}
    a('<h2 id="framework">Disease map: severity × body system</h2>')
    a('<p class="small sub">Examples in each cell are starting points until marked verified. Phase 1 checks each cell for burden in Pakistan, research volume, sample sources and test costs.</p>')
    a('<div class="fw"><div></div>')
    for t in tiers:
        a(f'<div class="h {tier_cls[t["id"]]}" title="{e(t["definition"])}">{e(t["label"])}<div class="small" style="font-weight:400">{e(t["definition"])}</div></div>')
    for s in d["framework"]["systems"]:
        a(f'<div class="s">{e(s["name"])}</div>')
        for t in tiers:
            c = s["cells"][t["id"]]
            a(f'<div class="c">{e(c["examples"])}<div style="margin-top:4px">{status_badge(c["status"])}</div></div>')
    a('<div class="s muted">Cost and samples</div>')
    for t in tiers:
        a(f'<div class="f">{e(t["cost_note"])}</div>')
    a("</div>")

    # Scoring
    sc = d["scoring"]
    a(f'<h2 id="scoring">Scoring rules</h2><p class="small">{status_badge(sc["status"])} {e(sc["rule"])}</p>')
    a('<div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(300px,1fr))">')
    a('<div class="card"><h3>Gate: doable in Pakistan (pass or fail)</h3><ul class="plain small">')
    for g in sc["gate"]:
        a(f"<li>{e(g)}</li>")
    a("</ul></div>")
    a('<div class="card"><h3>Weights (total 100)</h3><table style="border:0"><tbody>')
    for w in weights:
        a(f'<tr><td>{e(w["criterion"])}</td><td style="text-align:right">{w["weight"]}</td></tr>')
    a("</tbody></table></div>")
    a('<div class="card"><h3>Cost bands</h3><table style="border:0"><tbody>')
    for b in d["cost_bands"]:
        a(f'<tr><td>{e(b["band"])}</td><td style="text-align:right">{e(b["range"])}</td></tr>')
    a('</tbody></table><p class="small muted">Estimates until real lab quotes come in.</p></div></div>')

    # Topics
    a('<h2 id="topics">Topic cards</h2>')
    topics = sorted(d["topics"], key=lambda t: -(t.get("total_score") or -1))
    if not topics:
        a('<div class="empty">No topics yet. Cards appear here from Phase 2, sorted by score.</div>')
    else:
        a('<div class="grid topics">')
        for t in topics:
            gate = t.get("gate", "pending")
            gk = {"pass": "ok", "fail": "bad"}.get(gate, "muted")
            tk = tier_cls.get(str(t.get("tier", "")).lower(), "muted")
            total = t.get("total_score")
            a(f'''<div class="card"><div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px">
{badge(t.get("tier",""), tk)}{badge(t.get("system",""), "acc")}{badge(t.get("design",""), "muted")}{badge("Gate: "+gate, gk)}</div>
<h3>{e(t.get("id",""))} · {e(t.get("title",""))}</h3><div class="small sub">{e(t.get("question",""))}</div>
<div class="metrics"><div class="metric"><div class="l">Estimated total cost</div>
<div class="v">PKR {e(t.get("cost_low_pkr_k","?"))}k – {e(t.get("cost_high_pkr_k","?"))}k</div></div>
<div class="metric"><div class="l">Samples</div><div class="v">{e(t.get("sample_availability",""))} · PKR {e(t.get("sample_cost_pkr","?"))} each</div></div></div>
<div class="small muted" style="margin-bottom:8px">{e(t.get("sample_source",""))}</div><div class="scores">''')
            scores = t.get("scores") or {}
            for w in weights:
                k = criterion_key(w)
                a(f'<span>{e(w["criterion"])} <b>{e(scores.get(k, "–"))}/5</b></span>')
            a(f'</div><div style="margin-top:10px;font-weight:600">Weighted score: {total if total is not None else "–"}/100</div>')
            if t.get("notes"):
                a(f'<div class="small muted" style="margin-top:6px">{e(t["notes"])}</div>')
            a("</div>")
        a("</div>")

    # Search log
    a('<h2 id="searches">Search log</h2>')
    if not d["search_log"]:
        a('<div class="empty">No searches yet. Every search gets logged here: tool, query, hits and what it was for.</div>')
    else:
        a("<table><thead><tr><th>Date</th><th>Tool</th><th>Query</th><th>Filters</th><th>Hits</th><th>Relevant</th><th>For</th><th>Notes</th></tr></thead><tbody>")
        for r in reversed(d["search_log"]):
            a("<tr>" + "".join(f"<td>{e(r.get(k,''))}</td>" for k in LOG_FIELDS) + "</tr>")
        a("</tbody></table>")

    # Open questions
    a('<h2 id="questions">Open questions</h2><table><thead><tr><th>#</th><th>Question</th><th>Who</th><th>Status</th></tr></thead><tbody>')
    for q in d["open_questions"]:
        a(f'<tr><td>{e(q["id"])}</td><td>{e(q["question"])}</td><td>{e(q["owner"])}</td><td>{status_badge(q["status"])}</td></tr>')
    a("</tbody></table>")

    # Decisions
    a('<h2 id="decisions">Decisions</h2><table><thead><tr><th style="width:110px">Date</th><th>Decision</th></tr></thead><tbody>')
    for dec in reversed(d["decisions"]):
        a(f'<tr><td>{e(dec["date"])}</td><td>{e(dec["decision"])}</td></tr>')
    a("</tbody></table>")

    # Folders
    a('<h2 id="folders">Folders</h2><table><thead><tr><th>Folder or file</th><th>What goes there</th></tr></thead><tbody>')
    for f in d["folders"]:
        a(f'<tr><td>{e(f["name"])}</td><td>{e(f["use"])}</td></tr>')
    a("</tbody></table>")

    a(f'<footer>Built from data/hub_data.json · last updated {e(m["last_updated"])}</footer></div></body></html>')
    return "".join(parts)


def export_csv(d):
    keys = [criterion_key(w) for w in d["scoring"]["weights"]] or list(SCORE_KEYS.values())
    with open(HERE / "data" / "topics.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(TOPIC_FIELDS + keys)
        for t in d["topics"]:
            s = t.get("scores") or {}
            w.writerow([t.get(k, "") for k in TOPIC_FIELDS] + [s.get(k, "") for k in keys])
    with open(HERE / "data" / "search_log.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(LOG_FIELDS)
        for r in d["search_log"]:
            w.writerow([r.get(k, "") for k in LOG_FIELDS])


if __name__ == "__main__":
    data = json.loads(DATA.read_text(encoding="utf-8"))
    OUT.write_text(render(data), encoding="utf-8")
    export_csv(data)
    print(f"Built {OUT.name}: {len(data['topics'])} topics, {len(data['search_log'])} searches")
