
import streamlit as st
import pandas as pd
import plotly.express as px
import sqlite3
import os
from datetime import datetime

# =========================================================
# 1. APP CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="SmartInspection AI | Odisha",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

DATA_PATH = "data/odisha_division_lt_2024-25.csv"
DB_PATH = "smartinspection.db"

DISCOMS = {
    "TPCODL": "Central Odisha",
    "TPNODL": "North Odisha",
    "TPWODL": "West Odisha",
    "TPSODL": "South Odisha"
}

# =========================================================
# 2. DATABASE
# =========================================================

def get_connection():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def initialise_database():
    conn = get_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS uploaded_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            financial_year TEXT,
            discom TEXT,
            division TEXT,
            lt_consumers REAL,
            lt_input_mu_est REAL,
            lt_sold_mu REAL,
            lt_loss_pct REAL,
            collection_eff_pct REAL,
            atc_loss_pct REAL,
            data_check TEXT,
            uploaded_at TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS inspections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            discom TEXT,
            division TEXT,
            risk_level TEXT,
            remarks TEXT,
            status TEXT,
            created_at TEXT
        )
    """)

    conn.commit()
    conn.close()

initialise_database()

# =========================================================
# 3. DATA HANDLING
# =========================================================

REQUIRED_COLUMNS = [
    "financial_year",
    "discom",
    "division",
    "lt_consumers",
    "lt_input_mu_est",
    "lt_sold_mu",
    "lt_loss_pct",
    "collection_eff_pct",
    "atc_loss_pct"
]

def prepare_data(df):
    df.columns = [str(c).strip().lower() for c in df.columns]

    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            if col == "financial_year":
                df[col] = "Not specified"
            elif col == "data_check":
                df[col] = ""
            else:
                df[col] = None

    numeric_columns = [
        "lt_consumers",
        "lt_input_mu_est",
        "lt_sold_mu",
        "lt_loss_pct",
        "collection_eff_pct",
        "atc_loss_pct"
    ]

    for col in numeric_columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df["discom"] = df["discom"].astype(str).str.strip().str.upper()
    df["division"] = df["division"].astype(str).str.strip()
    df["financial_year"] = df["financial_year"].astype(str)

    if "data_check" not in df.columns:
        df["data_check"] = ""

    df["data_check"] = df["data_check"].fillna("").astype(str)

    return df

def load_data():
    conn = get_connection()

    try:
        uploaded = pd.read_sql_query(
            "SELECT * FROM uploaded_records",
            conn
        )
    except Exception:
        uploaded = pd.DataFrame()

    conn.close()

    if not uploaded.empty:
        return prepare_data(uploaded)

    if os.path.exists(DATA_PATH):
        return prepare_data(pd.read_csv(DATA_PATH))

    return prepare_data(pd.DataFrame(columns=REQUIRED_COLUMNS))

df = load_data()

# =========================================================
# 4. RISK AND DATA QUALITY ANALYSIS
# =========================================================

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

    if pd.notna(supplied) and pd.notna(sold):
        if sold > supplied:
            score += 15

    return min(score, 100)

def risk_label(score):
    if score >= 60:
        return "High"
    elif score >= 30:
        return "Medium"
    return "Low"

if not df.empty:
    df["risk_score"] = df.apply(calculate_risk, axis=1)
    df["risk_level"] = df["risk_score"].apply(risk_label)

    df["data_quality_flag"] = df.apply(
        lambda r: (
            "Review required"
            if (
                pd.isna(r["lt_input_mu_est"])
                or pd.isna(r["lt_sold_mu"])
                or (
                    pd.notna(r["lt_input_mu_est"])
                    and pd.notna(r["lt_sold_mu"])
                    and r["lt_sold_mu"] > r["lt_input_mu_est"]
                )
                or (
                    pd.notna(r["collection_eff_pct"])
                    and r["collection_eff_pct"] > 100
                )
                or r["data_check"].strip() != ""
            )
            else "No basic check flagged"
        ),
        axis=1
    )

# =========================================================
# 5. PROFESSIONAL UI DESIGN
# =========================================================

st.markdown("""
<style>
.stApp {
    background: #f3f6fb;
}

[data-testid="stSidebar"] {
    background: #102b50;
}

[data-testid="stSidebar"] * {
    color: #ffffff !important;
}

.main-title {
    font-size: 34px;
    font-weight: 800;
    color: #102b50;
    margin-bottom: 0;
}

.sub-title {
    color: #60738c;
    font-size: 15px;
    margin-top: 4px;
}

.hero {
    background: linear-gradient(115deg, #102b50, #1762a5);
    padding: 36px;
    border-radius: 18px;
    color: white;
    margin: 18px 0 25px 0;
}

.hero h1 {
    color: white;
    font-size: 34px;
    margin-bottom: 8px;
}

.hero p {
    color: #e3efff;
    font-size: 16px;
}

.section-title {
    color: #102b50;
    font-size: 23px;
    font-weight: 750;
    margin: 20px 0 12px 0;
}

.discom-card {
    background: white;
    padding: 24px;
    border-radius: 15px;
    border: 1px solid #e0e8f2;
    box-shadow: 0 5px 18px rgba(16,43,80,0.06);
    min-height: 145px;
}

.discom-card h2 {
    color: #123b6b;
    margin-bottom: 5px;
}

.discom-card p {
    color: #64758b;
    margin-bottom: 0;
}

div[data-testid="stMetric"] {
    background: white;
    border: 1px solid #e3eaf3;
    padding: 17px;
    border-radius: 13px;
    box-shadow: 0 3px 12px rgba(16,43,80,0.04);
}

div[data-testid="stMetricLabel"] {
    color: #60738c;
}

div[data-testid="stMetricValue"] {
    color: #123b6b;
}

.stButton > button {
    background: #155ca5;
    color: white;
    border: none;
    border-radius: 9px;
    padding: 10px 18px;
    font-weight: 600;
}

.stButton > button:hover {
    background: #0d427d;
    color: white;
    border: none;
}

div[data-testid="stDataFrame"] {
    border-radius: 12px;
}

</style>
""", unsafe_allow_html=True)

# =========================================================
# 6. SESSION STATE
# =========================================================

if "selected_discom" not in st.session_state:
    st.session_state.selected_discom = "All"

if "selected_page" not in st.session_state:
    st.session_state.selected_page = "Home"

# =========================================================
# 7. SIDEBAR NAVIGATION
# =========================================================

with st.sidebar:
    st.markdown("## ⚡ SmartInspection AI")
    st.caption("Electricity Distribution Intelligence")
    st.divider()

    page = st.radio(
        "MAIN MENU",
        [
            "Home",
            "Dashboard",
            "Area Analysis",
            "Upload Data",
            "Inspection Reports",
            "About"
        ],
        key="selected_page"
    )

    st.divider()

    st.caption("SELECT DISCOM")

    selected_discom = st.selectbox(
        "Distribution Company",
        ["All"] + list(DISCOMS.keys()),
        key="selected_discom"
    )

    st.divider()
    st.caption("ODISHA | HACKATHON PROTOTYPE")

# =========================================================
# 8. FILTERED DATA
# =========================================================

if selected_discom == "All":
    filtered_df = df.copy()
else:
    filtered_df = df[df["discom"] == selected_discom].copy()

# =========================================================
# 9. HEADER
# =========================================================

st.markdown(
    '<div class="main-title">⚡ SmartInspection AI</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="sub-title">Intelligent Electricity Loss Detection & Risk Assessment System</div>',
    unsafe_allow_html=True
)

st.divider()

# =========================================================
# 10. HOME PAGE
# =========================================================

if page == "Home":

    st.markdown("""
    <div class="hero">
        <h1>Monitor. Analyse. Act.</h1>
        <p>
        An intelligent platform to identify unusual electricity
        distribution patterns, assess potential loss risks and
        support inspection prioritisation across Odisha.
        </p>
        <p><b>ODISHA ELECTRICITY DISTRIBUTION | HACKATHON PROTOTYPE</b></p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown(
        '<div class="section-title">Select Your Distribution Company</div>',
        unsafe_allow_html=True
    )

    col1, col2 = st.columns(2)

    card_data = [
        ("TPCODL", "CENTRAL ODISHA", "Central distribution network", "⚡"),
        ("TPNODL", "NORTH ODISHA", "Northern distribution network", "🔌"),
        ("TPWODL", "WEST ODISHA", "Western distribution network", "🏭"),
        ("TPSODL", "SOUTH ODISHA", "Southern distribution network", "🌐")
    ]

    for i, item in enumerate(card_data):
        code, region, description, symbol = item
        target_col = col1 if i % 2 == 0 else col2

        with target_col:
            st.markdown(f"""
            <div class="discom-card">
                <h2>{symbol} {code}</h2>
                <b style="color:#2875bd;">{region}</b>
                <p>{description}</p>
            </div>
            """, unsafe_allow_html=True)

            if st.button(
                f"Explore {code} →",
                key=f"home_{code}",
                use_container_width=True
            ):
                st.session_state.selected_discom = code
                st.session_state.selected_page = "Dashboard"
                st.rerun()

            st.write("")

    st.divider()

    st.markdown(
        '<div class="section-title">Platform Capabilities</div>',
        unsafe_allow_html=True
    )

    a, b, c = st.columns(3)

    with a:
        st.markdown("### 📊 Smart Analytics")
        st.caption("Monitor supply, billing and distribution-loss indicators.")

    with b:
        st.markdown("### 🔍 Risk Detection")
        st.caption("Identify unusual patterns and prioritise areas for review.")

    with c:
        st.markdown("### 📋 Inspection Support")
        st.caption("Record inspection activity and generate review reports.")

    st.info(
        "This is a decision-support prototype. A high-risk score indicates "
        "an area for verification, not confirmed electricity theft."
    )

# =========================================================
# 11. DASHBOARD
# =========================================================

elif page == "Dashboard":

    st.markdown("## 📊 Smart Monitoring Dashboard")

    st.caption(
        f"Selected distribution company: {selected_discom}"
    )

    if filtered_df.empty:
        st.warning("No records are available for this selection.")
    else:
        total_supply = filtered_df["lt_input_mu_est"].sum()
        total_billed = filtered_df["lt_sold_mu"].sum()
        difference = total_supply - total_billed

        avg_loss = filtered_df["atc_loss_pct"].mean()
        high_risk = (filtered_df["risk_level"] == "High").sum()

        m1, m2, m3, m4 = st.columns(4)

        m1.metric("Total Input", f"{total_supply:,.2f} MU")
        m2.metric("Total Sold", f"{total_billed:,.2f} MU")
        m3.metric("Input - Sold", f"{difference:,.2f} MU")
        m4.metric(
            "Average AT&C Loss",
            f"{avg_loss:.2f}%" if pd.notna(avg_loss) else "N/A"
        )

        st.write("")

        m5, m6, m7 = st.columns(3)

        m5.metric("Divisions Analysed", filtered_df["division"].nunique())
        m6.metric("High-Risk Divisions", int(high_risk))
        m7.metric("Records Available", len(filtered_df))

        st.divider()

        left, right = st.columns(2)

        with left:
            st.markdown("### Supply vs Sold Units")

            chart_df = filtered_df.groupby("division", as_index=False)[
                ["lt_input_mu_est", "lt_sold_mu"]
            ].sum()

            chart_df = chart_df.melt(
                id_vars="division",
                var_name="Category",
                value_name="Units (MU)"
            )

            fig = px.bar(
                chart_df,
                x="division",
                y="Units (MU)",
                color="Category",
                barmode="group",
                color_discrete_sequence=["#1762a5", "#27a78b"]
            )

            fig.update_layout(
                plot_bgcolor="white",
                paper_bgcolor="white",
                xaxis_title="Division",
                yaxis_title="Units (MU)",
                legend_title=""
            )

            st.plotly_chart(fig, use_container_width=True)

        with right:
            st.markdown("### Risk Distribution")

            risk_counts = (
                filtered_df["risk_level"]
                .value_counts()
                .reindex(["High", "Medium", "Low"], fill_value=0)
                .reset_index()
            )

            risk_counts.columns = ["Risk Level", "Divisions"]

            fig = px.pie(
                risk_counts,
                names="Risk Level",
                values="Divisions",
                hole=0.55,
                color="Risk Level",
                color_discrete_map={
                    "High": "#dc5555",
                    "Medium": "#f0a43c",
                    "Low": "#27a78b"
                }
            )

            st.plotly_chart(fig, use_container_width=True)

        st.markdown("### Division Risk Ranking")

        ranking = filtered_df.sort_values(
            "risk_score",
            ascending=False
        )

        st.dataframe(
            ranking[
                [
                    "discom",
                    "division",
                    "atc_loss_pct",
                    "risk_score",
                    "risk_level",
                    "data_quality_flag"
                ]
            ],
            use_container_width=True,
            hide_index=True
        )

# =========================================================
# 12. AREA ANALYSIS
# =========================================================

elif page == "Area Analysis":

    st.markdown("## 🔎 Area-wise Electricity Analysis")

    if filtered_df.empty:
        st.warning("No data available for this DISCOM.")
    else:
        st.markdown("### Filter Analysis")

        years = sorted(
            filtered_df["financial_year"].dropna().unique().tolist()
        )

        selected_year = st.selectbox(
            "Financial Year",
            ["All"] + years
        )

        analysis_df = filtered_df.copy()

        if selected_year != "All":
            analysis_df = analysis_df[
                analysis_df["financial_year"] == selected_year
            ]

        st.markdown("### AT&C Loss by Division")

        fig = px.bar(
            analysis_df.sort_values("atc_loss_pct", ascending=False),
            x="division",
            y="atc_loss_pct",
            color="risk_level",
            color_discrete_map={
                "High": "#dc5555",
                "Medium": "#f0a43c",
                "Low": "#27a78b"
            },
            labels={
                "division": "Division",
                "atc_loss_pct": "AT&C Loss (%)"
            }
        )

        fig.update_layout(
            plot_bgcolor="white",
            paper_bgcolor="white"
        )

        st.plotly_chart(fig, use_container_width=True)

        st.markdown("### Collection Efficiency")

        fig2 = px.bar(
            analysis_df,
            x="division",
            y="collection_eff_pct",
            color="collection_eff_pct",
            color_continuous_scale="Blues"
        )

        st.plotly_chart(fig2, use_container_width=True)

        st.markdown("### Detailed Area Records")

        st.dataframe(
            analysis_df,
            use_container_width=True,
            hide_index=True
        )

# =========================================================
# 13. UPLOAD DATA
# =========================================================

elif page == "Upload Data":

    st.markdown("## 📤 Upload Electricity Data")

    st.write(
        "Upload a CSV containing electricity distribution records. "
        "The uploaded records will be stored in the application database."
    )

    st.info(
        "Expected columns: financial_year, discom, division, "
        "lt_consumers, lt_input_mu_est, lt_sold_mu, lt_loss_pct, "
        "collection_eff_pct, atc_loss_pct"
    )

    uploaded_file = st.file_uploader(
        "Choose CSV file",
        type=["csv"]
    )

    if uploaded_file is not None:

        try:
            uploaded_df = pd.read_csv(uploaded_file)
            uploaded_df = prepare_data(uploaded_df)

            st.markdown("### Preview Uploaded Data")

            st.dataframe(
                uploaded_df.head(10),
                use_container_width=True
            )

            if st.button("Validate and Save Data", type="primary"):

                missing_values = uploaded_df[REQUIRED_COLUMNS].isna().sum()
                invalid_discoms = uploaded_df[
                    ~uploaded_df["discom"].isin(DISCOMS.keys())
                ]

                if uploaded_df.empty:
                    st.error("The uploaded CSV has no records.")

                elif len(invalid_discoms) > 0:
                    st.error(
                        "Some DISCOM names are not recognised. "
                        "Use TPCODL, TPNODL, TPWODL or TPSODL."
                    )

                elif missing_values.drop(
                    labels=["financial_year"],
                    errors="ignore"
                ).sum() > 0:
                    st.error(
                        "Some required fields contain missing or invalid "
                        "values. Please correct the CSV and upload again."
                    )

                else:
                    uploaded_df["uploaded_at"] = datetime.now().isoformat()

                    conn = get_connection()

                    uploaded_df[
                        REQUIRED_COLUMNS + ["uploaded_at"]
                    ].to_sql(
                        "uploaded_records",
                        conn,
                        if_exists="append",
                        index=False
                    )

                    conn.commit()
                    conn.close()

                    st.success(
                        f"{len(uploaded_df)} records saved to the database."
                    )

                    st.cache_data.clear()

        except Exception as e:
            st.error(f"Unable to read this CSV: {e}")

# =========================================================
# 14. INSPECTION REPORTS
# =========================================================

elif page == "Inspection Reports":

    st.markdown("## 📋 Inspection Reports")

    if filtered_df.empty:
        st.warning("No area records available.")
    else:
        st.markdown("### Areas Recommended for Review")

        report_df = filtered_df.sort_values(
            "risk_score",
            ascending=False
        )

        st.dataframe(
            report_df[
                [
                    "discom",
                    "division",
                    "atc_loss_pct",
                    "collection_eff_pct",
                    "risk_score",
                    "risk_level",
                    "data_quality_flag"
                ]
            ],
            use_container_width=True,
            hide_index=True
        )

        st.divider()

        st.markdown("### Record an Inspection")

        division_options = report_df["division"].dropna().unique().tolist()

        with st.form("inspection_form"):
            selected_division = st.selectbox(
                "Select Division",
                division_options
            )

            remarks = st.text_area(
                "Inspection Remarks",
                placeholder="Enter observations or verification notes..."
            )

            status = st.selectbox(
                "Inspection Status",
                ["Pending", "In Progress", "Completed"]
            )

            submit = st.form_submit_button("Save Inspection Record")

            if submit:
                selected_row = report_df[
                    report_df["division"] == selected_division
                ].iloc[0]

                conn = get_connection()

                conn.execute(
                    """
                    INSERT INTO inspections
                    (discom, division, risk_level, remarks, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        selected_row["discom"],
                        selected_division,
                        selected_row["risk_level"],
                        remarks,
                        status,
                        datetime.now().isoformat()
                    )
                )

                conn.commit()
                conn.close()

                st.success("Inspection record saved successfully.")

        st.divider()

        st.markdown("### Saved Inspection History")

        conn = get_connection()

        history = pd.read_sql_query(
            "SELECT * FROM inspections ORDER BY id DESC",
            conn
        )

        conn.close()

        if history.empty:
            st.info("No inspection records have been saved yet.")
        else:
            st.dataframe(
                history,
                use_container_width=True,
                hide_index=True
            )

            st.download_button(
                "Download Inspection History",
                history.to_csv(index=False).encode("utf-8"),
                file_name="inspection_history.csv",
                mime="text/csv"
            )

# =========================================================
# 15. ABOUT
# =========================================================

elif page == "About":

    st.markdown("## About SmartInspection AI")

    st.markdown("""
    **SmartInspection AI** is an electricity distribution
    monitoring and risk-assessment prototype designed for Odisha.

    ### Problem Addressed
    Identifying unusual electricity distribution patterns manually
    can be difficult and time-consuming.

    ### Our Approach
    - Analyse electricity input and billed units.
    - Identify unusual distribution and collection indicators.
    - Calculate an initial risk-priority score.
    - Highlight records that need data-quality verification.
    - Support inspection planning through saved records.

    ### Technology Stack
    - Python
    - Streamlit
    - Pandas
    - Plotly
    - SQLite Database

    ### Important Note
    The risk score is a preliminary screening indicator, not proof
    of electricity theft or misconduct. Technical losses, billing
    adjustments, data definitions and measurement errors must be
    verified before any official action.
    """)

    st.divider()

    st.caption(
        "SmartInspection AI | Odisha | Hackathon Prototype"
    )
