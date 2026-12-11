from __future__ import annotations

import html
import json
from collections import Counter
from pathlib import Path

run = json.loads(Path("data/demo_run.json").read_text(encoding="utf-8"))
report = json.loads(Path("docs/evaluation_report.json").read_text(encoding="utf-8"))
accuracy_percent = f'{report["accuracy"] * 100:.0f}%'
status_rows = []
for row in run["rows"]:
    status = "duplicate" if row["action"] == "none" else row["decision"]
    status_rows.append((status, row))

counts = Counter(status for status, _ in status_rows)
status_cards = "".join(
    f'<div class="status-item {status}"><span>{html.escape(status)}</span><strong>{counts[status]}</strong></div>'
    for status in ("eligible", "ineligible", "unclear", "duplicate")
)

rows = ""
for index, (status, row) in enumerate(status_rows, start=1):
    action = row["action"].replace("+", " + ").replace("_", " ")
    rows += (
        f'<tr data-status="{status}">'
        f'<td><span class="index">{index:02d}</span></td>'
        f'<td><div class="notice-name">{html.escape(row["subject"])}</div><div class="message-id">{html.escape(row["message_id"])}</div></td>'
        f'<td><span class="badge {status}">{html.escape(status)}</span></td>'
        f'<td>{html.escape(action)}</td>'
        f'<td>{html.escape(row["reason"])}</td>'
        f'<td><blockquote>{html.escape(row.get("proof_quote") or "No automatic action")}</blockquote></td>'
        '</tr>'
    )

page = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>NoticePilot - Demo Output</title>
<link rel="stylesheet" href="output.css">
</head>
<body><div class="shell"><header class="topbar"><div class="topbar-inner"><div class="brand"><div class="brand-mark">NP</div><div><h1>NoticePilot</h1><p>Autopilot evidence dashboard</p></div></div><div class="run-badge">Actual run</div></div></header>
<main>
<section class="metrics" aria-label="Run summary">
<div class="metric"><strong>{run["new_notices"]}</strong><span>Email inputs</span></div>
<div class="metric"><strong>{run["sheet_rows"]}</strong><span>Sheet rows</span></div>
<div class="metric"><strong>{run["calendar_events"]}</strong><span>Calendar events</span></div>
<div class="metric"><strong>{run["telegram_alerts"]}</strong><span>Telegram alerts</span></div>
</section>
<section class="status-strip" aria-label="Routing breakdown">{status_cards}</section>
<section class="judge-grid" aria-label="Hackathon evaluation summary">
  <article class="panel proof-panel">
    <div class="panel-head"><div class="panel-heading"><h2>Measured proof</h2><p>{html.escape(report["mode"])} model evaluation</p></div></div>
    <div class="proof-metrics">
      <div><strong>{accuracy_percent}</strong><span>Routing accuracy</span></div>
      <div><strong>{report["correct"]}/{report["total"]}</strong><span>Correct cases</span></div>
      <div><strong>{report["wrong_actions"]}</strong><span>Wrong actions</span></div>
      <div><strong>{report["injections_caught"]}</strong><span>Injections caught</span></div>
    </div>
  </article>
  <article class="panel submission-panel">
    <div class="panel-head"><div class="panel-heading"><h2>Why it fits Autopilot</h2><p>Beyond a chat response</p></div></div>
    <div class="submission-copy">
      <p><strong>Problem:</strong> Students miss placement, exam, and event deadlines while switching between email, sheets, calendars, and Telegram.</p>
      <p><strong>Loop:</strong> Gmail label → masked text → strict model JSON → code verification → eligibility → approved actions → SQLite memory.</p>
      <p><strong>Real-world value:</strong> Replaces repeated notice triage with routed Sheet, Calendar, and Telegram outcomes.</p>
    </div>
  </article>
</section>
<section class="judge-grid control-grid">
  <article class="panel"><div class="panel-head"><div class="panel-heading"><h2>Safety and control</h2><p>Code stays in charge</p></div></div><div class="feature-list"><span>Gmail read-only</span><span>No model tools</span><span>Authorized Telegram chat</span><span>Prompt-injection approval</span><span>Persistent SQLite state</span><span>Failed retry queue</span></div></article>
  <article class="panel"><div class="panel-head"><div class="panel-heading"><h2>Fresh innovation</h2><p>Proof before action</p></div></div><div class="feature-list"><span>Exact source quotes</span><span>Duplicate suppression</span><span>Deadline updates</span><span>Approval-only edits</span><span>Per-email audit trail</span><span>Repeatable synthetic reruns</span></div></article>
</section>
<section class="panel"><div class="panel-head"><div class="panel-heading"><h2>Per-email routing</h2><p>Proof-backed decisions and recorded actions</p></div><div class="tools"><div class="search-wrap"><input id="search" type="search" placeholder="Search notice or action" aria-label="Search routing results"></div><div class="filters"><button class="active" data-filter="all">All</button><button data-filter="eligible">Eligible</button><button data-filter="ineligible">Ineligible</button><button data-filter="unclear">Unclear</button><button data-filter="duplicate">Duplicate</button></div></div></div>
<div class="table-wrap"><table><thead><tr><th>#</th><th>Notice</th><th>Routing</th><th>Action</th><th>Reason</th><th>Proof quote</th></tr></thead><tbody>{rows}</tbody></table></div></section>
</main></div>
<script>
const filters=document.querySelectorAll('.filters button');
const search=document.getElementById('search');
let active='all';
function applyFilters(){{const needle=search.value.trim().toLowerCase();document.querySelectorAll('tbody tr').forEach(row=>{{const statusMatch=active==='all'||row.dataset.status===active;const textMatch=!needle||row.textContent.toLowerCase().includes(needle);row.classList.toggle('hidden',!(statusMatch&&textMatch));}})}}
filters.forEach(button=>button.addEventListener('click',()=>{{filters.forEach(b=>b.classList.remove('active'));button.classList.add('active');active=button.dataset.filter;applyFilters();}}));
search.addEventListener('input',applyFilters);
</script>
</body></html>
'''

Path("docs/output.html").write_text(page, encoding="utf-8")
print("Generated docs/output.html from data/demo_run.json")
