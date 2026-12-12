
import streamlit as st
import pandas as pd

st.set_page_config(
    page_title="SmartInspection AI | Odisha",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

DATA_PATH = "data/odisha_division_lt_2024-25.csv"

@st.cache_data
def load_data():
    df = pd.read_csv(DATA_PATH)
    return df
    
df = load_data()

st.write("Dataset Preview")
st.dataframe(df.head())

# Website styling
st.markdown("""
<style>
.stApp {
    background-color: #f4f7fc;
}

h1, h2, h3 {
    color: #103675;
}

[data-testid="stSidebar"] {
    background-color: #103675;
}

[data-testid="stSidebar"] * {
    color: white;
}
</style>
""", unsafe_allow_html=True)

# Header
st.markdown("# ⚡ SmartInspection AI")
st.markdown(
    "### Intelligent Electricity Loss Detection System"
)
st.markdown(
    "**Government of Odisha | Energy Department**"
)

st.divider()

# Navigation
st.sidebar.title("⚡ SmartInspection AI")
st.sidebar.caption("Odisha Electricity Monitoring")

page = st.sidebar.radio(
    "NAVIGATION",
    [
        "Home",
        "Dashboard",
        "Area Analysis",
        "Upload Data",
        "Inspection Reports",
        "About"
    ]
)

if page == "Home":
    st.title("Welcome to SmartInspection AI")
    st.subheader("Monitor • Analyse • Act")

    st.write(
        "An intelligent platform for electricity "
        "distribution anomaly detection and AT&C "
        "loss reduction across Odisha."
    )

    st.info(
        "Select a section from the sidebar to explore "
        "the platform."
    )

elif page == "Dashboard":
    st.title("Smart Monitoring Dashboard")
    st.info("Dashboard analytics will be integrated here.")

elif page == "Area Analysis":
    st.title("Area-wise Electricity Analysis")
    st.info("Area-wise analysis will be integrated here.")

elif page == "Upload Data":
    st.title("Upload Electricity Data")
    st.info("CSV upload functionality will be integrated here.")

elif page == "Inspection Reports":
    st.title("Inspection Reports")
    st.info("Automated reports will be integrated here.")

elif page == "About":
    st.title("About SmartInspection AI")
    st.write(
        "An AI-based platform designed to identify "
        "unusual electricity distribution patterns "
        "and support inspection prioritisation."
    )
