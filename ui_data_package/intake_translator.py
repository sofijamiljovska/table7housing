"""Multilingual Speech-to-Text & Translation intake helper for Navigator UI.

Supports:
1. One-click loading of realistic demo phone audio/text scenarios (Spanish, English).
2. Live translation and structured field extraction using Gemini via Vertex AI.
"""

import json
import os
from pathlib import Path
from typing import Any

import google.auth
from google import genai
from google.genai import types

SCENARIOS_PATH = Path(__file__).parent / "multilingual_intake_scenarios.json"


def get_demo_scenarios() -> list[dict[str, Any]]:
    """Return pre-packaged realistic multilingual intake test cases."""
    if not SCENARIOS_PATH.exists():
        return []
    with open(SCENARIOS_PATH, encoding="utf-8") as f:
        return json.load(f)


def parse_and_translate_intake(raw_text: str, source_language: str = "auto") -> dict[str, Any]:
    """Translate raw tenant narrative to English and extract structured intake fields.

    Uses Gemini 3.8 / 2.0 to translate tenant narrative and extract the 5 facts
    needed by the Navigator agent tools:
      - problem: tenant's issue in plain words
      - block_address: 100-block and street name
      - household_size: integer
      - annual_income_usd: integer
      - hearing_date: YYYY-MM-DD (or estimated)
    """
    _, project = google.auth.default()
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT", project)

    client = genai.Client(vertexai=True, project=project_id, location="us-central1")

    prompt = f"""
You are a legal-aid intake translation assistant for New York City Housing Court paralegals.
A tenant provided the following intake narrative (Source language: {source_language}):
\"\"\"{raw_text}\"\"\"

Task:
1. Translate the narrative accurately into clear English.
2. Extract the structured fields required for the triage tools. If a field is not mentioned, use null.
3. If household monthly income is given, multiply by 12 to get annual_income_usd.

Respond ONLY with valid JSON in this exact structure:
{{
  "detected_language": "string",
  "translated_english": "string",
  "extracted_fields": {{
    "problem": "plain words describing habitability issue (e.g. no hot water, broken boiler)",
    "block_address": "100-block and street, e.g. 1300 block St Nicholas Avenue",
    "household_size": integer or null,
    "annual_income_usd": integer or null,
    "hearing_date": "YYYY-MM-DD or null"
  }},
  "paralegal_notes": "one sentence summarizing key urgency or missing facts"
}}
"""
    response = client.models.generate_content(
        model=os.getenv("AGENT_MODEL", "gemini-2.0-flash"),
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0.1,
        ),
    )
    return json.loads(response.text)
