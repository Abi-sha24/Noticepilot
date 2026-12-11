from __future__ import annotations

import html
import json
from collections import Counter
from pathlib import Path

run = json.loads(Path("data/demo_run.json").read_text(encoding="utf-8"))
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
<style>
:root{{--ink:#17211b;--muted:#667167;--canvas:#f3f1e8;--surface:#fffdf7;--line:#ddd8ca;--green:#1d6b43;--green-bg:#dfede3;--amber:#98620b;--amber-bg:#f2e7c5;--red:#983d35;--red-bg:#f0ddd8;--gray:#606862;--gray-bg:#e8ebe7}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--canvas);color:var(--ink);font-family:Georgia,"Times New Roman",serif}}
.shell{{min-height:100vh}} header{{background:#192820;color:#f8f5ec;border-bottom:1px solid #2d4235;padding:28px 0}}
.header-inner,main{{width:min(1180px,calc(100% - 40px));margin:auto}} .header-inner{{display:flex;align-items:flex-end;justify-content:space-between;gap:24px}}
.brand{{display:flex;align-items:center;gap:14px}} .mark{{width:44px;height:44px;border:1px solid #92aa9a;display:grid;place-items:center;font-family:Arial,sans-serif;font-weight:800;font-size:18px}}
h1{{margin:0;font-size:34px;line-height:1}} .mode{{margin-top:8px;color:#bdcbbf;font-family:Arial,sans-serif;font-size:13px}}
.run-label{{font-family:Arial,sans-serif;font-size:12px;text-transform:uppercase;letter-spacing:.12em;color:#bdcbbf;text-align:right}}
main{{padding:26px 0 44px}} .summary{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:18px}}
.metric{{background:var(--surface);border:1px solid var(--line);min-height:116px;padding:18px;display:flex;flex-direction:column;justify-content:space-between}}
.metric strong{{font-size:36px;line-height:1}} .metric span{{font-family:Arial,sans-serif;font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:var(--muted)}}
.status-strip{{display:grid;grid-template-columns:repeat(4,1fr);border:1px solid var(--line);background:var(--surface);margin-bottom:18px}}
.status-item{{display:flex;justify-content:space-between;align-items:center;padding:13px 16px;border-right:1px solid var(--line)}} .status-item:last-child{{border-right:0}}
.status-item span{{font-family:Arial,sans-serif;font-size:12px;text-transform:uppercase;letter-spacing:.06em}} .status-item strong{{font-size:20px}}
.status-item.eligible span{{color:var(--green)}} .status-item.ineligible span{{color:var(--red)}} .status-item.unclear span{{color:var(--amber)}} .status-item.duplicate span{{color:var(--gray)}}
.panel{{border:1px solid var(--line);background:var(--surface)}} .panel-head{{display:flex;align-items:center;justify-content:space-between;gap:16px;padding:14px 16px;border-bottom:1px solid var(--line)}}
.panel-head h2{{margin:0;font-size:20px}} .tools{{display:flex;align-items:center;gap:8px}} input{{width:220px;border:1px solid var(--line);background:#fff;padding:9px 10px;font-family:Arial,sans-serif;outline:none}} input:focus{{border-color:#6b806f}}
.filters{{display:flex;gap:6px}} .filters button{{border:1px solid var(--line);background:#fff;color:var(--ink);padding:8px 10px;font-family:Arial,sans-serif;font-size:12px;cursor:pointer}} .filters button.active{{background:#192820;color:#fff;border-color:#192820}}
.table-wrap{{overflow-x:auto}} table{{width:100%;border-collapse:collapse;min-width:760px}} th{{padding:10px 12px;text-align:left;font-family:Arial,sans-serif;font-size:10px;text-transform:uppercase;letter-spacing:.1em;color:var(--muted);border-bottom:1px solid var(--line)}} td{{padding:13px 12px;border-bottom:1px solid #ebe7dc;font-family:Arial,sans-serif;font-size:13px;vertical-align:middle}} tbody tr:last-child td{{border-bottom:0}} tbody tr:hover{{background:#faf8f1}}
.index{{color:#8b918b;font-family:Georgia,serif}} .notice-name{{font-weight:700;font-size:14px}} .message-id{{margin-top:3px;color:var(--muted);font-size:11px}}
.badge{{display:inline-block;border-radius:999px;padding:5px 8px;font-size:11px;font-weight:700;text-transform:capitalize}} .badge.eligible{{background:var(--green-bg);color:var(--green)}} .badge.ineligible{{background:var(--red-bg);color:var(--red)}} .badge.unclear{{background:var(--amber-bg);color:var(--amber)}} .badge.duplicate{{background:var(--gray-bg);color:var(--gray)}} .hidden{{display:none}}
@media(max-width:820px){{.header-inner{{align-items:flex-start}} .run-label{{display:none}} .summary{{grid-template-columns:repeat(2,1fr)}} .status-strip{{grid-template-columns:repeat(2,1fr)}} .status-item:nth-child(2){{border-right:0}} .status-item:nth-child(-n+2){{border-bottom:1px solid var(--line)}} .panel-head{{align-items:flex-start;flex-direction:column}} .tools{{width:100%;flex-direction:column;align-items:stretch}} input{{width:100%}} .filters{{overflow-x:auto}}}}
@media(max-width:460px){{.header-inner,main{{width:min(1180px,calc(100% - 24px))}} h1{{font-size:28px}} .summary{{gap:8px}} .metric{{min-height:100px;padding:13px}} .metric strong{{font-size:30px}}}}
</style>
</head>
<body><div class="shell"><header><div class="header-inner"><div class="brand"><div class="mark">NP</div><div><h1>NoticePilot</h1></div></div><div class="run-label">Autopilot review<br>Actual run</div></div></header>
<main>
<section class="summary" aria-label="Run summary">
<div class="metric"><strong>{run["new_notices"]}</strong><span>Email inputs</span></div>
<div class="metric"><strong>{run["sheet_rows"]}</strong><span>Sheet rows</span></div>
<div class="metric"><strong>{run["calendar_events"]}</strong><span>Calendar events</span></div>
<div class="metric"><strong>{run["telegram_alerts"]}</strong><span>Telegram alerts</span></div>
</section>
<section class="status-strip" aria-label="Routing breakdown">{status_cards}</section>
<section class="panel"><div class="panel-head"><h2>Per-email routing</h2><div class="tools"><input id="search" type="search" placeholder="Search notice or action" aria-label="Search routing results"><div class="filters"><button class="active" data-filter="all">All</button><button data-filter="eligible">Eligible</button><button data-filter="ineligible">Ineligible</button><button data-filter="unclear">Unclear</button><button data-filter="duplicate">Duplicate</button></div></div></div>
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
