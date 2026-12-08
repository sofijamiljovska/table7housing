"""Test connection to Google Cloud BigQuery and verify all 12 tables and views."""

import os
import sys

PROJECT_ID = os.environ.get("GOOGLE_CLOUD_PROJECT", "qwiklabs-gcp-00-2ca531b59c66")
DATASET_ID = os.environ.get("A4I_DATASET", "a4i_housing")

EXPECTED_OBJECTS = [
    "acs_tract_housing_tenure",
    "court_eviction_filings",
    "municipal_311_housing_complaints",
    "municipal_housing_ordinance_statutes",
    "rental_relief_program_bulletins",
    "complaints_embedded",
    "v_active_residential_complaints",
    "v_tract_compounding_risk",
    "v_decoy_audit_dictionary",
    "fpl_poverty_guidelines",
    "golden_eval_benchmark",
    "statutory_protections",
]

def main():
    print(f"Connecting to Google Cloud Project: {PROJECT_ID}")
    print(f"Dataset: {DATASET_ID}")
    try:
        from google.cloud import bigquery
        client = bigquery.Client(project=PROJECT_ID)
        tables = list(client.list_tables(f"{PROJECT_ID}.{DATASET_ID}"))
        found = {t.table_id: t.table_type for t in tables}
        
        print(f"\nDiscovered {len(tables)} tables/views in `{PROJECT_ID}.{DATASET_ID}`:\n" + "-"*60)
        for t_id, t_type in sorted(found.items()):
            print(f"  [{t_type:<5}] {t_id}")

        print("\nVerification Checklist:")
        for exp in EXPECTED_OBJECTS:
            status = "✓ FOUND" if exp in found else "✗ MISSING"
            print(f"  {exp:<38} {status}")
            
    except Exception as exc:
        print(f"\n[Connection Notice] Could not connect directly from this terminal: {exc}")
        print("\nTo connect locally:")
        print("1. Set your team GCP project:")
        print(f"   export GOOGLE_CLOUD_PROJECT=\"{PROJECT_ID}\"")
        print("2. Authenticate gcloud:")
        print("   gcloud auth application-default login")

if __name__ == "__main__":
    main()
