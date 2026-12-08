# FrontEnd — Paralegal Stabilization Navigator Console

Self-contained frontend UI and local API server for the **Affordable Housing Stability & Eviction Prevention Navigator** (Team 107, NYC Metro).

> **Design mockup, not the product.** It does not call the agent, Gemini or BigQuery;
> briefs and chat replies are scripted. Tenants are made up. Some record numbers
> (for example `NYC-20184491`) are not in our data, and Manhattan findings appear on
> other blocks. Legal drafting and rent calculations have not been reviewed. The
> working agent is in [`../agent`](../agent).

## Quick Start

From the repository root:
```bash
python3 FrontEnd/server.py
```

Or from inside `FrontEnd/`:
```bash
cd FrontEnd
python3 server.py
```

Then open [http://localhost:8000](http://localhost:8000) in your browser.

## Contents
- `static/index.html` — Home Queue Dashboard, Case Detail Workbench (Brief, Agent Navigator Chat, Full Intake Profile), and New Intake Drawer (blank walk-in default + Multilingual Spanish/English Audio intake with 1-click Clear/Start Over).
- `server.py` — Zero-dependency Python 3 HTTP server & REST API (`/api/cases`, `/api/cases/<id>/research`, `/api/cases/<id>/chat`, `/api/cases/<id>/accept`).
- `agent/pipeline.py` — 7-part Tenant Stabilization Brief generator.
- `agent/navigator_chat.py` — Case-grounded Agent Navigator legal aid chat engine (evidentiary boundaries, OSC Affirmation drafting, One-Shot Deal checklists, rent abatement calculations, statutory defenses).
- `agent/sanitizer.py` — PII-safe 100-block address coarsener.
