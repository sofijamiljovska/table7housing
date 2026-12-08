"""Google Maps Platform client for intake address validation and Street View.

Uses only the standard library. Every call fails soft: when the API key is
missing or Google returns an error, callers get None or {"error": ...} so
intake and case views keep working without Maps.
"""

import json
import os
import urllib.error
import urllib.parse
import urllib.request

ADDRESS_VALIDATION_URL = "https://addressvalidation.googleapis.com/v1:validateAddress"
STREETVIEW_URL = "https://maps.googleapis.com/maps/api/streetview"
STREETVIEW_METADATA_URL = "https://maps.googleapis.com/maps/api/streetview/metadata"
TIMEOUT_SEC = 8

BUILDING_GRANULARITIES = {"PREMISE", "SUB_PREMISE"}
STREET_COMPONENTS = {"street_number", "route"}


def _api_key():
    return os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()


def is_configured() -> bool:
    return bool(_api_key())


def _classify(result: dict) -> str:
    verdict = result.get("verdict", {})
    address = result.get("address", {})
    # The unit is collected separately and never sent, so a missing
    # subpremise does not make the building address incomplete.
    missing = set(address.get("missingComponentTypes", [])) - {"subpremise"}
    if (
        verdict.get("possibleNextAction") == "FIX"
        or missing
        or set(address.get("unconfirmedComponentTypes", [])) & STREET_COMPONENTS
        or verdict.get("validationGranularity") not in BUILDING_GRANULARITIES
    ):
        return "UNCONFIRMED"
    # Borough -> city replacement and ZIP inference are routine for NYC, so
    # only changes to the house number or street name count as corrections.
    for comp in address.get("addressComponents", []):
        if comp.get("componentType") in STREET_COMPONENTS and (
            comp.get("spellCorrected") or comp.get("replaced") or comp.get("inferred")
        ):
            return "CORRECTED"
    return "CONFIRMED"


def _suggested_street(result: dict) -> str:
    parts = {
        c.get("componentType"): c.get("componentName", {}).get("text", "")
        for c in result.get("address", {}).get("addressComponents", [])
    }
    if parts.get("street_number") and parts.get("route"):
        return f"{parts['street_number']} {parts['route']}"
    return result.get("uspsData", {}).get("standardizedAddress", {}).get("firstAddressLine", "")


def validate_address(street: str, borough: str = "") -> dict:
    """Validates a NYC street address and returns a compact verdict dict."""
    key = _api_key()
    if not key:
        return {"error": "not_configured"}
    if not (street or "").strip():
        return {"error": "empty_address"}

    locality = f"{borough}, NY" if borough else "New York, NY"
    body = json.dumps({
        "address": {"regionCode": "US", "addressLines": [street.strip(), locality]},
        "enableUspsCass": True,
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{ADDRESS_VALIDATION_URL}?key={urllib.parse.quote(key)}",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SEC) as resp:
            result = json.loads(resp.read().decode("utf-8")).get("result", {})
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        return {"error": f"request_failed: {exc}"}

    location = result.get("geocode", {}).get("location", {})
    postal = result.get("uspsData", {}).get("standardizedAddress", {}).get("zipCode", "")
    return {
        "verdict": _classify(result),
        "formatted_address": result.get("address", {}).get("formattedAddress", ""),
        "suggested_street": _suggested_street(result),
        "postal_code": postal,
        "latitude": location.get("latitude"),
        "longitude": location.get("longitude"),
        "input_street": street.strip(),
        "input_borough": borough,
    }


def _location_param(lat=None, lng=None, address: str = "") -> str:
    if lat is not None and lng is not None:
        return f"{lat},{lng}"
    return address


def streetview_metadata(lat=None, lng=None, address: str = "") -> dict:
    """Checks Street View coverage (free endpoint). Returns {"status": ...}."""
    key = _api_key()
    if not key:
        return {"status": "NOT_CONFIGURED"}
    location = _location_param(lat, lng, address)
    if not location:
        return {"status": "NO_LOCATION"}
    query = urllib.parse.urlencode({"location": location, "source": "outdoor", "key": key})
    try:
        with urllib.request.urlopen(f"{STREETVIEW_METADATA_URL}?{query}", timeout=TIMEOUT_SEC) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        return {"status": "ERROR", "error": str(exc)}


def streetview_image(lat=None, lng=None, address: str = "", size: str = "640x360"):
    """Returns Street View Static JPEG bytes, or None on failure."""
    key = _api_key()
    location = _location_param(lat, lng, address)
    if not key or not location:
        return None
    query = urllib.parse.urlencode({
        "size": size,
        "location": location,
        "fov": 80,
        "source": "outdoor",
        "return_error_code": "true",
        "key": key,
    })
    try:
        with urllib.request.urlopen(f"{STREETVIEW_URL}?{query}", timeout=TIMEOUT_SEC) as resp:
            return resp.read()
    except (urllib.error.URLError, TimeoutError):
        return None
