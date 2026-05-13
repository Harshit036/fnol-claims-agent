"""Streamlit UI for the FNOL Claims Processing Agent."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from fnol_agent import analyze_document, analyze_text


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

SAMPLE_FILES: dict[str, Path] = {
    "Fast-track": Path("samples/fast_track_claim.txt"),
    "Investigation Flag": Path("samples/investigation_claim.txt"),
    "Manual Review": Path("samples/manual_review_claim.txt"),
    "Specialist Queue": Path("samples/specialist_queue_claim.txt"),
    "Standard Review": Path("samples/standard_review_claim.txt"),
    "Blank ACORD PDF": Path("ACORD-Automobile-Loss-Notice-12.05.16.pdf"),
}

ROUTE_META: dict[str, dict[str, str]] = {
    "Fast-track":        {"color": "#027a48", "icon": "⚡"},
    "Manual Review":     {"color": "#b54708", "icon": "📋"},
    "Investigation Flag":{"color": "#b42318", "icon": "🚨"},
    "Specialist Queue":  {"color": "#5925dc", "icon": "🏥"},
    "Standard Review":   {"color": "#6b7280", "icon": "📁"},
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def analyze_upload(uploaded_file: Any) -> dict[str, Any]:
    suffix = Path(uploaded_file.name).suffix or ".txt"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(uploaded_file.getbuffer())
        tmp_path = Path(tmp.name)
    try:
        result = analyze_document(tmp_path)
        result["sourceDocument"] = uploaded_file.name
        return result
    finally:
        tmp_path.unlink(missing_ok=True)


def flatten_fields(fields: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for section, values in fields.items():
        for field_name, value in values.items():
            rows.append({
                "Section": section,
                "Field": field_name,
                "Value": "" if value is None else str(value),
                "Status": "Missing" if value in (None, "", [], {}) else "Found",
            })
    return rows


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def render_route_banner(result: dict[str, Any]) -> None:
    route = result["recommendedRoute"]
    meta = ROUTE_META.get(route, ROUTE_META["Standard Review"])
    color, icon = meta["color"], meta["icon"]

    st.markdown(
        f"""
        <div style="
            border-left: 5px solid {color};
            border-radius: 4px;
            padding: 16px 20px;
            margin: 8px 0 20px;
        ">
            <div style="color:{color};font-size:0.72rem;font-weight:700;
                        text-transform:uppercase;letter-spacing:.06em;margin-bottom:4px;">
                Recommended Route
            </div>
            <div style="font-size:1.75rem;font-weight:800;color:{color};line-height:1.2;">
                {icon}&nbsp;{route}
            </div>
            <div style="margin-top:8px;font-size:0.97rem;">
                {result["reasoning"]}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    field_rows = flatten_fields(result["extractedFields"])
    found_count = sum(r["Status"] == "Found" for r in field_rows)
    cols = st.columns(3)
    cols[0].metric("Missing Fields", len(result["missingFields"]))
    cols[1].metric("Inconsistencies", len(result["inconsistentFields"]))
    cols[2].metric("Extracted Values", found_count)


def render_fields_table(rows: list[dict[str, Any]]) -> None:
    df = pd.DataFrame(rows)

    def _style_status(val: str) -> str:
        if val == "Found":
            return "color: #027a48; font-weight: 600"
        return "color: #b42318; font-weight: 600"

    st.dataframe(
        df.style.map(_style_status, subset=["Status"]),
        use_container_width=True,
        hide_index=True,
    )


def render_result(result: dict[str, Any]) -> None:
    render_route_banner(result)

    fields_tab, issues_tab, json_tab = st.tabs(["📊 Fields", "⚠️ Issues", "{ } JSON"])

    with fields_tab:
        render_fields_table(flatten_fields(result["extractedFields"]))

    with issues_tab:
        left, right = st.columns(2)
        with left:
            st.markdown("**Missing Fields**")
            if result["missingFields"]:
                for f in result["missingFields"]:
                    st.markdown(f"- `{f}`")
            else:
                st.success("None — all mandatory fields present.")
        with right:
            st.markdown("**Inconsistencies**")
            if result["inconsistentFields"]:
                for f in result["inconsistentFields"]:
                    st.markdown(f"- {f}")
            else:
                st.success("None — no data inconsistencies detected.")

    with json_tab:
        st.json(result)
        st.download_button(
            label="⬇ Download JSON",
            data=json.dumps(result, indent=2),
            file_name="fnol_analysis.json",
            mime="application/json",
        )


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    st.set_page_config(
        page_title="FNOL Claims Agent",
        page_icon="📋",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.markdown(
        """
        <style>
          .block-container { padding-top: 1.4rem; max-width: 1180px; }
          h1 { font-size: 1.9rem; margin-bottom: 0.15rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.title("📋 FNOL Claims Processing Agent")
    st.caption(
        "Upload a First Notice of Loss document (PDF or TXT), pick a sample, "
        "or paste claim text to extract fields, detect issues, and get a routing decision."
    )

    # Sidebar
    with st.sidebar:
        st.header("Input Source")
        mode = st.radio(
            "Choose how to provide claim data:",
            ["Upload Document", "Sample Claim", "Paste Text"],
            label_visibility="collapsed",
        )
        st.divider()
        st.markdown(
            "**Routing rules**\n"
            "- 🚨 Fraud keywords → Investigation Flag\n"
            "- 🏥 Injury claim → Specialist Queue\n"
            "- 📋 Missing/inconsistent → Manual Review\n"
            "- ⚡ Damage < \\$25k → Fast-track\n"
            "- 📁 Damage ≥ \\$25k → Standard Review"
        )

    result: dict[str, Any] | None = None

    if mode == "Upload Document":
        uploaded = st.file_uploader(
            "Drop a PDF or TXT FNOL document here",
            type=["pdf", "txt", "text", "md"],
        )
        if uploaded is not None:
            with st.spinner("Analysing…"):
                result = analyze_upload(uploaded)

    elif mode == "Sample Claim":
        sample_label = st.sidebar.selectbox("Pick a sample", list(SAMPLE_FILES))
        with st.spinner("Analysing…"):
            result = analyze_document(SAMPLE_FILES[sample_label])
            result["sourceDocument"] = sample_label

    else:
        pasted = st.text_area(
            "Paste claim text below",
            height=280,
            placeholder="Policy Number: AUTO-12345\nPolicyholder Name: …",
        )
        if st.button("Analyse Claim", type="primary") and pasted.strip():
            with st.spinner("Analysing…"):
                result = analyze_text(pasted, "pasted_text")

    if result:
        st.divider()
        render_result(result)
    else:
        st.info("Awaiting claim input — choose a source in the sidebar.")


if __name__ == "__main__":
    main()
