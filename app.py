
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
    "**Odisha Electricity Distribution | Hackathon Prototype**"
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

    st.markdown("""
    <div style="
        background: linear-gradient(120deg, #103675, #1876b9);
        padding: 45px 35px;
        border-radius: 15px;
        color: white;
        text-align: center;
    ">
        <h1 style="color:white; font-size:38px;">
            SMARTINSPECTION AI
        </h1>
        <h3 style="color:white;">
            Intelligent Electricity Loss Detection System
        </h3>
        <p style="font-size:17px;">
            Monitor • Analyse • Act
        </p>
        <p>
            Smart electricity distribution monitoring
            and inspection prioritisation for Odisha.
        </p>
    </div>
    """, unsafe_allow_html=True)

    st.write("")
    st.subheader("Select Your Electricity Distribution Company")

    col1, col2 = st.columns(2)

    with col1:
        st.info("🔵 TPCODL")
        st.caption("Central Odisha")

        st.info("🟢 TPNODL")
        st.caption("North Odisha")

    with col2:
        st.info("🟠 TPWODL")
        st.caption("Western Odisha")

        st.info("🔴 TPSODL")
        st.caption("Southern Odisha")

    st.divider()

    st.subheader("Platform Capabilities")

    a, b, c = st.columns(3)

    a.markdown("📊 **Smart Analytics**")
    a.caption("Monitor electricity distribution data.")

    b.markdown("🔍 **Anomaly Detection**")
    b.caption("Identify unusual electricity patterns.")

    c.markdown("📋 **Inspection Reports**")
    c.caption("Prioritise areas for verification.")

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
