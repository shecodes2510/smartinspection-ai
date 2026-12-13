
import streamlit as st
import pandas as pd
import plotly.express as px
import sqlite3
import os
import uuid
import io
import hashlib
from datetime import datetime

# =====================================================
# 1. CONFIGURATION
# =====================================================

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

NUMERIC_COLUMNS = [
    "lt_consumers",
    "lt_input_mu_est",
    "lt_sold_mu",
    "lt_loss_pct",
    "collection_eff_pct",
    "atc_loss_pct"
]

# =====================================================
# 2. SESSION STATE
# =====================================================

if "active_page" not in st.session_state:
    st.session_state.active_page = "Home"

if "active_discom" not in st.session_state:
    st.session_state.active_discom = "All"

if "latest_batch_id" not in st.session_state:
    st.session_state.latest_batch_id = None

# Stores the fingerprint of the file that was successfully analysed.
if "latest_batch_file_signature" not in st.session_state:
    st.session_state.latest_batch_file_signature = None


def go_to_page(page):
    st.session_state.active_page = page


def select_discom(code):
    st.session_state.active_discom = code
    st.session_state.active_page = "Dashboard"


# =====================================================
# 3. DATABASE
# =====================================================

def get_connection():
    return sqlite3.connect(DB_PATH, check_same_thread=False)


def initialise_database():

    conn = get_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS upload_batches (
            batch_id TEXT PRIMARY KEY,
            file_name TEXT,
            record_count INTEGER,
            uploaded_at TEXT,
            status TEXT
        )
    """)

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
            uploaded_at TEXT,
            batch_id TEXT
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
            created_at TEXT,
            batch_id TEXT
        )
    """)

    # Migration for databases created by earlier app versions.
    for table, column, definition in [
        ("uploaded_records", "batch_id", "TEXT"),
        ("uploaded_records", "uploaded_at", "TEXT"),
        ("inspections", "batch_id", "TEXT")
    ]:

        existing = [
            row[1]
            for row in conn.execute(
                f"PRAGMA table_info({table})"
            ).fetchall()
        ]

        if column not in existing:
            conn.execute(
                f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
            )

    conn.commit()
    conn.close()


initialise_database()


# =====================================================
# 4. DATA PROCESSING
# =====================================================

def prepare_data(data):

    data = data.copy()

    data.columns = [
        str(c).strip().lower()
        for c in data.columns
    ]

    # Allow district column as an alternative to division.
    if "division" not in data.columns and "district" in data.columns:
        data = data.rename(columns={"district": "division"})

    for col in REQUIRED_COLUMNS:
        if col not in data.columns:
            data[col] = None

    if "data_check" not in data.columns:
        data["data_check"] = ""

    for col in NUMERIC_COLUMNS:
        data[col] = pd.to_numeric(
            data[col],
            errors="coerce"
        )

    data["discom"] = (
        data["discom"]
        .fillna("")
        .astype(str)
        .str.strip()
        .str.upper()
    )

    data["division"] = (
        data["division"]
        .fillna("Unknown")
        .astype(str)
        .str.strip()
    )

    data["financial_year"] = (
        data["financial_year"]
        .fillna("Not specified")
        .astype(str)
        .str.strip()
    )

    data["data_check"] = (
        data["data_check"]
        .fillna("")
        .astype(str)
    )

    return data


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

    if (
        pd.notna(supplied)
        and pd.notna(sold)
        and sold > supplied
    ):
        score += 15

    return min(score, 100)


def get_risk_level(score):

    if score >= 60:
        return "High"

    elif score >= 30:
        return "Medium"

    return "Low"


def add_analysis_columns(data):

    data = data.copy()

    if data.empty:

        data["risk_score"] = pd.Series(dtype="float")
        data["risk_level"] = pd.Series(dtype="object")
        data["data_quality_flag"] = pd.Series(dtype="object")

        return data

    data["risk_score"] = data.apply(
        calculate_risk,
        axis=1
    )

    data["risk_level"] = data["risk_score"].apply(
        get_risk_level
    )

    def check_quality(row):

        if pd.isna(row["lt_input_mu_est"]):
            return "Missing input data"

        if pd.isna(row["lt_sold_mu"]):
            return "Missing sold data"

        if row["lt_sold_mu"] > row["lt_input_mu_est"]:
            return "Sold exceeds input - verify"

        if (
            pd.notna(row["collection_eff_pct"])
            and row["collection_eff_pct"] > 100
        ):
            return "Collection efficiency above 100% - verify"

        if row["data_check"].strip():
            return row["data_check"]

        return "No basic check flagged"

    data["data_quality_flag"] = data.apply(
        check_quality,
        axis=1
    )

    return data


# =====================================================
# 5. LOAD DATA
# =====================================================

def load_dashboard_data():

    frames = []

    # Sample data is retained for demonstration pages only.
    if os.path.exists(DATA_PATH):

        try:
            base = pd.read_csv(DATA_PATH)
            frames.append(prepare_data(base))

        except Exception:
            pass

    # Uploaded records can also be used for dashboard analysis.
    conn = get_connection()

    try:

        uploaded = pd.read_sql_query(
            "SELECT * FROM uploaded_records",
            conn
        )

        if not uploaded.empty:
            frames.append(prepare_data(uploaded))

    except Exception:
        pass

    conn.close()

    if not frames:
        return add_analysis_columns(
            prepare_data(pd.DataFrame(columns=REQUIRED_COLUMNS))
        )

    combined = pd.concat(
        frames,
        ignore_index=True
    )

    return add_analysis_columns(combined)


def get_batches():

    conn = get_connection()

    batches = pd.read_sql_query(
        """
        SELECT *
        FROM upload_batches
        WHERE status = 'Analysed'
        ORDER BY uploaded_at DESC
        """,
        conn
    )

    conn.close()

    return batches


def get_batch_records(batch_id):

    conn = get_connection()

    records = pd.read_sql_query(
        """
        SELECT *
        FROM uploaded_records
        WHERE batch_id = ?
        """,
        conn,
        params=(batch_id,)
    )

    conn.close()

    if records.empty:
        return add_analysis_columns(
            prepare_data(pd.DataFrame(columns=REQUIRED_COLUMNS))
        )

    return add_analysis_columns(
        prepare_data(records)
    )


df = load_dashboard_data()


# =====================================================
# 6. DARK PREMIUM DESIGN
# =====================================================

st.markdown("""
<style>

.stApp {
    background:
        radial-gradient(circle at 85% 5%, #12335b 0%, transparent 30%),
        linear-gradient(135deg, #071321, #0b1b2e 60%, #081525);
    color: #e7f0ff;
}

header[data-testid="stHeader"] {
    background: transparent;
}

.block-container {
    padding-top: 1.4rem;
    padding-bottom: 3rem;
    max-width: 1450px;
}

h1, h2, h3, h4 {
    color: #f0f6ff !important;
}

p, label, span {
    color: #c3d2e5;
}

[data-testid="stMetric"] {
    background: linear-gradient(145deg, #142b45, #102238);
    border: 1px solid #244363;
    border-radius: 15px;
    padding: 19px;
    box-shadow: 0 8px 25px #00000035;
}

[data-testid="stMetricLabel"] {
    color: #9bb8d6 !important;
}

[data-testid="stMetricValue"] {
    color: #50d8ef !important;
}

[data-testid="stDataFrame"] {
    border: 1px solid #254361;
    border-radius: 12px;
}

.stButton > button {
    background: linear-gradient(100deg, #087fba, #16b7cb);
    color: white;
    border: 1px solid #2cabc9;
    border-radius: 9px;
    font-weight: 650;
    transition: all 0.25s ease;
}

.stButton > button:hover {
    background: linear-gradient(100deg, #12a4dc, #29d3d9);
    color: #061526;
    transform: translateY(-2px);
    box-shadow: 0 7px 22px #00bce955;
}

div[data-baseweb="select"] > div,
div[data-baseweb="input"] > div,
div[data-baseweb="textarea"] > div {
    background: #142b45;
    border-color: #31516f;
    color: white;
}

div[data-baseweb="select"] * {
    color: white;
}

.stTextArea textarea {
    background: #142b45;
    color: white;
}

.stFileUploader {
    background: #10243a;
    border: 1px dashed #2b719b;
    padding: 15px;
    border-radius: 12px;
}

hr {
    border-color: #25415d;
}

.hero {
    background:
        radial-gradient(circle at 80% 30%, #167bb0 0%, transparent 35%),
        linear-gradient(115deg, #07182b, #103a62 60%, #075b79);
    border: 1px solid #28749a;
    border-radius: 22px;
    padding: 48px 40px;
    margin: 20px 0 30px 0;
    box-shadow: 0 15px 45px #00000055;
    animation: slideUp 0.8s ease;
}

.hero h1 {
    font-size: clamp(32px, 5vw, 54px);
    line-height: 1.15;
    color: white !important;
}

.hero p {
    max-width: 700px;
    color: #d3e8fa;
    font-size: 17px;
    line-height: 1.7;
}

.eyebrow {
    color: #54e4ed;
    letter-spacing: 3px;
    font-weight: 700;
    font-size: 12px;
}

.section-heading {
    color: #f0f6ff;
    font-size: 25px;
    font-weight: 750;
    margin: 22px 0 8px 0;
}

.section-caption {
    color: #8ea8c4;
    margin-bottom: 18px;
}

.discom-card {
    background: linear-gradient(145deg, #142c46, #0c1d31);
    border: 1px solid #294967;
    border-radius: 16px;
    padding: 23px;
    min-height: 150px;
    margin-bottom: 12px;
    transition: all 0.3s ease;
    box-shadow: 0 8px 22px #00000035;
    animation: slideUp 0.65s ease both;
}

.discom-card:hover {
    transform: translateY(-7px);
    border-color: #35c7e5;
    box-shadow: 0 12px 32px #00a9d933;
}

.discom-card h3 {
    color: #ffffff !important;
    font-size: 24px;
    margin: 5px 0;
}

.discom-card p {
    color: #9bb8d6;
    margin-bottom: 0;
}

.card-label {
    color: #40d4e9;
    font-size: 11px;
    letter-spacing: 2px;
    font-weight: 750;
}

.feature-card {
    background: #112740;
    border: 1px solid #254461;
    border-radius: 14px;
    padding: 20px;
    min-height: 140px;
}

.feature-card h3 {
    color: #57d9ec !important;
}

.footer {
    border-top: 1px solid #25415d;
    margin-top: 45px;
    padding-top: 18px;
    text-align: center;
    color: #7994b1;
    font-size: 12px;
}

.priority-high {
    color: #ff6879;
    font-weight: 800;
}

.priority-medium {
    color: #ffc15e;
    font-weight: 800;
}

.priority-low {
    color: #42d6a4;
    font-weight: 800;
}

@keyframes slideUp {
    from {
        opacity: 0;
        transform: translateY(24px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

</style>
""", unsafe_allow_html=True)


# =====================================================
# 7. TOP NAVIGATION
# =====================================================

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

pages = [
    "Home",
    "Dashboard",
    "Area Analysis",
    "Upload Data",
    "Inspection Reports",
    "About"
]

nav_columns = st.columns(6)

for i, page_name in enumerate(pages):

    with nav_columns[i]:

        st.button(
            page_name,
            key=f"navigation_{page_name}",
            use_container_width=True,
            type=(
                "primary"
                if st.session_state.active_page == page_name
                else "secondary"
            ),
            on_click=go_to_page,
            args=(page_name,)
        )

st.markdown("---")


# =====================================================
# 8. DISCOM FILTER
# =====================================================

filter_col, status_col = st.columns([3, 2])

with filter_col:

    st.markdown(
        "<span style='color:#55d9e9;font-weight:700;'>"
        "⚡ SELECT DISTRIBUTION NETWORK</span>",
        unsafe_allow_html=True
    )

    discom_options = ["All"] + list(DISCOMS.keys())

    selected_discom = st.selectbox(
        "Distribution Company",
        discom_options,
        index=discom_options.index(
            st.session_state.active_discom
        ),
        key="discom_filter"
    )

    st.session_state.active_discom = selected_discom

with status_col:

    st.markdown(
        "<div style='text-align:right;padding-top:25px;"
        "color:#8ea8c4;font-size:13px;'>"
        "ODISHA • HACKATHON PROTOTYPE</div>",
        unsafe_allow_html=True
    )


if selected_discom == "All":
    filtered_df = df.copy()
else:
    filtered_df = df[
        df["discom"] == selected_discom
    ].copy()


page = st.session_state.active_page


# =====================================================
# 9. HOME PAGE
# =====================================================

if page == "Home":

    st.markdown("""
    <div class="hero">
        <div class="eyebrow">ODISHA ELECTRICITY DISTRIBUTION</div>
        <h1>Powering a Smarter<br>and More Transparent Odisha.</h1>
        <p>
        An intelligent electricity distribution monitoring platform
        designed to identify unusual patterns, assess potential loss
        risks and support smarter inspection planning.
        </p>
        <p style="color:#55dce9;font-weight:750;letter-spacing:2px;">
        MONITOR &nbsp; • &nbsp; ANALYSE &nbsp; • &nbsp; ACT
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown(
        '<div class="section-heading">Explore Distribution Networks</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="section-caption">'
        'Choose an electricity distribution company to explore its analytics.'
        '</div>',
        unsafe_allow_html=True
    )

    cards = [
        ("TPCODL", "CENTRAL ODISHA", "Central distribution network", "⚡"),
        ("TPNODL", "NORTH ODISHA", "Northern distribution network", "🔌"),
        ("TPWODL", "WESTERN ODISHA", "Western distribution network", "🏭"),
        ("TPSODL", "SOUTHERN ODISHA", "Southern distribution network", "🌐")
    ]

    for start in [0, 2]:

        cols = st.columns(2)

        for j in range(2):

            code, region, description, symbol = cards[start + j]

            with cols[j]:

                st.markdown(f"""
                <div class="discom-card">
                    <div class="card-label">{region}</div>
                    <h3>{symbol} {code}</h3>
                    <p>{description}</p>
                </div>
                """, unsafe_allow_html=True)

                st.button(
                    f"EXPLORE {code} →",
                    key=f"explore_{code}",
                    use_container_width=True,
                    on_click=select_discom,
                    args=(code,)
                )

    st.markdown("---")

    st.markdown(
        '<div class="section-heading">Intelligent Platform Capabilities</div>',
        unsafe_allow_html=True
    )

    f1, f2, f3 = st.columns(3)

    with f1:
        st.markdown("""
        <div class="feature-card">
            <h3>📊 Smart Analytics</h3>
            <p>Monitor electricity supply, billing and loss indicators.</p>
        </div>
        """, unsafe_allow_html=True)

    with f2:
        st.markdown("""
        <div class="feature-card">
            <h3>🔍 Risk Detection</h3>
            <p>Identify unusual patterns and rank areas for review.</p>
        </div>
        """, unsafe_allow_html=True)

    with f3:
        st.markdown("""
        <div class="feature-card">
            <h3>📋 Inspection Support</h3>
            <p>Generate inspection priorities from officer-uploaded data.</p>
        </div>
        """, unsafe_allow_html=True)

    st.info(
        "Inspection reports are generated only from analysed officer uploads. "
        "Sample demonstration data is not used for inspection reports."
    )


# =====================================================
# 10. DASHBOARD
# =====================================================

elif page == "Dashboard":

    st.markdown("## 📊 Smart Monitoring Dashboard")

    st.caption(f"Network: {selected_discom}")

    if filtered_df.empty:

        st.warning("No records are available for this selection.")

    else:

        supply = filtered_df["lt_input_mu_est"].sum()
        sold = filtered_df["lt_sold_mu"].sum()
        difference = supply - sold
        avg_loss = filtered_df["atc_loss_pct"].mean()

        high_risk = (
            filtered_df["risk_level"] == "High"
        ).sum()

        a, b, c, d = st.columns(4)

        a.metric("⚡ Total Input", f"{supply:,.2f} MU")
        b.metric("📦 Total Sold", f"{sold:,.2f} MU")
        c.metric("📉 Input - Sold", f"{difference:,.2f} MU")

        d.metric(
            "📊 Average AT&C Loss",
            f"{avg_loss:.2f}%" if pd.notna(avg_loss) else "N/A"
        )

        e, f, g = st.columns(3)

        e.metric("🏢 Divisions", filtered_df["division"].nunique())
        f.metric("🔴 High Risk Records", int(high_risk))
        g.metric("📁 Total Records", len(filtered_df))

        st.markdown("---")

        left, right = st.columns(2)

        with left:

            st.markdown("### Supply vs Billed Units")

            chart_data = filtered_df.groupby(
                "division",
                as_index=False
            )[["lt_input_mu_est", "lt_sold_mu"]].sum()

            chart_data = chart_data.melt(
                id_vars="division",
                var_name="Type",
                value_name="Units (MU)"
            )

            fig = px.bar(
                chart_data,
                x="division",
                y="Units (MU)",
                color="Type",
                barmode="group",
                color_discrete_sequence=[
                    "#17bce0",
                    "#31cda4"
                ]
            )

            fig.update_layout(
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                margin=dict(l=10, r=10, t=25, b=10)
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        with right:

            st.markdown("### Risk Distribution")

            risk_counts = (
                filtered_df["risk_level"]
                .value_counts()
                .reindex(
                    ["High", "Medium", "Low"],
                    fill_value=0
                )
                .rename_axis("Risk Level")
                .reset_index(name="Records")
            )

            fig = px.pie(
                risk_counts,
                names="Risk Level",
                values="Records",
                hole=0.6,
                color="Risk Level",
                color_discrete_map={
                    "High": "#f05267",
                    "Medium": "#f4ad46",
                    "Low": "#26c99a"
                }
            )

            fig.update_layout(
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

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


# =====================================================
# 11. AREA ANALYSIS
# =====================================================

elif page == "Area Analysis":

    st.markdown("## 🔎 Area-wise Electricity Analysis")

    if filtered_df.empty:

        st.warning("No records are available.")

    else:

        years = sorted(
            filtered_df["financial_year"].dropna().unique().tolist()
        )

        selected_year = st.selectbox(
            "Select Financial Year",
            ["All"] + years
        )

        analysis = filtered_df.copy()

        if selected_year != "All":
            analysis = analysis[
                analysis["financial_year"] == selected_year
            ]

        left, right = st.columns(2)

        with left:

            st.markdown("### AT&C Loss by Division")

            fig = px.bar(
                analysis.sort_values(
                    "atc_loss_pct",
                    ascending=False
                ),
                x="division",
                y="atc_loss_pct",
                color="risk_level",
                color_discrete_map={
                    "High": "#f05267",
                    "Medium": "#f4ad46",
                    "Low": "#26c99a"
                }
            )

            fig.update_layout(
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        with right:

            st.markdown("### Collection Efficiency")

            fig = px.bar(
                analysis,
                x="division",
                y="collection_eff_pct",
                color="collection_eff_pct",
                color_continuous_scale="Teal"
            )

            fig.update_layout(
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        st.markdown("### Detailed Division Records")

        st.dataframe(
            analysis,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "⬇ Download Analysis CSV",
            analysis.to_csv(index=False).encode("utf-8"),
            file_name="area_analysis.csv",
            mime="text/csv"
        )


# =====================================================
# 12. UPLOAD DATA
# =====================================================

elif page == "Upload Data":

    st.markdown("## 📤 Upload Electricity Data")

    st.write(
        "Upload electricity distribution records for one district, "
        "multiple districts or all districts."
    )

    st.info(
        "Required columns: financial_year, discom, division "
        "(or district), lt_consumers, lt_input_mu_est, lt_sold_mu, "
        "lt_loss_pct, collection_eff_pct and atc_loss_pct."
    )

    st.markdown("### Step 1: Select CSV File")

    uploaded_file = st.file_uploader(
        "Choose your CSV file",
        type=["csv"],
        key="officer_csv_upload"
    )

    # This variable is set only when a file is currently selected.
    current_file_signature = None

    if uploaded_file is not None:

        try:
            # Read the file bytes safely.
            file_bytes = uploaded_file.getvalue()

            # Create a unique fingerprint from the actual file contents.
            current_file_signature = hashlib.sha256(
                file_bytes
            ).hexdigest()

            # Robust CSV reading with encoding fallback.
            try:
                raw_upload_df = pd.read_csv(
                    io.BytesIO(file_bytes),
                    encoding="utf-8-sig"
                )

            except UnicodeDecodeError:
                raw_upload_df = pd.read_csv(
                    io.BytesIO(file_bytes),
                    encoding="cp1252"
                )

            # Preserve original column names before prepare_data().
            original_columns = [
                str(c).strip().lower()
                for c in raw_upload_df.columns
            ]

            if (
                "district" in original_columns
                and "division" not in original_columns
            ):
                original_columns.append("division")

            # Prepare the data.
            upload_df = prepare_data(raw_upload_df)

            missing = [
                col for col in REQUIRED_COLUMNS
                if col not in original_columns
            ]

            if missing:

                st.error(
                    "Missing required columns: "
                    + ", ".join(missing)
                )

            elif upload_df.empty:

                st.error("The CSV file contains no records.")

            else:

                st.markdown("### Step 2: Preview Uploaded Data")

                st.write(
                    f"**Total records found:** {len(upload_df)}"
                )

                st.write(
                    "**Districts / divisions found:** "
                    + str(upload_df["division"].nunique())
                )

                st.dataframe(
                    upload_df.head(10),
                    use_container_width=True
                )

                st.markdown("### Step 3: Validate and Analyse")

                st.caption(
                    "The system will validate the data, calculate "
                    "preliminary risk scores and generate inspection priorities."
                )

                if st.button(
                    "⚡ ANALYSE DATA & GENERATE PRIORITY",
                    type="primary",
                    use_container_width=True
                ):

                    invalid_discoms = upload_df[
                        ~upload_df["discom"].isin(DISCOMS.keys())
                    ]

                    invalid_numbers = upload_df[
                        NUMERIC_COLUMNS
                    ].isna().any(axis=1)

                    invalid_divisions = (
                        upload_df["division"].isna()
                        | upload_df["division"].astype(str).str.strip().eq("")
                        | upload_df["division"].astype(str).str.strip().eq("Unknown")
                    )

                    if not invalid_discoms.empty:

                        st.error(
                            "Invalid DISCOM names. Use TPCODL, "
                            "TPNODL, TPWODL or TPSODL."
                        )

                    elif invalid_numbers.any():

                        st.error(
                            "Some required numeric fields are missing "
                            "or invalid. Please correct your CSV."
                        )

                    elif invalid_divisions.any():

                        st.error(
                            "Some district/division names are missing. "
                            "Please correct your CSV."
                        )

                    elif upload_df.empty:

                        st.error("No records found.")

                    else:

                        batch_id = str(uuid.uuid4())
                        uploaded_at = datetime.now().isoformat()

                        upload_df["uploaded_at"] = uploaded_at
                        upload_df["batch_id"] = batch_id

                        upload_df["data_check"] = (
                            upload_df["data_check"].fillna("")
                        )

                        conn = get_connection()

                        try:

                            conn.execute(
                                """
                                INSERT INTO upload_batches
                                (batch_id, file_name, record_count,
                                 uploaded_at, status)
                                VALUES (?, ?, ?, ?, ?)
                                """,
                                (
                                    batch_id,
                                    uploaded_file.name,
                                    len(upload_df),
                                    uploaded_at,
                                    "Analysed"
                                )
                            )

                            save_columns = REQUIRED_COLUMNS + [
                                "data_check",
                                "uploaded_at",
                                "batch_id"
                            ]

                            upload_df[save_columns].to_sql(
                                "uploaded_records",
                                conn,
                                if_exists="append",
                                index=False
                            )

                            conn.commit()

                            # Save both the batch ID and the file fingerprint.
                            st.session_state.latest_batch_id = batch_id

                            st.session_state.latest_batch_file_signature = (
                                current_file_signature
                            )

                            st.success(
                                f"Successfully analysed {len(upload_df)} records!"
                            )

                        except Exception as error:

                            conn.rollback()

                            st.error(
                                f"Could not save the uploaded data: {error}"
                            )

                        finally:
                            conn.close()

        except Exception as error:

            st.error(
                f"Could not process the CSV file: {error}"
            )

    # -------------------------------------------------
    # SHOW PRIORITY ONLY FOR THE CURRENTLY ANALYSED FILE
    # -------------------------------------------------

    latest_id = st.session_state.latest_batch_id

    latest_signature = (
        st.session_state.latest_batch_file_signature
    )

    # Both conditions must match:
    # 1. A file is currently selected.
    # 2. That exact file was successfully analysed.
    show_latest_priority = (
        uploaded_file is not None
        and current_file_signature is not None
        and latest_id is not None
        and latest_signature == current_file_signature
    )

    if show_latest_priority:

        latest_records = get_batch_records(latest_id)

        if not latest_records.empty:

            st.markdown("---")

            st.markdown("## 🎯 Possible Inspection Priority")

            st.success(
                "Analysis completed. This priority list comes "
                "from the currently selected and analysed officer upload."
            )

            latest_records = latest_records.sort_values(
                "risk_score",
                ascending=False
            )

            high = (
                latest_records["risk_level"] == "High"
            ).sum()

            medium = (
                latest_records["risk_level"] == "Medium"
            ).sum()

            low = (
                latest_records["risk_level"] == "Low"
            ).sum()

            a, b, c = st.columns(3)

            a.metric("🔴 High Priority", int(high))
            b.metric("🟠 Medium Priority", int(medium))
            c.metric("🟢 Low Priority", int(low))

            st.markdown("### District-wise Priority Ranking")

            st.dataframe(
                latest_records[
                    [
                        "discom",
                        "division",
                        "atc_loss_pct",
                        "lt_loss_pct",
                        "collection_eff_pct",
                        "risk_score",
                        "risk_level",
                        "data_quality_flag"
                    ]
                ],
                use_container_width=True,
                hide_index=True
            )

            st.info(
                "These are preliminary inspection priorities based on "
                "uploaded indicators. They are not proof of electricity theft."
            )

            st.download_button(
                "⬇ Download Possible Inspection Priority",
                latest_records.to_csv(index=False).encode("utf-8"),
                file_name="possible_inspection_priority.csv",
                mime="text/csv"
            )

    elif uploaded_file is not None:

        st.info(
            "This file has not been analysed yet. "
            "Click 'Analyse Data & Generate Priority' to generate "
            "its inspection priority. Previous upload results are hidden."
        )


# =====================================================
# 13. INSPECTION REPORTS
# =====================================================

elif page == "Inspection Reports":

    st.markdown("## 📋 Inspection Management")

    st.write(
        "Inspection reports are generated only from officer-uploaded "
        "and analysed data."
    )

    batches = get_batches()

    if batches.empty:

        st.warning(
            "No inspection reports are available yet. "
            "Please upload a CSV file and click "
            "'Analyse Data & Generate Priority' first."
        )

        st.markdown("""
        <div class="feature-card">
            <h3>📤 Waiting for Officer Data</h3>
            <p>
                Once an officer uploads and analyses electricity data,
                the possible inspection priority and corresponding
                district reports will appear here.
            </p>
        </div>
        """, unsafe_allow_html=True)

    else:

        batch_options = batches["batch_id"].tolist()

        default_batch = st.session_state.latest_batch_id

        if default_batch not in batch_options:
            default_batch = batch_options[0]

        default_index = batch_options.index(default_batch)

        selected_batch = st.selectbox(
            "Select Uploaded Data Batch",
            batch_options,
            index=default_index,
            format_func=lambda x: (
                str(
                    batches.loc[
                        batches["batch_id"] == x,
                        "file_name"
                    ].iloc[0]
                )
                + " | "
                + str(
                    batches.loc[
                        batches["batch_id"] == x,
                        "uploaded_at"
                    ].iloc[0]
                )[:16]
            )
        )

        report_df = get_batch_records(selected_batch)

        if selected_discom != "All":

            report_df = report_df[
                report_df["discom"] == selected_discom
            ].copy()

        if report_df.empty:

            st.warning(
                "No uploaded records are available for the selected "
                "DISCOM in this batch."
            )

        else:

            report_df = report_df.sort_values(
                "risk_score",
                ascending=False
            )

            st.markdown("### Possible Inspection Priority")

            high = (
                report_df["risk_level"] == "High"
            ).sum()

            medium = (
                report_df["risk_level"] == "Medium"
            ).sum()

            low = (
                report_df["risk_level"] == "Low"
            ).sum()

            a, b, c, d = st.columns(4)

            a.metric("Total District Records", len(report_df))
            b.metric("🔴 High Priority", int(high))
            c.metric("🟠 Medium Priority", int(medium))
            d.metric("🟢 Low Priority", int(low))

            st.markdown("### District-wise Inspection Ranking")

            st.dataframe(
                report_df[
                    [
                        "discom",
                        "division",
                        "atc_loss_pct",
                        "lt_loss_pct",
                        "collection_eff_pct",
                        "risk_score",
                        "risk_level",
                        "data_quality_flag"
                    ]
                ],
                use_container_width=True,
                hide_index=True
            )

            st.download_button(
                "⬇ Download Inspection Priority Report",
                report_df.to_csv(index=False).encode("utf-8"),
                file_name="inspection_priority_report.csv",
                mime="text/csv"
            )

            st.markdown("---")

            st.markdown("### 📝 Record an Inspection")

            division_list = (
                report_df["division"]
                .dropna()
                .unique()
                .tolist()
            )

            with st.form("inspection_form"):

                division = st.selectbox(
                    "Select District / Division",
                    division_list
                )

                remarks = st.text_area(
                    "Inspection Remarks",
                    placeholder="Enter inspection observations..."
                )

                status = st.selectbox(
                    "Inspection Status",
                    [
                        "Pending",
                        "In Progress",
                        "Completed"
                    ]
                )

                submit = st.form_submit_button(
                    "SAVE INSPECTION"
                )

                if submit:

                    row = report_df[
                        report_df["division"] == division
                    ].iloc[0]

                    conn = get_connection()

                    conn.execute(
                        """
                        INSERT INTO inspections
                        (discom, division, risk_level, remarks,
                         status, created_at, batch_id)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            row["discom"],
                            division,
                            row["risk_level"],
                            remarks,
                            status,
                            datetime.now().isoformat(),
                            selected_batch
                        )
                    )

                    conn.commit()
                    conn.close()

                    st.success(
                        "Inspection record saved successfully!"
                    )

                    st.rerun()

            st.markdown("---")

            st.markdown("### Saved Inspection History")

            conn = get_connection()

            history = pd.read_sql_query(
                """
                SELECT *
                FROM inspections
                WHERE batch_id = ?
                ORDER BY id DESC
                """,
                conn,
                params=(selected_batch,)
            )

            conn.close()

            if selected_discom != "All" and not history.empty:

                history = history[
                    history["discom"] == selected_discom
                ]

            if history.empty:

                st.info(
                    "No field inspection records have been saved "
                    "for this uploaded batch yet."
                )

            else:

                st.dataframe(
                    history.drop(columns=["batch_id"], errors="ignore"),
                    use_container_width=True,
                    hide_index=True
                )

                st.download_button(
                    "⬇ Download Inspection History",
                    history.to_csv(index=False).encode("utf-8"),
                    file_name="inspection_history.csv",
                    mime="text/csv"
                )


# =====================================================
# 14. ABOUT
# =====================================================

elif page == "About":

    st.markdown("## About SmartInspection AI")

    st.markdown("""
    <div class="hero">
        <div class="eyebrow">OUR MISSION</div>
        <h1>Smarter Monitoring.<br>Better Accountability.</h1>
        <p>
        SmartInspection AI is a decision-support prototype
        designed to analyse electricity distribution indicators
        and help prioritise areas for further verification.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("### 🧠 How the Platform Works")

    st.markdown("""
    1. An officer uploads electricity distribution data.
    2. The system validates the uploaded records.
    3. A preliminary rule-based risk score is calculated.
    4. Districts are ranked according to possible inspection priority.
    5. Inspection reports are generated from the analysed upload.
    6. Field inspection records can be saved and reviewed.
    """)

    st.markdown("### 🛠 Technology Stack")

    st.markdown("""
    - Python
    - Streamlit
    - Pandas
    - Plotly
    - SQLite
    """)

    st.warning(
        "This prototype does not prove electricity theft. "
        "All flagged records require further technical and "
        "administrative verification."
    )


# =====================================================
# 15. FOOTER
# =====================================================

st.markdown("""
<div class="footer">
    ⚡ SMARTINSPECTION AI &nbsp; | &nbsp;
    ODISHA ELECTRICITY DISTRIBUTION &nbsp; | &nbsp;
    HACKATHON PROTOTYPE
    <br><br>
    Monitor • Analyse • Act
</div>
""", unsafe_allow_html=True)
