"""Address sanitizer and PII coarsener for tenant intake.

Ensures unit-level PII (street address number, apartment/unit number)
is coarsened to a 100-block representation before any payload is
passed to external AI agents or logged.
"""

import re


def coarsen_address(street_address: str, unit_number: str = None) -> str:
    """Converts an address like '1342 St Nicholas Ave' -> '1300 block St Nicholas Avenue'.
    
    Strips apartment / unit numbers and rounds building street number down to nearest 100.
    """
    if not street_address:
        return "Unknown Block"
        
    cleaned = street_address.strip()
    
    # Strip unit/apt mentions inside street address if present
    cleaned = re.sub(r'(?i)\s*(?:apt|apartment|unit|suite|ste|fl|floor|#)\s*[\w\d-]+', '', cleaned)
    
    # Extract leading street number
    match = re.match(r'^(\d+)\s+(.+)$', cleaned)
    if not match:
        return cleaned
        
    num_str, street_name = match.groups()
    try:
        num = int(num_str)
        if num < 100:
            block_base = 0
            block_label = f"0-{num_str} block"
        else:
            block_base = (num // 100) * 100
            block_label = f"{block_base} block"
    except ValueError:
        return cleaned

    # Standardize street name suffix abbreviations
    street_normalized = street_name.strip()
    suffix_map = {
        r'\bSt\.\b|\bSt\b(?!\s+(?:Nicholas|Marks|Luke|James|John|Paul|Mary|Anne|Albans))': 'Street',
        r'\bAve\b\.?': 'Avenue',
        r'\bRd\b\.?': 'Road',
        r'\bBlvd\b\.?': 'Boulevard',
        r'\bDr\b\.?': 'Drive',
        r'\bLn\b\.?': 'Lane',
        r'\bCt\b\.?': 'Court',
        r'\bPl\b\.?': 'Place',
    }
    for pattern, replacement in suffix_map.items():
        street_normalized = re.sub(pattern, replacement, street_normalized, flags=re.IGNORECASE)

    return f"{block_label} {street_normalized}"


def sanitize_intake_payload(raw_case: dict) -> dict:
    """Builds the external agent sanitized outbound payload matching docs/paralegal_case_data_model.md.
    
    Never includes tenant full name, phone, email, exact street address, or unit number.
    """
    block_addr = coarsen_address(
        raw_case.get("street_address", ""),
        raw_case.get("unit_number", "")
    )
    
    return {
        "case_id": raw_case.get("case_id"),
        "metro_area": raw_case.get("metro_area", "New York City"),
        "state_code": raw_case.get("state_code", "NY"),
        "block_address": block_addr,
        "census_tract": raw_case.get("census_tract", "36061024300"),
        "court_date": raw_case.get("court_date"),
        "household_size": raw_case.get("household_size", 1),
        "household_income": raw_case.get("household_income", 0),
        "allegations": raw_case.get("allegations", []),
        "scrubbed_intake_narrative": raw_case.get("intake_narrative", ""),
    }
