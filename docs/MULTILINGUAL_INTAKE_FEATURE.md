# Multilingual Audio & Phone Intake Feature Guide (For UI Team)

## 1. Feature Concept & Judge Pitch

In New York City Housing Court, over **60% of low-income tenants facing eviction are non-English native speakers** (predominantly Spanish, Mandarin, and Bengali). In our target demo neighborhood of Washington Heights (Census Tract `36061026100`), **88.3% of residents are Hispanic**.

### How it fits our Paralegal-Owned Architecture:
- **Tenant talks, Paralegal decides:** The tenant speaks over the phone or in the intake clinic in their native language (e.g. Spanish).
- **Instant Speech-to-Text & Translation:** The intake workstation transcribes the audio and translates it to English side-by-side.
- **Auto-Extraction:** It extracts the 5 key parameters needed by the Navigator agent:
  1. `problem` (e.g., "no hot water, cold radiators, locked boiler room")
  2. `block_address` (e.g., "1300 block St Nicholas Avenue")
  3. `household_size` (e.g., 3)
  4. `annual_income_usd` (e.g., $26,400)
  5. `hearing_date` (e.g., "2026-12-14" - this Monday)
- **Legal Safeguard:** The paralegal reviews the English transcript, verifies the facts, and triggers the Navigator Agent. **No direct legal advice is given to the tenant by an AI.**

---

## 2. Pre-Packaged Demo Assets in `ui_data_package/`

To guarantee a smooth presentation without relying on live microphone permissions or background room noise:

### A. Pre-packaged JSON: `ui_data_package/multilingual_intake_scenarios.json`
Contains ready-to-load scenarios:
- **Scenario 1 (Spanish Phone Intake):** Maria Santos calling from 1300 St. Nicholas Ave in Spanish:
  > *"Hola buenas tardes, llamo porque tengo una audiencia de desalojo este lunes por falta de pago... en el edificio no tenemos agua caliente desde hace casi tres semanas y los radiadores están completamente fríos..."*
  - Automatically translates to English.
  - Matches HPD Class C violations `NYC-19346146` & `NYC-19346147` on that block.
  - Matches Relief Program `BUL-NY-02` (Legal Aid Spiegel Defense) and `BUL-NY-04` (Emergency Repair Clinic).
- **Scenario 2 (English Mold Intake):** Jerome Jenkins from 300 Gates Ave (Bed-Stuy).

### B. Python Translation Helper: `ui_data_package/intake_translator.py`
Provides two helper functions:
```python
from ui_data_package.intake_translator import get_demo_scenarios, parse_and_translate_intake

# 1. Load the demo scenarios
scenarios = get_demo_scenarios()

# 2. Or pass any custom Spanish / native text:
result = parse_and_translate_intake(
    raw_text="No tenemos agua caliente en el 1300 de St Nicholas Ave...",
    source_language="Spanish"
)
# Returns detected_language, translated_english, and structured extracted_fields dict
```

---

## 3. UI Component Blueprint (Suggested Streamlit / Gradio / React Layout)

```
+-----------------------------------------------------------------------------------------+
|  🎙️ MULTILINGUAL TENANT INTAKE                                                          |
+-----------------------------------------------------------------------------------------+
|  Quick-Load Sample Intake:                                                              |
|  [ 🇪🇸 Spanish: 1300 St Nicholas Ave (Maria Santos) ]  [ 🇺🇸 English: 300 Gates Ave ]     |
|                                                                                         |
|  Source Language: [ Spanish (Detected) ▼ ]                                              |
|                                                                                         |
|  +------------------------------------+-----------------------------------------------+ |
|  | Tenant Speech Transcript (Spanish) | Translated Paralegal Intake (English)         | |
|  +------------------------------------+-----------------------------------------------+ |
|  | "Hola buenas tardes, llamo porque  | "Hello good afternoon, I'm calling because I  | |
|  | tengo una audiencia de desalojo... | have an eviction hearing this Monday... we    | |
|  | no tenemos agua caliente desde     | haven't had hot water for almost three        | |
|  | hace casi tres semanas y los       | weeks and the radiators are cold. Boiler room | |
|  | radiadores están fríos..."         | is locked. Family of 3, income $2,200/mo..."  | |
|  +------------------------------------+-----------------------------------------------+ |
|                                                                                         |
|  Extracted Case Parameters (Auto-populated):                                            |
|  • Problem: "no hot water for 3 weeks, freezing radiators, locked boiler room"          |
|  • Block: "1300 block St Nicholas Avenue"  | Household Size: [ 3 ]                      |
|  • Income: [ $26,400/yr ]                  | Court Hearing Date: [ 2026-12-14 ]         |
|                                                                                         |
|  [ Transfer to Dossier & Run Stabilization Navigator ➔ ]                                |
+-----------------------------------------------------------------------------------------+
```

---

## 4. Why This Scores High on the Judging Rubric

1. **Human-Centered Empathy:** Demonstrates that the team understands that NYC housing court is overwhelmingly multilingual and stressful.
2. **Responsible AI & Governance:** The AI acts as an administrative translation and transcription tool for the paralegal, never practicing law directly on a tenant.
3. **Seamless Agent Handoff:** The translated fields plug directly into `agent.search.search_complaints()` and `agent.tools.check_relief_programs()`.
