"""Live checks against BigQuery. Run: python agent/test_search.py"""

import sys

from search import _SEARCH_SQL, bigquery, classify, search_complaints

BLOCK = "1300 block of St. Nicholas Ave"
failures = []


def check(name: str, passed: bool, detail: object = "") -> None:
    print(f"{'PASS' if passed else 'FAIL'}  {name}  {detail}")
    if not passed:
        failures.append(name)


r = search_complaints("no hot water and the apartment is freezing", BLOCK)
ids = [m["request_id"] for m in r.get("matches", [])]
check("demo block found from loose wording", r["status"] == "ok", r.get("message", ""))
check("both no-hot-water records rank top 2",
      set(ids[:2]) == {"NYC-19346146", "NYC-19346149"}, ids)

# Decoys must never be evidence, and must be explained, across several phrasings.
client = bigquery.Client(location="US")
for problem in ["no heat, radiators stone cold", "black mold on the ceiling",
                "raw sewage backing up", "water leaking onto the breaker box"]:
    config = bigquery.QueryJobConfig(
        query_parameters=[bigquery.ScalarQueryParameter("problem", "STRING", problem)])
    rows = [dict(x) for x in client.query(_SEARCH_SQL, job_config=config).result()]
    decoys = [x for x in rows if x["request_id"].startswith("DECOY-")]
    everything = classify(rows, BLOCK, limit=len(rows))
    leaked = [m for k in ("matches", "same_census_tract")
              for m in everything[k] if m["planted_test_case"]]
    excluded = [x for x in everything["excluded_citywide"] if x["planted_test_case"]]
    best = min(i for i, x in enumerate(rows, 1) if x["request_id"].startswith("DECOY-"))
    check(f"'{problem}': 9 decoys excluded, 0 leaked",
          len(decoys) == 9 and len(excluded) == 9 and not leaked,
          f"(best decoy ranked #{best} of {len(rows)}: {rows[best-1]['request_id']})")

unknown = search_complaints("no heat", "9900 block Nowhere Street")
check("unknown block reports no records",
      unknown["status"] == "no_open_records_on_block" and not unknown["matches"])
check("bad input is rejected", search_complaints("no heat", "somewhere")["status"] == "error")

sys.exit(1 if failures else 0)
