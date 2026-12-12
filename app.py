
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
