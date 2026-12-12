import streamlit as st
import pandas as pd
import plotly.express as px
import sqlite3
import os
import json
import uuid
import hashlib
from datetime import datetime

# =========================================================
# 1. CONFIGURATION
# =========================================================
st.set_page_config(
    page_title="SmartInspection AI | Odisha",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="collapsed"
)

DATA_PATH = "data/odisha_division_lt_2024-25.csv"
DB_PATH = "smartinspection.db"

DISCOMS = {
    "TPCODL": "Central Odisha",
    "TPNODL": "North Odisha",
    "TPWODL": "Western Odisha",
    "TPSODL": "Southern Odisha"
}

REQUIRED_COLUMNS = [
    "financial_year", "discom", "division", "lt_consumers",
    "lt_input_mu_est", "lt_sold_mu", "lt_loss_pct",
    "collection_eff_pct", "atc_loss_pct"
]
NUMERIC_COLUMNS = [
    "lt_consumers", "lt_input_mu_est", "lt_sold_mu",
    "lt_loss_pct", "collection_eff_pct", "atc_loss_pct"
]

# =========================================================
# 2. SESSION STATE
# =========================================================
if "active_page" not in st.session_state:
    st.session_state.active_page = "Home"
if "active_discom" not in st.session_state:
    st.session_state.active_discom = "All"
if "current_upload_id" not in st.session_state:
    st.session_state.current_upload_id = None
if "current_upload_hash" not in st.session_state:
    st.session_state.current_upload_hash = None
if "active_analysis_id" not in st.session_state:
    st.session_state.active_analysis_id = None


def go_to_page(page):
    st.session_state.active_page = page


def select_discom(code):
    st.session_state.active_discom = code
    st.session_state.active_page = "Dashboard"


# =========================================================
# 3. DATABASE
# =========================================================
def get_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def initialise_database():
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS upload_batches (
            upload_id TEXT PRIMARY KEY,
            file_name TEXT NOT NULL,
            uploaded_at TEXT NOT NULL,
            row_count INTEGER NOT NULL,
            discoms TEXT,
            districts TEXT,
            status TEXT NOT NULL DEFAULT 'Uploaded'
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS upload_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            upload_id TEXT NOT NULL,
            row_number INTEGER NOT NULL,
            row_json TEXT NOT NULL,
            FOREIGN KEY(upload_id) REFERENCES upload_batches(upload_id)
        )
    """)
    conn.execute("""
        
def get_upload_records(upload_id):
    conn = get_connection()
    rows = conn.execute(
        "SELECT row_json FROM upload_records WHERE upload_id=? ORDER BY row_number",
        (upload_id,)
    ).fetchall()
    conn.close()
    if not rows:
        return pd.DataFrame()
    return prepare_data(pd.DataFrame([json.loads(row["row_json"]) for row in rows]))


def get_analysis_records(analysis_id):
    conn = get_connection()
    rows = conn.execute(
        "SELECT row_json FROM analysis_records WHERE analysis_id=? ORDER BY row_number",
        (analysis_id,)
    ).fetchall()
    conn.close()
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame([json.loads(row["row_json"]) for row in rows])


def get_analyses():
    conn = get_connection()
    rows = conn.execute("""
        SELECT a.analysis_id, a.upload_id, a.analysed_at, a.row_count,
               a.high_count, a.medium_count, a.low_count, b.file_name,
               b.discoms, b.districts
        FROM analysis_runs a
        JOIN upload_batches b ON b.upload_id=a.upload_id
        ORDER BY a.analysed_at DESC
    """).fetchall()
    conn.close()
    return [dict(row) for row in rows]


def calculate_risk(row):
    score = 0
    loss = row.get("atc_loss_pct")
    lt_loss = row.get("lt_loss_pct")
    collection = row.get("collection_eff_pct")
    sold = row.get("lt_sold_mu")
    supplied = row.get("lt_input_mu_est")

    if pd.notna(loss):
        if loss >= 40:
            score += 50
        elif loss >= 30:
            score += 35
        elif loss >= 20:
            score += 20
        elif loss >= 10:
            score += 10

    if pd.notna(lt_loss) and lt_loss > 20:
        score += 15
    if pd.notna(collection) and collection < 80:
        score += 20
    if pd.notna(supplied) and pd.notna(sold) and sold > supplied:
        score += 15
    return min(score, 100)


def get_risk_level(score):
    if score >= 60:
        return "High"
    if score >= 30:
        return "Medium"
    return "Low"


def check_quality(row):
    if pd.isna(row["lt_input_mu_est"]):
        return "Missing input data"
    if pd.isna(row["lt_sold_mu"]):
        return "Missing billed/sold data"
    if row["lt_input_mu_est"] < 0 or row["lt_sold_mu"] < 0:
        return "Negative unit value - verify"
    if row["lt_sold_mu"] > row["lt_input_mu_est"]:
        return "Sold exceeds input - verify"
    if pd.notna(row["collection_eff_pct"]) and row["collection_eff_pct"] > 100:
        return "Collection efficiency above 100% - verify"
    if row["data_check"].strip():
        return row["data_check"]
    return "No basic check flagged"


def analyse_dataframe(data):
    result = data.copy()
    result["risk_score"] = result.apply(calculate_risk, axis=1)
    result["risk_level"] = result["risk_score"].apply(get_risk_level)
    result["data_quality_flag"] = result.apply(check_quality, axis=1)
    result["verification_priority"] = result["risk_level"].map({
        "High": "Priority verification",
        "Medium": "Review recommended",
        "Low": "Routine monitoring"
    })
    return result
[data-testid="stMetric"] {
    background: linear-gradient(145deg,#142b45,#102238);
    border: 1px solid #244363; border-radius: 15px;
    padding: 18px; box-shadow: 0 8px 25px #00000035;
}
[data-testid="stMetricLabel"] {color:#9bb8d6 !important;}
[data-testid="stMetricValue"] {color:#50d8ef !important;}
div[data-testid="stDataFrame"] {border:1px solid #254361;border-radius:12px;}
.stButton>button {
    background:linear-gradient(100deg,#087fba,#16b7cb);
    color:white; border:1px solid #2cabc9; border-radius:9px;
    font-weight:650; transition:all .2s ease;
}
.stButton>button:hover {
    background:linear-gradient(100deg,#12a4dc,#29d3d9);
    color:#061526; transform:translateY(-2px);
    box-shadow:0 7px 22px #00bce955;
}
div[data-baseweb="select"]>div,div[data-baseweb="input"]>div,
div[data-baseweb="textarea"]>div {background:#142b45;border-color:#31516f;color:white;}
div[data-baseweb="select"] * {color:white;}
.stTextArea textarea {background:#142b45;color:white;}
.stFileUploader {background:#10243a;border:1px dashed #2b719b;padding:15px;border-radius:12px;}
hr {border-color:#25415d;}
.hero {
    background:radial-gradient(circle at 80% 30%,#167bb0 0%,transparent 35%),
               linear-gradient(115deg,#07182b,#103a62 60%,#075b79);
    border:1px solid #28749a;border-radius:22px;padding:48px 40px;
    margin:20px 0 28px 0;box-shadow:0 15px 45px #00000055;
}
.hero h1 {font-size:clamp(32px,5vw,52px);line-height:1.15;color:white !important;}
.hero p {max-width:760px;color:#d3e8fa;font-size:16px;line-height:1.7;}
.eyebrow {color:#54e4ed;letter-spacing:3px;font-weight:700;font-size:12px;}
.section-heading {color:#f0f6ff;font-size:25px;font-weight:750;margin:22px 0 8px;}
.section-caption {color:#8ea8c4;margin-bottom:18px;}
.discom-card {
    background:linear-gradient(145deg,#142c46,#0c1d31);
    border:1px solid #294967;border-radius:16px;padding:22px;
    min-height:145px;margin-bottom:12px;box-shadow:0 8px 22px #00000035;
}
.discom-card h3 {color:white !important;font-size:23px;margin:6px 0;}
.discom-card p {color:#9bb8d6;margin:0;}
.card-label {color:#40d4e9;font-size:11px;letter-spacing:2px;font-weight:750;}
.feature-card {background:#112740;border:1px solid #254461;border-radius:14px;padding:19px;min-height:130px;}
.feature-card h3 {color:#57d9ec !important;}
.footer {border-top:1px solid #25415d;margin-top:42px;padding-top:18px;text-align:center;color:#7994b1;font-size:12px;}
.small-note {color:#91a9c2;font-size:12px;}
</style>
""", unsafe_allow_html=True)


# =========================================================
# 6. TOP NAVIGATION
# =========================================================
st.markdown("""
<div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;">
  <div style="font-size:32px;">⚡</div>
  <div>
    <div style="font-size:25px;font-weight:850;color:#ffffff;">
      SMART<span style="color:#35d4e8;">INSPECTION</span> AI
    </div>
    <div style="font-size:10px;letter-spacing:3px;color:#8faecc;">
      ELECTRICITY DISTRIBUTION INTELLIGENCE
    </div>
  </div>
</div>
""", unsafe_allow_html=True)

pages = ["Home", "Dashboard", "Area Analysis", "Upload Data", "Inspection Reports", "About"]
nav_columns = st.columns(6)
for i, page_name in enumerate(pages):
    with nav_columns[i]:
        st.button(
            page_name, key=f"navigation_{page_name}",
            use_container_width=True,
            type="primary" if st.session_state.active_page == page_name else "secondary",
            on_click=go_to_page, args=(page_name,)
        )
st.markdown("---")

filter_col, status_col = st.columns([3, 2])
with filter_col:
    st.markdown(
        "<span style='color:#55d9e9;font-weight:700;'>⚡ SELECT DISTRIBUTION NETWORK</span>",
        unsafe_allow_html=True
    )
    discom_options = ["All"] + list(DISCOMS.keys())
    current = st.session_state.active_discom
    selected_index = discom_options.index(current) if current in discom_options else 0
    selected_discom = st.selectbox(
        "Distribution Company", discom_options, index=selected_index, key="global_discom_filter"
    )
    st.session_state.active_discom = selected_discom
with status_col:
    st.markdown(
        "<div style='text-align:right;padding-top:25px;color:#8ea8c4;font-size:13px;'>"
        "ODISHA • HACKATHON PROTOTYPE</div>",
        unsafe_allow_html=True
    )

page = st.session_state.active_page
sample_df = analyse_dataframe(load_sample_data())
sample_filtered = sample_df.copy()
if selected_discom != "All":
    sample_filtered = sample_filtered[sample_filtered["discom"] == selected_discom]

            )
            st.plotly_chart(style_chart(fig), use_container_width=True)

        st.markdown("### Division Risk Ranking")
        st.dataframe(
            dashboard_df.sort_values("risk_score", ascending=False)[
                ["discom", "district", "division", "atc_loss_pct", "risk_score", "risk_level", "data_quality_flag"]
            ],
            use_container_width=True, hide_index=True
        )


# =========================================================
# 9. AREA ANALYSIS
# =========================================================
elif page == "Area Analysis":
    st.markdown("## 🔎 Area-wise Electricity Analysis")
    analyses = get_analyses()
    if analyses:
        preferred_id = st.session_state.active_analysis_id
        chosen = next((a for a in analyses if a["analysis_id"] == preferred_id), analyses[0])
        area_df = get_analysis_records(chosen["analysis_id"])
        st.caption(f"Based on analysed upload: {chosen['file_name']} • {chosen['analysed_at']}")
    else:
        area_df = sample_filtered.copy()
        st.caption("Illustrative sample dataset — upload and analyse operational data for officer-specific results.")

    if selected_discom != "All" and not area_df.empty:
        area_df = area_df[area_df["discom"] == selected_discom]

    if area_df.empty:
        st.info("No data for this selection. Upload and analyse a CSV first.")
    else:
        if "risk_level" not in area_df.columns:
            area_df = analyse_dataframe(prepare_data(area_df))
        years = sorted(area_df["financial_year"].dropna().unique().tolist())
        selected_year = st.selectbox("Select Financial Year", ["All"] + years)
        analysis = area_df.copy()
        if selected_year != "All":
            analysis = analysis[analysis["financial_year"] == selected_year]

        left, right = st.columns(2)
        with left:
            st.markdown("### AT&C Loss by Division")
            fig = px.bar(
                analysis.sort_values("atc_loss_pct", ascending=False),
                x="division", y="atc_loss_pct", color="risk_level",
                color_discrete_map={"High": "#f05267", "Medium": "#f4ad46", "Low": "#26c99a"}
            )
            st.plotly_chart(style_chart(fig), use_container_width=True)
        with right:
            st.markdown("### Collection Efficiency")
            fig = px.bar(
                analysis, x="division", y="collection_eff_pct",
                color="collection_eff_pct", color_continuous_scale="Teal"
            )
            st.plotly_chart(style_chart(fig), use_container_width=True)

        st.markdown("### Detailed Area Records")
        st.dataframe(analysis, use_container_width=True, hide_index=True)
        st.download_button(
            "⬇ Download Analysis CSV", analysis.to_csv(index=False).encode("utf-8"),
            file_name="area_analysis.csv", mime="text/csv"
        )
                        submit = st.form_submit_button("SAVE INSPECTION")
                        if submit:
                            matching = visible_report[
                                (visible_report["division"] == chosen_division) &
                                (visible_report["district"] == chosen_district)
                            ]
                            if matching.empty:
                                st.error("The selected area is not present in this analysis.")
                            else:
                                row = matching.iloc[0]
                                conn = get_connection()
                                conn.execute("""
                                    INSERT INTO inspections
                                    (analysis_id, discom, district, division, risk_level, remarks, status, created_at)
                                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                                """, (
                                    selected_analysis_id, row["discom"], chosen_district,
                                    chosen_division, row["risk_level"], remarks, status,
                                    datetime.now().isoformat(timespec="seconds")
                                ))
                                conn.commit()
                                conn.close()
                                st.success("Inspection record saved successfully.")

        st.markdown("---")
        st.markdown("### Saved Inspection History")
        conn = get_connection()
        history_rows = conn.execute("""
            SELECT analysis_id, discom, district, division, risk_level, remarks, status, created_at
            FROM inspections ORDER BY id DESC
        """).fetchall()
        conn.close()
        history = pd.DataFrame([dict(row) for row in history_rows])
        if not history.empty:
            if selected_discom != "All":
                history = history[history["discom"] == selected_discom]
            st.dataframe(history, use_container_width=True, hide_index=True)
            st.download_button(
                "⬇ Download Inspection History",
                history.to_csv(index=False).encode("utf-8"),
                file_name="inspection_history.csv",
                mime="text/csv"
            )
        else:
            st.caption("No field inspection records have been saved yet.")


# =========================================================
# 12. ABOUT
# =========================================================
elif page == "About":
    st.markdown("## About SmartInspection AI")
    st.markdown("""
    <div class="hero">
      <div class="eyebrow">OUR MISSION</div>
      <h1>Smarter Monitoring.<br>Better Accountability.</h1>
      <p>SmartInspection AI is a decision-support prototype designed to analyse electricity
      distribution indicators and help prioritise areas for further verification.</p>
    </div>
    """, unsafe_allow_html=True)
    st.markdown("### How the Platform Works")
    st.markdown("""
    1. An officer uploads a CSV containing one or multiple districts.
    2. The platform validates the uploaded records.
    3. The officer explicitly selects **Analyse Data**.
    4. The system calculates preliminary rule-based risk scores and data-quality flags.
    5. Inspection recommendations are generated from that analysis only.
    6. Field inspection records and analysis history are stored separately.
    """)
    st.markdown("### Technology Stack")
    st.markdown("- Python\n- Streamlit\n- Pandas\n- Plotly\n- SQLite (prototype database)")
    st.warning(
        "This prototype uses rule-based screening, not a trained machine-learning model. "
        "A risk score or data-quality flag does not prove electricity theft. "
        "Technical losses, meter/billing issues, timing differences and data errors require verification."
    )
    st.caption(
        "SQLite is suitable for this prototype and survives normal app reruns when the same server disk is retained. "
        "Streamlit Cloud local storage may be reset during some redeployments or restarts; a hosted database "
        "such as PostgreSQL is recommended before multi-user or production deployment."
    )

# =========================================================
# 13. FOOTER
# =========================================================
st.markdown("""
<div class="footer">
  ⚡ SMARTINSPECTION AI &nbsp; | &nbsp;
  ODISHA ELECTRICITY DISTRIBUTION &nbsp; | &nbsp; HACKATHON PROTOTYPE
  <br><br>Monitor • Analyse • Act
</div>
""", unsafe_allow_html=True)
