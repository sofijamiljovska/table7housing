# Team 107 plan

**Challenge 02, Affordable Housing Stability. Track 1: Today at intake. Metro: New York.**

User: a legal-aid paralegal. A human reviews everything. Not tenant-facing, not legal advice.

## Demo scenario (the household is made up)

> We support housing intake in New York. A household on the 1300 block of
> St Nicholas Avenue has a nonpayment hearing Monday, December 14, with no hot
> water and a cold apartment. We have to corroborate active residential
> habitability conditions and match a stabilization fund before then.

What the record shows on that block (4 Class C violations):

| Request ID | Condition |
| --- | --- |
| NYC-19346146 | No hot water, one unit on the 3rd story |
| NYC-19346149 | No hot water, one unit on the 4th story |
| NYC-19346147 | Heating system inaccessible, boiler room locked |
| NYC-19346148 | Self-closing doors missing or defective |

What it cannot prove:

- No record on this block says there is **no heat**. The agent must say so.
- It does not show which building or unit is the tenant's.
- Records are dated October 31 to November 1, 2026. "Open" is as of the data snapshot.

Backup block for a mold story: 300 block of Gates Avenue (mold and water leaks).

## Required by the challenge

- [ ] ADK agent in Python
- [ ] `AI.EMBED` + `VECTOR_SEARCH` over complaint narratives
- [ ] Filter after search: residential and `closed_date IS NULL`; explain excluded `DECOY-*` rows
- [ ] At least one Google-managed MCP server (BigQuery)
- [ ] At least one tool we built
- [ ] Deployed on Cloud Run or Agent Runtime
- [ ] Equity audit with numbers (`audit_*` columns never go into prompts or ranking)
- [ ] Say which data is real, modeled (eviction filings) or planted

## The brief the agent returns (front end can mock this now)

1. Corroborating records: `request_id`, `block_address`, `raw_complaint_type`, `inspection_status`, similarity
2. Excluded records and why
3. Statute: `code_citation`, `ordinance_title`, key protection
4. Relief program: `program_name`, `administering_agency`, eligibility fit, `intake_url`
5. Neighborhood context and equity note
6. What the record cannot prove
7. Draft intake memo

## Owners

| Lane | Who |
| --- | --- |
| Data (load once; reloading overwrites) | |
| Agent | |
| Front end | |
| Story (deck, video, submission) | |

## Submit at https://portal.angelhack.com/a4i-console

Public repo, Google Cloud project link, pitch deck, video of 3 minutes or less.
