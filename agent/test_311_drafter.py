"""Unit test for draft_311_inspection_request tool."""

from agent.tools import draft_311_inspection_request


def test_heat_emergency_classification():
    res = draft_311_inspection_request(
        block_address="1300 block St Nicholas Avenue",
        hazard_category="heat",
        narrative_details="Apartment freezing, radiators unresponsive for 3 days",
        indoor_temp_f=50,
        landlord_notified_date="2026-12-05",
    )
    assert res["status"] == "ok"
    assert "Class C" in res["violation_classification"]
    assert res["is_emergency_priority"] is True
    assert "50°F" in res["official_311_submission_script"]
    assert any("Daily Room Temperature Log" in item for item in res["tenant_evidence_checklist"])
    assert "requires_open_habitability_case = False" in res["zero_record_relief_guidance"]


def test_mold_classification():
    res = draft_311_inspection_request(
        block_address="1400 block Amsterdam Avenue",
        hazard_category="mold",
        narrative_details="Large black mold patch on bathroom ceiling spreading into bedroom",
        affected_rooms="bathroom and bedroom",
    )
    assert res["status"] == "ok"
    assert "Class B" in res["violation_classification"]
    assert "Local Law 55" in res["violation_classification"]
    assert any("Photographic & Video Evidence" in item for item in res["tenant_evidence_checklist"])


def test_hot_water_emergency():
    res = draft_311_inspection_request(
        block_address="500 block W 145th Street",
        hazard_category="hot_water",
        narrative_details="No hot water at any tap in the apartment",
    )
    assert res["status"] == "ok"
    assert "Class C" in res["violation_classification"]
    assert res["is_emergency_priority"] is True
    assert "120°F" in res["statutory_mandate"]


if __name__ == "__main__":
    test_heat_emergency_classification()
    test_mold_classification()
    test_hot_water_emergency()
    print("All 311 drafter tests passed successfully!")
