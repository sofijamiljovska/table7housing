# FrontEnd: Paralegal Stabilization Navigator Console

Prototype web console by Zeel, connected to the agent in [`../agent`](../agent).

## Run it

From the repository root, after the agent setup in [`../agent/README.md`](../agent/README.md)
(including `agent/.env` and Application Default Credentials):

```bash
pip install -r agent/requirements.txt
python FrontEnd/server.py
```

Open http://127.0.0.1:8770 (set `PORT` to change it). Research takes about one to
two minutes per case.

## What is real

| Part | Source |
| --- | --- |
| Records, exclusions, statutes, programs, neighborhood figures | The agent's own tools over BigQuery |
| Draft memo and chat | The ADK agent (`gemini-3.8-flash`) |
| Tenants, case queue, priority labels | Made-up sample data held in memory |

Tenant name, phone, unit and docket number are not sent to the model. The free-text
intake statement is sent, so use made-up details only.

## Google Maps (optional, by Jim)

Set `GOOGLE_MAPS_API_KEY` to turn on address validation and Street View. Without it
the console says Maps is not configured and everything else works. When on, the
building address (never the unit) is sent to Google Maps. Offline check:
`python FrontEnd/test_maps.py`. Not yet tried with a real key.

## Limits

- Local prototype: no sign-in, nothing is saved, it listens on this computer only.
- It is not deployed. The Cloud Run service runs the agent with ADK's web interface.
- Not legal advice. An attorney reviews everything.
