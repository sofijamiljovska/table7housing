# Start the console with the Maps key from Secret Manager. The key is kept in this
# process's environment only: it is not printed or written to disk.
$project = "qwiklabs-gcp-00-2ca531b59c66"
$key = gcloud secrets versions access latest --secret=google-maps-api-key --project=$project
if ($LASTEXITCODE -ne 0 -or -not $key) {
    Write-Host "Could not read the Maps key from Secret Manager."
    exit 1
}
$env:GOOGLE_MAPS_API_KEY = "$key".Trim()
$python = Join-Path $PSScriptRoot "..\..\.venv\Scripts\python.exe"
if (-not (Test-Path $python)) { $python = "python" }
try {
    & $python -X utf8 -u (Join-Path $PSScriptRoot "server.py")
} finally {
    Remove-Item Env:GOOGLE_MAPS_API_KEY
}
