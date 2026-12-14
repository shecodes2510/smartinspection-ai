
import streamlit as st
import pandas as pd
import plotly.express as px
import sqlite3
import os
import uuid
import io
import hashlib
from datetime import datetime
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer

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
    "financial_year", "discom", "division",
    "lt_consumers", "lt_input_mu_est", "lt_sold_mu",
    "lt_loss_pct", "collection_eff_pct", "atc_loss_pct"
]

NUMERIC_COLUMNS = [
    "lt_consumers", "lt_input_mu_est", "lt_sold_mu",
    "lt_loss_pct", "collection_eff_pct", "atc_loss_pct"
]

ML_FEATURES = [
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

    if "division" not in data.columns and "district" in data.columns:
        data = data.rename(columns={"district": "division"})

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
        data["financial_year"]
        .fillna("Not specified").astype(str).str.strip()
    )

    data["data_check"] = (
        data["data_check"].fillna("").astype(str)
    )

    return data


# =====================================================
# 5. RULE-BASED INSPECTION RISK
# =====================================================

def calculate_risk(row):
    score = 0

    loss = row.get("atc_loss_pct")
    lt_loss = row.get("lt_loss_pct")
    collection = row.get("collection_eff_pct")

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

    return min(score, 100)


def get_risk_level(score):
    if score >= 60:
        return "High"
    elif score >= 30:
        return "Medium"
    return "Low"


# =====================================================
# 6. DATA QUALITY CHECKING
# =====================================================

def check_quality(row):
    flags = []

    supplied = row.get("lt_input_mu_est")
    sold = row.get("lt_sold_mu")
    collection = row.get("collection_eff_pct")

    if pd.isna(supplied):
        flags.append("Missing input data")

    if pd.isna(sold):
        flags.append("Missing sold data")

    if pd.notna(supplied) and pd.notna(sold) and sold > supplied:
        flags.append("Sold exceeds input - verify")

    if pd.notna(collection) and collection > 100:
        flags.append("Collection efficiency above 100% - verify")

    existing_flag = str(row.get("data_check", "")).strip()

    if existing_flag:
        flags.append(existing_flag)

    if flags:
        return " | ".join(dict.fromkeys(flags))

    return "No basic check flagged"


# =====================================================
# 7. ISOLATION FOREST ML ANOMALY DETECTION
# =====================================================

def add_ml_anomaly_detection(data):
    data = data.copy()

    data["ml_status"] = "Insufficient data"
    data["ml_anomaly_score"] = None
    data["ml_explanation"] = "Not enough records for ML analysis."

    # Isolation Forest needs multiple records for comparison.
    if len(data) < 5:
        return data

    features = data[ML_FEATURES].copy()

    # Remove columns that contain no usable values.
    usable_columns = [
        col for col in ML_FEATURES
        if features[col].notna().any()
    ]

    if not usable_columns:
        return data

    features = features[usable_columns]

    # Fill missing values using median values.
    imputer = SimpleImputer(strategy="median")

    try:
        X = imputer.fit_transform(features)

        # Avoid training on identical records.
        if pd.DataFrame(X).drop_duplicates().shape[0] < 2:
            return data

        model = IsolationForest(
            n_estimators=200,
            contamination="auto",
            random_state=42
        )

        predictions = model.fit_predict(X)
        scores = model.decision_function(X)

        data["ml_status"] = [
            "Anomaly" if prediction == -1 else "Normal"
            for prediction in predictions
        ]

        data["ml_anomaly_score"] = scores

        # Build supporting explanations by comparing each record
        # with the other records in this uploaded batch.
        medians = features.median()
        q1 = features.quantile(0.25)
        q3 = features.quantile(0.75)
        spreads = q3 - q1
        standard_deviations = features.std()

        feature_labels = {
            "lt_consumers": "LT consumers",
            "lt_input_mu_est": "LT input units",
            "lt_sold_mu": "LT sold units",
            "lt_loss_pct": "LT loss",
            "collection_eff_pct": "Collection efficiency",
            "atc_loss_pct": "AT&C loss"
        }

        explanations = []

        for position, (_, row) in enumerate(features.iterrows()):
            if predictions[position] != -1:
                explanations.append(
                    "No unusual pattern detected by the model."
                )
                continue

            differences = []

            for col in usable_columns:
                value = row[col]
                median = medians[col]

                if pd.isna(value) or pd.isna(median):
                    continue

                scale = spreads[col]

                if pd.isna(scale) or scale == 0:
                    scale = standard_deviations[col]

                if pd.isna(scale) or scale == 0:
                    continue

                deviation = abs(value - median) / scale

                if deviation >= 1:
                    direction = "higher" if value > median else "lower"
                    differences.append((
                        deviation,
                        f"{feature_labels[col]} is unusually {direction} "
                        f"({value:.2f}; upload median {median:.2f})"
                    ))

            differences.sort(key=lambda item: item[0], reverse=True)

            if differences:
                explanation = "; ".join(
                    item[1] for item in differences[:2]
                )
                explanations.append(
                    "Notable differences: " + explanation + "."
                )
            else:
                explanations.append(
                    "An unusual combination of indicators was detected. "
                    "No single indicator explains the anomaly."
                )

        data["ml_explanation"] = explanations

    except Exception:
        data["ml_status"] = "ML unavailable"
        data["ml_explanation"] = (
            "ML analysis could not be completed."
        )

    return data


# =====================================================
# 8. ADD ANALYSIS COLUMNS
# =====================================================

def add_analysis_columns(data):
    data = data.copy()

    if data.empty:
        data["risk_score"] = pd.Series(dtype="float")
        data["risk_level"] = pd.Series(dtype="object")
        data["data_quality_flag"] = pd.Series(dtype="object")
        return data

    data["risk_score"] = data.apply(calculate_risk, axis=1)

    data["risk_level"] = data["risk_score"].apply(get_risk_level)

    data["data_quality_flag"] = data.apply(check_quality, axis=1)

    return data


def analyse_batch(data):
    data = add_analysis_columns(data)
    data = add_ml_anomaly_detection(data)
    return data


# =====================================================
# 9. LOAD DATA
# =====================================================

def load_dashboard_data():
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
        return add_analysis_columns(
            prepare_data(pd.DataFrame(columns=REQUIRED_COLUMNS))
        )

    combined = pd.concat(frames, ignore_index=True)

    return add_analysis_columns(combined)


def get_batches():
    conn = get_connection()

    batches = pd.read_sql_query("""
        SELECT *
        FROM upload_batches
        WHERE status = 'Analysed'
        ORDER BY uploaded_at DESC
    """, conn)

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
        empty = prepare_data(pd.DataFrame(columns=REQUIRED_COLUMNS))
        return analyse_batch(empty)

    return analyse_batch(prepare_data(records))


df = load_dashboard_data()
