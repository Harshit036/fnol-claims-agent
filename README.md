# Autonomous FNOL Claims Processing Agent

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://fnol-claims-agent.streamlit.app/)

A lightweight, fully-Python agent that reads First Notice of Loss (FNOL) documents (PDF or TXT), extracts all required fields, detects missing or inconsistent data, classifies the claim, and routes it to the correct workflow — all presented through a Streamlit web UI.

---

## Project Structure

```
synapx-assignment/
├── app.py                          # Streamlit web UI
├── fnol_agent/                     # Core agent package
│   ├── __init__.py                 # Public API: analyze_document, analyze_text
│   ├── reader.py                   # PDF & TXT document reading
│   ├── extractor.py                # Regex-based field extraction
│   ├── validator.py                # Missing field & inconsistency detection
│   └── router.py                   # Claim routing logic
├── samples/                        # 5 ready-to-use FNOL sample documents
│   ├── fast_track_claim.txt
│   ├── investigation_claim.txt
│   ├── manual_review_claim.txt
│   ├── specialist_queue_claim.txt
│   └── standard_review_claim.txt
├── tests/
│   └── test_fnol_agent.py          # Unit tests covering all 5 routes
├── ACORD-Automobile-Loss-Notice-12.05.16.pdf
└── requirements.txt
```

---

## What It Does

### Fields Extracted

| Category | Fields |
|---|---|
| Policy Information | Policy Number, Policyholder Name, Effective Dates |
| Incident Information | Date, Time, Location, Description |
| Involved Parties | Claimant, Third Parties, Contact Details |
| Asset Details | Asset Type, Asset ID, Estimated Damage |
| Other Mandatory | Claim Type, Attachments, Initial Estimate |

### Routing Rules (priority order)

| Route | Trigger |
|---|---|
| 🚨 **Investigation Flag** | Description contains: `fraud`, `fraudulent`, `inconsistent`, `staged` |
| 🏥 **Specialist Queue** | Claim Type = injury |
| 📋 **Manual Review** | Any mandatory field missing, or data inconsistency detected |
| ⚡ **Fast-track** | All fields present + estimated damage < $25,000 |
| 📁 **Standard Review** | All fields present + estimated damage ≥ $25,000 |

Higher-risk routes always win when multiple rules fire (e.g., fraud + injury → Investigation Flag).

### Output Format (JSON)

```json
{
  "sourceDocument": "claim.txt",
  "extractedFields": { ... },
  "missingFields": [],
  "inconsistentFields": [],
  "recommendedRoute": "Fast-track",
  "reasoning": "estimated damage $4,800 is below $25,000."
}
```

---

## Quick Start

### 1. Install dependencies

```bash
python3 -m pip install -r requirements.txt
```

### 2. Launch the Streamlit UI

```bash
streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501) in your browser. Choose **Upload Document**, **Sample Claim**, or **Paste Text** from the sidebar.

### 3. CLI usage

```bash
# Single document
python3 -m fnol_agent samples/fast_track_claim.txt

# Multiple documents, save output
python3 -m fnol_agent samples/*.txt -o results.json

# Analyse the blank ACORD PDF form
python3 -m fnol_agent ACORD-Automobile-Loss-Notice-12.05.16.pdf
```

### 4. Run tests

```bash
python3 -m unittest
```

All 9 tests should pass, covering every routing branch.

---

## Design Decisions

- **Package layout** — logic is split across `reader`, `extractor`, `validator`, and `router` modules so each concern can be tested or replaced independently.
- **PDF reading** — `pdfplumber` is used when available; a pure-stdlib raw-stream parser falls back automatically if it is not installed.
- **No ML required** — field extraction uses targeted regex patterns. This keeps the solution deterministic, fast, and dependency-light. A production system would layer in an LLM or OCR for noisy scanned PDFs.
- **Routing priority** — fraud indicators outrank injury, which outranks missing fields, which outrank damage thresholds. This mirrors real-world insurance triage where high-risk signals must not be suppressed by lower-priority rules.
