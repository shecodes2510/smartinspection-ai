
import streamlit as st
import pandas as pd
import plotly.express as px
import sqlite3
import os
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

# =====================================================
# 4. DATA PROCESSING
# =====================================================

def prepare_data(data):

    data = data.copy()
    data.columns = [str(c).strip().lower() for c in data.columns]

    for col in REQUIRED_COLUMNS:
        if col not in data.columns:
            data[col] = None

    if "data_check" not in data.columns:
        data["data_check"] = ""

    for col in NUMERIC_COLUMNS:
        data[col] = pd.to_numeric(data[col], errors="coerce")

    data["discom"] = (
        data["discom"].fillna("").astype(str).str.strip().str.upper()
    )

    data["division"] = (
        data["division"].fillna("Unknown").astype(str).str.strip()
    )

    data["financial_year"] = (
        data["financial_year"].fillna("Not specified").astype(str)
    )

    data["data_check"] = data["data_check"].fillna("").astype(str)

    return data


def load_data():

    frames = []

    if os.path.exists(DATA_PATH):
        try:
            base = pd.read_csv(DATA_PATH)
            frames.append(prepare_data(base))
        except Exception:
            pass

    conn = get_connection()

    try:
        uploaded = pd.read_sql_query(
            "SELECT * FROM uploaded_records", conn
        )

        if not uploaded.empty:
            frames.append(prepare_data(uploaded))

    except Exception:
        pass

    conn.close()

    if not frames:
        return prepare_data(pd.DataFrame(columns=REQUIRED_COLUMNS))

    return pd.concat(frames, ignore_index=True)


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


df = load_data()

if not df.empty:

    df["risk_score"] = df.apply(calculate_risk, axis=1)
    df["risk_level"] = df["risk_score"].apply(get_risk_level)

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

    df["data_quality_flag"] = df.apply(check_quality, axis=1)

# =====================================================
# 5. DARK PREMIUM DESIGN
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

[data-testid="stMetricDelta"] {
    color: #42d6a4 !important;
}

div[data-testid="stDataFrame"] {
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
    transform: translateY(-3px);
    box-shadow: 0 7px 22px #00bce955;
    border: 1px solid #5eeaff;
}

.stButton > button:focus {
    color: white;
    border-color: #5eeaff;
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
    position: relative;
    overflow: hidden;
    background:
        radial-gradient(circle at 80% 30%, #167bb0 0%, transparent 35%),
        linear-gradient(115deg, #07182b, #103a62 60%, #075b79);
    border: 1px solid #28749a;
    border-radius: 22px;
    padding: 52px 42px;
    margin: 20px 0 30px 0;
    box-shadow: 0 15px 45px #00000055;
    animation: slideUp 0.8s ease;
}

.hero:after {
    content: "⚡";
    position: absolute;
    right: 8%;
    top: 5%;
    font-size: 150px;
    opacity: 0.12;
    animation: float 4s ease-in-out infinite;
}

.hero h1 {
    font-size: clamp(32px, 5vw, 54px);
    line-height: 1.15;
    color: white !important;
    margin-bottom: 12px;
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

@keyframes float {
    0%, 100% {
        transform: translateY(0);
    }
    50% {
        transform: translateY(-15px);
    }
}

@keyframes fadeIn {
    from {opacity: 0;}
    to {opacity: 1;}
}

</style>
""", unsafe_allow_html=True)

# =====================================================
# 6. TOP NAVIGATION BAR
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
# 7. DISCOM FILTER
# =====================================================

filter_col, status_col = st.columns([3, 2])

with filter_col:

    st.markdown(
        "<span style='color:#55d9e9;font-weight:700;'>"
        "⚡ SELECT DISTRIBUTION NETWORK</span>",
        unsafe_allow_html=True
    )

    selected_discom = st.selectbox(
        "Distribution Company",
        ["All"] + list(DISCOMS.keys()),
        index=(
            ["All"] + list(DISCOMS.keys())
        ).index(st.session_state.active_discom),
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
    filtered_df = df[df["discom"] == selected_discom].copy()

page = st.session_state.active_page

# =====================================================
# 8. HOME PAGE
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
                    f"EXPLORE {code}  →",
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
            <p>Record field inspections and generate review reports.</p>
        </div>
        """, unsafe_allow_html=True)

    st.info(
        "Risk scores are preliminary screening indicators. "
        "They do not establish confirmed electricity theft."
    )

# =====================================================
# 9. DASHBOARD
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

        high_risk = (filtered_df["risk_level"] == "High").sum()

        a, b, c, d = st.columns(4)

        a.metric("⚡ Total Input", f"{supply:,.2f} MU")
        b.metric("📦 Total Sold", f"{sold:,.2f} MU")
        c.metric("📉 Input - Sold", f"{difference:,.2f} MU")
        d.metric(
            "📊 Average AT&C Loss",
            f"{avg_loss:.2f}%" if pd.notna(avg_loss) else "N/A"
        )

        st.write("")

        e, f, g = st.columns(3)

        e.metric("🏢 Divisions", filtered_df["division"].nunique())
        f.metric("🔴 High Risk", int(high_risk))
        g.metric("📁 Total Records", len(filtered_df))

        st.markdown("---")

        left, right = st.columns(2)

        with left:

            st.markdown("### Supply vs Billed Units")

            chart_data = filtered_df.groupby(
                "division", as_index=False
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
                color_discrete_sequence=["#17bce0", "#31cda4"]
            )

            fig.update_layout(
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                margin=dict(l=10, r=10, t=25, b=10)
            )

            st.plotly_chart(fig, use_container_width=True)

        with right:

            st.markdown("### Risk Distribution")

            risk_counts = (
                filtered_df["risk_level"]
                .value_counts()
                .reindex(["High", "Medium", "Low"], fill_value=0)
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

            st.plotly_chart(fig, use_container_width=True)

        st.markdown("### 🏆 Division Risk Ranking")

        ranking = filtered_df.sort_values(
            "risk_score", ascending=False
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
# 10. AREA ANALYSIS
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
                analysis.sort_values("atc_loss_pct", ascending=False),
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

            st.plotly_chart(fig, use_container_width=True)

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

            st.plotly_chart(fig, use_container_width=True)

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
# 11. UPLOAD DATA
# =====================================================

elif page == "Upload Data":

    st.markdown("## 📤 Upload Electricity Data")

    st.write(
        "Upload a CSV file containing electricity distribution records."
    )

    st.info(
        "Required columns: financial_year, discom, division, "
        "lt_consumers, lt_input_mu_est, lt_sold_mu, lt_loss_pct, "
        "collection_eff_pct, atc_loss_pct"
    )

    uploaded_file = st.file_uploader(
        "Choose your CSV file",
        type=["csv"]
    )

    if uploaded_file is not None:

        try:

            upload_df = pd.read_csv(uploaded_file)

            upload_df.columns = [
                str(c).strip().lower() for c in upload_df.columns
            ]

            missing = [
                col for col in REQUIRED_COLUMNS
                if col not in upload_df.columns
            ]

            if missing:

                st.error(
                    "Missing required columns: " + ", ".join(missing)
                )

            else:

                upload_df = prepare_data(upload_df)

                st.markdown("### Data Preview")

                st.dataframe(
                    upload_df.head(10),
                    use_container_width=True
                )

                if st.button("VALIDATE AND SAVE DATA", type="primary"):

                    invalid_discoms = upload_df[
                        ~upload_df["discom"].isin(DISCOMS.keys())
                    ]

                    invalid_numbers = upload_df[
                        NUMERIC_COLUMNS
                    ].isna().any(axis=1)

                    if upload_df.empty:

                        st.error("The CSV contains no records.")

                    elif len(invalid_discoms) > 0:

                        st.error(
                            "Invalid DISCOM names. Use TPCODL, "
                            "TPNODL, TPWODL or TPSODL."
                        )

                    elif invalid_numbers.any():

                        st.error(
                            "Some required numeric fields are missing "
                            "or invalid. Please correct your CSV."
                        )

                    else:

                        upload_df["uploaded_at"] = datetime.now().isoformat()

                        save_columns = REQUIRED_COLUMNS + [
                            "data_check",
                            "uploaded_at"
                        ]

                        conn = get_connection()

                        upload_df[save_columns].to_sql(
                            "uploaded_records",
                            conn,
                            if_exists="append",
                            index=False
                        )

                        conn.commit()
                        conn.close()

                        st.success(
                            f"Successfully saved {len(upload_df)} records!"
                        )

                        st.cache_data.clear()

        except Exception as error:

            st.error(f"Could not process the CSV: {error}")

# =====================================================
# 12. INSPECTION REPORTS
# =====================================================

elif page == "Inspection Reports":

    st.markdown("## 📋 Inspection Management")

    if filtered_df.empty:

        st.warning("No division data available.")

    else:

        st.markdown("### Areas Prioritised for Verification")

        report_df = filtered_df.sort_values(
            "risk_score", ascending=False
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

        st.markdown("---")
        st.markdown("### 📝 Record an Inspection")

        division_list = report_df["division"].dropna().unique().tolist()

        with st.form("inspection_form"):

            division = st.selectbox(
                "Select Division",
                division_list
            )

            remarks = st.text_area(
                "Inspection Remarks",
                placeholder="Enter inspection observations..."
            )

            status = st.selectbox(
                "Inspection Status",
                ["Pending", "In Progress", "Completed"]
            )

            submit = st.form_submit_button("SAVE INSPECTION")

            if submit:

                row = report_df[
                    report_df["division"] == division
                ].iloc[0]

                conn = get_connection()

                conn.execute(
                    """
                    INSERT INTO inspections
                    (discom, division, risk_level, remarks, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        row["discom"],
                        division,
                        row["risk_level"],
                        remarks,
                        status,
                        datetime.now().isoformat()
                    )
                )

                conn.commit()
                conn.close()

                st.success("Inspection record saved successfully!")

        st.markdown("---")
        st.markdown("### Saved Inspection History")

        conn = get_connection()

        history = pd.read_sql_query(
            "SELECT * FROM inspections ORDER BY id DESC",
            conn
        )

        conn.close()

        if selected_discom != "All" and not history.empty:

            history = history[
                history["discom"] == selected_discom
            ]

        if history.empty:

            st.info("No saved inspection records yet.")

        else:

            st.dataframe(
                history,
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
# 13. ABOUT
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
    1. Electricity distribution data is loaded or uploaded.
    2. The system checks records for unusual patterns.
    3. A preliminary rule-based risk score is calculated.
    4. Areas are ranked for verification.
    5. Inspection records can be saved and reviewed.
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
# 14. FOOTER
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
