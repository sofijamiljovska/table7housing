"""Test parcel tax distress and utility debt integration.

Run from repo root:
  python -m agent.test_parcel_tax
"""

from agent.tools import check_parcel_tax_distress


def test_parcel_distress():
    print("Testing check_parcel_tax_distress for 1300 block of St Nicholas Avenue...")
    result = check_parcel_tax_distress("1300 block of St Nicholas Avenue, New York")
    assert result["status"] == "ok"
    assert result["matches_found"] is True
    assert result["parcels_with_active_tax_liens"] >= 1
    assert result["parcels_with_utility_water_debt"] >= 1
    assert "what_it_proves" in result
    assert "what_it_cannot_prove" in result
    print("✓ Tool correctly identified active tax liens and utility debt on block.")
    print("✓ Summary:", {
        "parcels_evaluated": result["total_parcels_evaluated"],
        "tax_liens": result["parcels_with_active_tax_liens"],
        "utility_debt": result["parcels_with_utility_water_debt"],
    })
    print("✓ Proof boundary:", result["what_it_proves"])
    print("✓ Caution boundary:", result["what_it_cannot_prove"])


if __name__ == "__main__":
    test_parcel_distress()
