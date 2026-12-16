import streamlit as st
import numpy as np
import pandas as pd
import plotly.graph_objects as go

st.set_page_config(
    page_title="SSBT | Structural Health Monitoring",
    page_icon="🏗️",
    layout="wide"
)

# -------------------- SSBT WELCOME PAGE --------------------
if "ssbt_entered" not in st.session_state:
    st.session_state.ssbt_entered = False

if not st.session_state.ssbt_entered:
    st.title("🌉 SSBT – Smart Structural Health Monitoring")
    st.subheader("Construction-to-Operation Stage-to-Service Baseline Transfer")

    st.write("""
    Welcome to our academic project demonstration.

    This project demonstrates a proposed approach for transferring a
    construction-stage theoretical baseline into operational structural
    monitoring through commissioning calibration.
    """)

    st.image(
        "https://images.unsplash.com/photo-1519501025264-65ba15a82390",
        caption="Structural infrastructure – project introduction",
        use_container_width=True
    )

    st.header("⚠️ Important Disclaimer")
    st.warning("""
    This is an academic simulation and demonstration only.

    • Sensor readings are simulated, not collected from a real structure.
    • The 3D bridge/building is a visual model; displayed deformation is exaggerated.
    • The simplified FEM beam is not a validated model of an actual bridge or building.
    • This dashboard must not be used to decide real structural safety.
    • Real-world assessment requires actual sensors, validated structural models
      and qualified structural engineers.
    """)

    st.header("📘 How to Use This Dashboard")
    st.write("""
    1. Choose Bridge or Building mode.
    2. Change the Applied Load and Structural Stiffness controls.
    3. Observe the illustrative 3D deformation.
    4. View simulated sensor readings and monitoring status.
    5. Compare the transferred baseline and current response.
    6. Explore monitoring history and download the CSV report.
    """)

    st.info("Use this dashboard for academic learning and simulation testing.")

    if st.button("🚀 Enter SSBT Dashboard", type="primary"):
        st.session_state.ssbt_entered = True
        st.rerun()

    st.stop()

# -------------------- LIBRARIES AND CONSTANTS --------------------
BASELINE = 2.3287
MODEL_BASELINE = 2.2222
THRESHOLD = 5.0
SENSOR_X = np.array([10, 25, 40, 60, 75, 90])
SENSOR_NOISE = np.array([0.998, 1.003, 0.995, 1.006, 1.001, 0.997])

st.markdown("""
<style>
.block-container {padding-top: 1.2rem; padding-bottom: 2rem;}
.hero {padding: 22px 26px; border-radius: 15px; color: white;
       background: linear-gradient(115deg,#071a35,#145078); margin-bottom: 16px;}
.hero h1 {margin:0; font-size:2.1rem;}
.hero p {margin:6px 0 0 0; color:#d7e9f7;}
.metric-card {padding:15px 17px; border-radius:12px; background:#f0f5fa;
              border:1px solid #d9e4ee; min-height:105px;}
.metric-label {font-size:0.85rem; color:#526579;}
.metric-value {font-size:1.75rem; font-weight:700; color:#10243a;}
.status-normal {background:#dcfce7;color:#166534;padding:12px 16px;border-radius:10px;font-weight:700;}
.status-alert {background:#fee2e2;color:#991b1b;padding:12px 16px;border-radius:10px;font-weight:700;}
.status-idle {background:#e2e8f0;color:#334155;padding:12px 16px;border-radius:10px;font-weight:700;}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
  <h1>🏗️ SSBT DIGITAL TWIN</h1>
  <p>Smart Structural Health Monitoring System</p>
  <p>Construction → Commissioning → Operation | Interactive Simulation Control Room</p>
</div>
""", unsafe_allow_html=True)

# -------------------- SIMULATION CONTROLS --------------------
