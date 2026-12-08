"""Offline checks for the Google Maps client. Run: python FrontEnd/test_maps.py"""

import io
import json
import os
import sys
from unittest import mock

import maps

failures = []


def check(name: str, passed: bool, detail: object = "") -> None:
    print(f"{'PASS' if passed else 'FAIL'}  {name}  {detail}")
    if not passed:
        failures.append(name)


def component(kind, text, **flags):
    return {"componentType": kind, "componentName": {"text": text}, **flags}


def api_result(verdict, components, location=None):
    return {
        "result": {
            "verdict": verdict,
            "address": {
                "formattedAddress": "1342 Saint Nicholas Avenue, New York, NY 10033-6226, USA",
                "addressComponents": components,
            },
            "geocode": {"location": location or {"latitude": 40.8467, "longitude": -73.9352}},
            "uspsData": {"standardizedAddress": {"firstAddressLine": "1342 SAINT NICHOLAS AVE", "zipCode": "10033"}},
        }
    }


def run_validate(payload):
    response = io.BytesIO(json.dumps(payload).encode("utf-8"))
    with mock.patch.object(maps.urllib.request, "urlopen", return_value=response):
        return maps.validate_address("1342 St Nicholas Ave", "Manhattan")


COMPLETE = {"addressComplete": True, "validationGranularity": "PREMISE", "possibleNextAction": "CONFIRM"}

with mock.patch.dict(os.environ, {"GOOGLE_MAPS_API_KEY": ""}):
    check("no key -> not_configured", maps.validate_address("1 Main St") == {"error": "not_configured"})
    check("no key -> no image", maps.streetview_image(address="1 Main St") is None)
    check("no key -> metadata NOT_CONFIGURED",
          maps.streetview_metadata(address="1 Main St")["status"] == "NOT_CONFIGURED")

with mock.patch.dict(os.environ, {"GOOGLE_MAPS_API_KEY": "test-key"}):
    r = run_validate(api_result(COMPLETE, [
        component("street_number", "1342"),
        component("route", "Saint Nicholas Avenue"),
        component("sublocality_level_1", "New York", replaced=True),
        component("postal_code", "10033", inferred=True),
    ]))
    check("borough replacement and ZIP inference stay CONFIRMED", r["verdict"] == "CONFIRMED", r["verdict"])
    check("coordinates returned", r["latitude"] == 40.8467 and r["longitude"] == -73.9352)
    check("suggested street from components", r["suggested_street"] == "1342 Saint Nicholas Avenue", r["suggested_street"])

    r = run_validate(api_result(COMPLETE, [
        component("street_number", "1342"),
        component("route", "Saint Nicholas Avenue", spellCorrected=True),
    ]))
    check("spell-corrected street -> CORRECTED", r["verdict"] == "CORRECTED", r["verdict"])

    r = run_validate(api_result(
        {"validationGranularity": "OTHER", "possibleNextAction": "FIX", "hasUnconfirmedComponents": True},
        [component("street_number", "99999"), component("route", "Fake Street")],
    ))
    check("FIX -> UNCONFIRMED", r["verdict"] == "UNCONFIRMED", r["verdict"])

    payload = api_result(
        {"validationGranularity": "PREMISE", "possibleNextAction": "CONFIRM_ADD_SUBPREMISES"},
        [component("street_number", "348"), component("route", "Gates Avenue")],
    )
    payload["result"]["address"]["missingComponentTypes"] = ["subpremise"]
    r = run_validate(payload)
    check("missing apartment only -> CONFIRMED", r["verdict"] == "CONFIRMED", r["verdict"])

    payload = api_result(
        {"addressComplete": True, "validationGranularity": "PREMISE_PROXIMITY", "possibleNextAction": "CONFIRM"},
        [component("street_number", "520"), component("route", "West 138th Street")],
    )
    payload["result"]["address"]["unconfirmedComponentTypes"] = ["street_number"]
    r = run_validate(payload)
    check("unconfirmed house number -> UNCONFIRMED", r["verdict"] == "UNCONFIRMED", r["verdict"])

    with mock.patch.object(maps.urllib.request, "urlopen", side_effect=maps.urllib.error.URLError("down")):
        r = maps.validate_address("1342 St Nicholas Ave", "Manhattan")
        check("network failure fails soft", "error" in r, r)
        check("image failure fails soft", maps.streetview_image(lat=1, lng=2) is None)

sys.exit(1 if failures else 0)
