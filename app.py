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
