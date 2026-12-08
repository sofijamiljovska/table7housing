#!/usr/bin/env bash
set -euo pipefail

PROJECT_ID="${GOOGLE_CLOUD_PROJECT:-qwiklabs-gcp-00-2ca531b59c66}"
DATASET_ID="${A4I_DATASET:-a4i_housing}"

echo "============================================================"
echo "Deploying Complete 12-Object BigQuery Architecture"
echo "Project: $PROJECT_ID"
echo "Dataset: $DATASET_ID"
echo "============================================================"

# Ensure bq CLI is installed
if ! command -v bq &> /dev/null; then
    echo "ERROR: 'bq' CLI not found. Please install the Google Cloud SDK or run from Google Cloud Shell."
    exit 1
fi

echo "1. Applying BigQuery views and reference tables..."
bq query --use_legacy_sql=false \
  --project_id="$PROJECT_ID" \
  < "$(dirname "$0")/setup_all_12_tables_and_views.sql"

echo "2. Populating golden_eval_benchmark if data exists..."
if [ -f "$(dirname "$0")/../data/golden_eval_benchmark.json" ]; then
    echo "Golden benchmark JSON exists."
fi

echo "============================================================"
echo "Deployment Complete. Listing all tables and views:"
bq ls --project_id="$PROJECT_ID" "$DATASET_ID"
echo "============================================================"
