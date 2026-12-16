
import streamlit as st
import datetime as dt
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

st.set_page_config(page_title="SSBT Digital Twin", page_icon="🌉", layout="wide")

BASELINE = 2.3287
MODEL_BASELINE = 2.2222
THRESHOLD = 5.0
SENSOR_X = np.array([10, 25, 40, 60, 75, 90])
SENSOR_NOISE = np.array([0.998, 1.003, 0.995, 1.006, 1.001, 0.997])

# Simplified cantilever-beam properties used only for the FEM result-visualization tab.
BEAM_LENGTH_M = 0.5
BEAM_E_PA = 30e9
BEAM_I_M4 = 3.125e-7
BEAM_DEPTH_M = 0.05
BEAM_WIDTH_M = 0.03
BEAM_C_M = BEAM_DEPTH_M / 2.0
THERMAL_ALPHA_PER_C = 10e-6  # illustrative coefficient; choose actual material data for real structures

if "ssbt_adaptive_baseline_mm" not in st.session_state:
    st.session_state.ssbt_adaptive_baseline_mm = BASELINE
if "ssbt_baseline_version" not in st.session_state:
    st.session_state.ssbt_baseline_version = 1
if "ssbt_adaptive_history" not in st.session_state:
    st.session_state.ssbt_adaptive_history = []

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
.small-note {font-size:0.82rem;color:#64748b;}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
  <h1>🌉 SSBT DIGITAL TWIN</h1>
  <p>Smart Structural Health Monitoring System</p>
  <p>Construction → Commissioning → Operation | Interactive Simulation Control Room</p>
</div>
""", unsafe_allow_html=True)

st.info("Academic simulation only. Sensor readings are synthetic, and 3D deformation is exaggerated for demonstration. This is not a validated structural model and must not be used for real bridge/building safety decisions.")
with st.expander("How to use this dashboard"):
    st.markdown("1. Choose **Bridge** or **Building** in the sidebar.\n2. Adjust **Applied Load (%)** and **Structural Stiffness (%)**.\n3. For Building mode, choose a left/right local defect visual independently.\n4. Select a sensor preset or manually inject a spike, drift, stuck, range or missing-data fault.\n5. Compare With vs Without Baseline Transfer using the same synthetic readings.\n6. Review sensor health, structural health, calibration history and CSV reports.")

# Controls
SENSOR_IDS = ["D-L1", "D-L2", "D-L3", "D-R1", "D-R2", "D-R3", "SG-L", "SG-R", "I-L", "I-R"]
SENSOR_UNITS = {sid: ("mm" if sid.startswith("D-") else ("µε" if sid.startswith("SG-") else "mrad")) for sid in SENSOR_IDS}
# These are editable demonstration ranges, NOT manufacturer specifications.
DEFAULT_DEMO_RANGES = {
    **{sid: (0.0, 250.0) for sid in SENSOR_IDS if sid.startswith("D-")},
    **{sid: (-10000.0, 10000.0) for sid in SENSOR_IDS if sid.startswith("SG-")},
    **{sid: (-10.0, 10.0) for sid in SENSOR_IDS if sid.startswith("I-")},
}

with st.sidebar:
    st.title("🎛️ Simulation Controls")
    structure = st.radio("Choose Structure", ["🌉 Bridge", "🏢 Building"], index=0)
    load_pct = st.slider("Applied Load (%)", min_value=0, max_value=100, value=25, step=5)
    load = int(load_pct * 20)  # 100% demo load = 2000 N
    stiffness = st.slider("Structural Stiffness (%)", min_value=5, max_value=100, value=100, step=5)

    st.markdown("---")
    st.subheader("Environmental simulation")
    ambient_temperature_c = st.slider("Ambient temperature (°C)", min_value=0, max_value=50, value=25, step=1)
    temperature_gradient_c = st.slider(
        "Top-to-bottom temperature difference (°C)", min_value=-15, max_value=15, value=0, step=1,
        help="Illustrative temperature gradient through the beam depth. Positive means the top is warmer than the bottom."
    )

    building_defect_visual = "No local defect"
    building_defect_severity = 50
    if structure == "🏢 Building":
        st.markdown("---")
        st.subheader("Building local defect visual")
        building_defect_visual = st.selectbox(
            "Show localized defect on",
            ["No local defect", "Left side", "Right side"],
            index=0,
            help="Adds an illustrative local kink and highlighted zone to the selected side of the building."
        )
        building_defect_severity = st.slider(
            "Local defect visual intensity (%)", min_value=25, max_value=100, value=50, step=5,
            help="Display-only intensity. It is not a physical damage percentage or safety limit."
        )

    st.markdown("---")
    st.subheader("Sensor test controls")
    test_mode = st.radio("How do you want to test?", ["Preset scenarios", "Manual sensor test"], index=0)
    test_scenario = "Normal operation"
    manual_sensor_id = None
    manual_fault_type = "None"
    manual_fault_magnitude = 50.0
    manual_fault_direction = "Positive"
    manual_range_min = None
    manual_range_max = None
    manual_exact_value_enabled = False
    manual_exact_value = 0.0

    if test_mode == "Preset scenarios":
        test_scenario = st.selectbox(
            "Select test scenario",
            [
                "Normal operation",
                "Single sensor spike (D-L2)",
                "Single sensor drift (D-L2)",
                "Localized structural defect (left side)",
                "Localized structural defect (right side)",
            ],
            index=0,
            help="Preset tests distinguish an isolated sensor fault from a one-side structural response supported by multiple sensor types."
        )
    else:
        manual_sensor_id = st.selectbox("Select one sensor to test", SENSOR_IDS, index=1)
        manual_fault_type = st.selectbox(
            "Fault to inject into this sensor",
            ["Spike", "Gradual drift", "Stuck at zero", "Out of configured range", "Missing reading", "No fault"],
            index=0
        )
        manual_fault_magnitude = st.slider("Fault magnitude (%)", 5, 200, 50, 5,
                                           help="Used for Spike and Gradual drift. This is a software-injected test value.")
        manual_fault_direction = st.selectbox("Fault direction", ["Positive", "Negative"], index=0)
        default_min, default_max = DEFAULT_DEMO_RANGES[manual_sensor_id]
        unit = SENSOR_UNITS[manual_sensor_id]
        st.caption(f"Editable demonstration operating range for {manual_sensor_id} ({unit}). These values are not real sensor specifications.")
        range_cols = st.columns(2)
        with range_cols[0]:
            manual_range_min = st.number_input("Demo minimum", value=float(default_min), step=1.0, format="%.3f")
        with range_cols[1]:
            manual_range_max = st.number_input("Demo maximum", value=float(default_max), step=1.0, format="%.3f")
        if manual_range_min >= manual_range_max:
            st.sidebar.error("Demo minimum must be smaller than demo maximum. Default range will be used for this run.")
            manual_range_min, manual_range_max = default_min, default_max
        manual_exact_value_enabled = st.checkbox("Enter the sensor reading manually", value=False)
        if manual_exact_value_enabled:
            manual_exact_value = st.number_input(
                f"Manual measured reading ({unit})", value=0.0, step=0.1, format="%.4f",
                help="This value replaces the selected sensor's generated reading for this test."
            )

    sensor_diagnostic_limit = st.slider(
        "Sensor fault residual threshold (%)", min_value=5, max_value=50, value=10, step=1,
        help="Editable diagnostic threshold for this academic simulation only; not a field alarm limit."
    )
    st.markdown("---")
    st.caption("Stiffness slider minimum is 5%. Zero stiffness represents loss of structural stability and is not treated as an ordinary operating condition.")
    st.caption("All sensor readings and injected faults are synthetic. No physical sensors are connected.")

# A building-side defect can be selected independently from the individual sensor-fault test.
structural_defect_side = None
if test_scenario == "Localized structural defect (left side)":
    structural_defect_side = "left"
elif test_scenario == "Localized structural defect (right side)":
    structural_defect_side = "right"
if structure == "🏢 Building":
    structural_defect_side = None if building_defect_visual == "No local defect" else building_defect_visual.split()[0].lower()

# SSBT operational response: baseline transfer + temperature-compensated comparison.
ACTIVE_BASELINE = float(st.session_state.ssbt_adaptive_baseline_mm)
expected = ACTIVE_BASELINE * load / 500.0
mechanical_current = expected * 100.0 / stiffness if load > 0 else 0.0

# Simplified beam thermal model: a through-depth temperature gradient creates curvature.
# Uniform temperature change is shown separately as axial expansion, not vertical bending.
temperature_reference_c = 25.0
temperature_delta_c = float(ambient_temperature_c) - temperature_reference_c
thermal_curvature_per_m = THERMAL_ALPHA_PER_C * float(temperature_gradient_c) / BEAM_DEPTH_M
thermal_deflection_mm = thermal_curvature_per_m * (BEAM_LENGTH_M ** 2) / 2.0 * 1000.0
thermal_axial_expansion_mm = THERMAL_ALPHA_PER_C * BEAM_LENGTH_M * temperature_delta_c * 1000.0
raw_observed_response = mechanical_current + thermal_deflection_mm
current = raw_observed_response - thermal_deflection_mm  # compensated mechanical response

deviation = abs(current - expected) / expected * 100.0 if load > 0 and expected else 0.0
status = "NO LOAD - NOT ASSESSED" if load == 0 else ("ABNORMAL" if deviation > THRESHOLD else "NORMAL")

# Persistent demo history (records on each distinct slider/preset state)
if "history" not in st.session_state:
    st.session_state.history = []
if "last_state" not in st.session_state:
    st.session_state.last_state = None
state = (structure, int(load_pct), int(load), int(stiffness), building_defect_visual, int(building_defect_severity), test_mode, test_scenario, manual_sensor_id, manual_fault_type, manual_fault_magnitude, manual_fault_direction, manual_range_min, manual_range_max, manual_exact_value_enabled, manual_exact_value, sensor_diagnostic_limit)
if state != st.session_state.last_state:
    st.session_state.history.append({
        "Reading": len(st.session_state.history) + 1,
        "Structure": structure,
        "Load (%)": int(load_pct),
        "Load (N)": int(load),
        "Stiffness (%)": int(stiffness),
        "Test Scenario": test_scenario,
        "Transferred Baseline (mm)": round(expected, 4),
        "Current Response (mm)": round(current, 4),
        "Deviation (%)": round(deviation, 2),
        "Status": status
    })
    st.session_state.last_state = state

# Top metric cards
c1, c2, c3, c4 = st.columns(4)
for col, label, value in [
    (c1, "APPLIED LOAD", f"{load_pct}% ({load} N)"),
    (c2, "STIFFNESS", f"{stiffness}%"),
    (c3, "CURRENT RESPONSE", f"{current:.3f} mm"),
    (c4, "DEVIATION", f"{deviation:.2f}%")
]:
    col.markdown(f'<div class="metric-card"><div class="metric-label">{label}</div><div class="metric-value">{value}</div></div>', unsafe_allow_html=True)

if load == 0:
    st.markdown('<div class="status-idle">STATUS: NO LOAD – NOT ASSESSED</div>', unsafe_allow_html=True)
elif status == "NORMAL":
    st.markdown('<div class="status-normal">● STRUCTURAL STATUS: NORMAL</div>', unsafe_allow_html=True)
else:
    st.markdown('<div class="status-alert">⚠ STRUCTURAL STATUS: ABNORMAL – CHECK SIMULATED RESPONSE</div>', unsafe_allow_html=True)

if load > 0 and stiffness == 100:
    st.caption("Healthy-structure behaviour: the applied load produces a small expected deflection. This is normal structural response, not damage.")
elif load > 0 and stiffness < 100:
    st.caption("Reduced-stiffness behaviour: the same applied load produces greater deflection. The alert is based on response deviation from the load-adjusted baseline, not on load alone.")

# 3D bridge helpers, adapted from the uploaded notebook's advanced bridge scene
def add_box(fig, x, y, z, length, width, height, color):
    v = np.array([
        [x-length/2,y-width/2,z], [x+length/2,y-width/2,z],
        [x+length/2,y+width/2,z], [x-length/2,y+width/2,z],
        [x-length/2,y-width/2,z+height], [x+length/2,y-width/2,z+height],
        [x+length/2,y+width/2,z+height], [x-length/2,y+width/2,z+height]
    ])
    faces = [(0,1,2),(0,2,3),(4,6,5),(4,7,6),(0,4,5),(0,5,1),
             (1,5,6),(1,6,2),(2,6,7),(2,7,3),(3,7,4),(3,4,0)]
    fig.add_trace(go.Mesh3d(x=v[:,0], y=v[:,1], z=v[:,2],
        i=[f[0] for f in faces], j=[f[1] for f in faces], k=[f[2] for f in faces],
        color=color, showscale=False, showlegend=False, hoverinfo="skip"))

def add_tree(fig, x, y):
    fig.add_trace(go.Scatter3d(x=[x,x], y=[y,y], z=[-1,2], mode="lines",
        line=dict(color="#704214", width=7), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter3d(x=[x,x,x], y=[y,y,y], z=[2.5,4,5.3],
        mode="markers", marker=dict(size=[13,17,12], color=["#166534","#16A34A","#15803D"]),
        showlegend=False, hoverinfo="skip"))

def add_vehicle(fig, x, y, z, kind):
    if kind == "BUS": length,height,color = 7,2.7,"#F59E0B"
    elif kind == "LORRY": length,height,color = 6,2.5,"#2563EB"
    else: length,height,color = 4,1.7,"#DC2626"
    add_box(fig,x,y,z,length,2.1,height,color)
    fig.add_trace(go.Scatter3d(x=[x-length/3,x+length/3], y=[y-1,y+1], z=[z+0.25,z+0.25],
        mode="markers", marker=dict(size=4,color="#111827"), showlegend=False, hoverinfo="skip"))

def make_bridge():
    bend = 0.08 * (load / 2000.0) * (100.0 / stiffness) if load > 0 else 0.0
    x = np.linspace(0,100,120)
    y = np.linspace(-7,7,22)
    X,Y = np.meshgrid(x,y)
    shape = np.sin(np.pi*x/100)
    deck = 9 - bend*shape

    # Side-localized deformation is a deliberately exaggerated visual test.
    # It is activated only for the one-side structural-defect scenarios.
    local_amp = 0.0
    local_side = structural_defect_side
    if local_side is not None and load > 0:
        local_amp = 0.55 * (load / 2000.0) * (100.0 / stiffness)

    def local_surface_drop(y_value):
        if local_side is None:
            side_factor = 0.0
        elif local_side == "left":
            side_factor = np.clip(-np.asarray(y_value) / 7.0, 0.0, 1.0)
        else:
            side_factor = np.clip(np.asarray(y_value) / 7.0, 0.0, 1.0)
        longitudinal_factor = np.exp(-((x - 50.0) / 19.0) ** 2)
        return local_amp * np.asarray(side_factor) * longitudinal_factor

    Ygrid = np.tile(y[:, None], (1, len(x)))
    Z = np.tile(deck, (len(y), 1)) - local_surface_drop(Ygrid)
    fig = go.Figure()

    sx,sy = np.meshgrid(np.linspace(-15,115,25),np.linspace(-35,35,25))
    fig.add_trace(go.Surface(x=sx,y=sy,z=np.zeros_like(sx)-2,
        colorscale=[[0,"#075985"],[1,"#38BDF8"]],showscale=False,opacity=0.95,hoverinfo="skip"))

    for side in [-1,1]:
        add_box(fig,50,side*20,-1.8,110,9,0.5,"#287A35")

    fig.add_trace(go.Surface(x=X,y=Y,z=Z,colorscale=[[0,"#30343B"],[1,"#555B64"]],
        showscale=False,hoverinfo="skip"))

    for lane in [-4.5,0,4.5]:
        lane_deck = deck - local_surface_drop(np.full_like(x, lane))
        fig.add_trace(go.Scatter3d(x=x,y=np.full_like(x,lane),z=lane_deck+0.05,mode="lines",
            line=dict(color="white",width=3,dash="dash"),showlegend=False,hoverinfo="skip"))

    for side in [-1,1]:
        edge_drop = local_surface_drop(np.full_like(x, side*7))
        edge_deck = deck - edge_drop
        fig.add_trace(go.Scatter3d(x=x,y=np.full_like(x,side*7),z=edge_deck-0.5,mode="lines",
            line=dict(color="#475569",width=15),showlegend=False,hoverinfo="skip"))
        fig.add_trace(go.Scatter3d(x=x,y=np.full_like(x,side*7),z=edge_deck+0.7,mode="lines",
            line=dict(color="#E2E8F0",width=7),showlegend=False,hoverinfo="skip"))
        for px in range(0,101,5):
            pz=np.interp(px,x,edge_deck)
            fig.add_trace(go.Scatter3d(x=[px,px],y=[side*7,side*7],z=[pz-0.4,pz+0.7],
                mode="lines",line=dict(color="#CBD5E1",width=4),showlegend=False,hoverinfo="skip"))

    for px in [10,50,90]:
        pz=np.interp(px,x,deck)
        fig.add_trace(go.Scatter3d(x=[px,px],y=[0,0],z=[-2,pz],mode="lines",
            line=dict(color="#A1A1AA",width=18),showlegend=False,hoverinfo="skip"))

    for tx in [30,70]:
        for ty in [-5,5]:
            fig.add_trace(go.Scatter3d(x=[tx,tx],y=[ty,ty],z=[-1,36],mode="lines",
                line=dict(color="#E5E7EB",width=17),showlegend=False,hoverinfo="skip"))
        for h in [20,35]:
            fig.add_trace(go.Scatter3d(x=[tx,tx],y=[-5,5],z=[h,h],mode="lines",
                line=dict(color="#CBD5E1",width=12),showlegend=False,hoverinfo="skip"))
        for side in [-1,1]:
            anchors=list(np.linspace(tx-25,tx-3,8))+list(np.linspace(tx+3,tx+25,8))
            for ax in anchors:
                az=np.interp(ax,x,deck)
                fig.add_trace(go.Scatter3d(x=[tx,ax],y=[side*5,side*5],z=[35,az],mode="lines",
                    line=dict(color="#F5D17A",width=3),showlegend=False,hoverinfo="skip"))

    for tx in range(0,101,12):
        add_tree(fig,tx,-20)
        add_tree(fig,tx,20)

    # Ship
    add_box(fig,52,-16,-0.5,16,4,1.2,"#334155")
    add_box(fig,52,-16,0.7,5,3,1.5,"#F8FAFC")
    fig.add_trace(go.Scatter3d(x=[52,52],y=[-16,-16],z=[2,4],mode="lines",
        line=dict(color="white",width=4),showlegend=False,hoverinfo="skip"))

    # Vehicles change with applied load
    if load > 0:
        count=min(7,int(np.ceil(load/300)))
        positions=np.linspace(12,88,count)
        kinds=["BUS","CAR","LORRY","CAR","BUS","CAR","LORRY"]
        for i,vx in enumerate(positions):
            vehicle_y = -2 if i % 2 == 0 else 2
            vehicle_deck = deck - local_surface_drop(np.full_like(x, vehicle_y))
            vz=np.interp(vx,x,vehicle_deck)+0.15
            add_vehicle(fig,vx,vehicle_y,vz,kinds[i])

    # Sensor markers
    sensor_z=np.interp(SENSOR_X,x,deck)+0.8
    sensor_color=["#94A3B8"]*6 if load==0 else (["#16A34A"]*6 if status=="NORMAL" else ["#DC2626"]*6)
    fig.add_trace(go.Scatter3d(x=SENSOR_X,y=np.zeros(6),z=sensor_z,mode="markers+text",
        marker=dict(size=9,color=sensor_color),text=["S1","S2","S3","S4","S5","S6"],
        textposition="top center",showlegend=False,
        hovertemplate="Sensor %{text}<extra></extra>"))

    fig.update_layout(
        title="SSBT – Interactive 3D Bridge Deformation",
        height=720, paper_bgcolor="#10243A", font=dict(color="white"),
        scene=dict(bgcolor="#B9D9EB",
            xaxis=dict(title="Length (m)",range=[-10,110]),
            yaxis=dict(title="Width (m)",range=[-35,35]),
            zaxis=dict(title="Height (m)",range=[-15,42]),
            aspectmode="manual",aspectratio=dict(x=2.2,y=1.1,z=1.3),
            camera=dict(eye=dict(x=1.5,y=-2.1,z=1.5))),
        margin=dict(l=0,r=0,t=55,b=0))
    return fig, bend

def make_building():
    """Burj-Khalifa-inspired stepped skyscraper with exaggerated, visible lateral sway."""
    fig = go.Figure()
    total_h = 48.0
    floor_h = 3.0
    floors = int(total_h / floor_h)
    # A display-only response: at full stiffness sway is subtle; loss of stiffness
    # increases lateral movement strongly. Zero stiffness is excluded by the UI.
    sway_max = 0.12 * (load / 2000.0) * (100.0 / max(float(stiffness), 5.0))
    local_defect_side = structural_defect_side
    # Deliberately exaggerated visual kink so a selected local defect is visible
    # even in the tall tower scene. This is a display control, not physical damage.
    severity_scale = float(building_defect_severity) / 50.0
    local_defect_amount = min(
        5.0,
        1.20 * max(load / 2000.0, 0.15) * (100.0 / max(float(stiffness), 5.0)) * severity_scale
    ) if local_defect_side else 0.0

    def offset(z):
        return sway_max * (z / total_h) ** 2

    def local_side_shift(side_sign, z):
        if local_defect_side is None:
            return 0.0
        selected_sign = -1 if local_defect_side == "left" else 1
        if side_sign != selected_sign:
            return 0.0
        # A localized kink around the middle floors, used only as an illustrative visual cue.
        zone = np.exp(-((float(z) - 24.0) / 5.0) ** 2)
        return selected_sign * local_defect_amount * zone

    def add_line(xs, ys, zs, color, width=4):
        fig.add_trace(go.Scatter3d(x=xs, y=ys, z=zs, mode="lines",
            line=dict(color=color, width=width), showlegend=False, hoverinfo="skip"))

    # Soft morning ground plane, boulevard and pavements.
    gx, gy = np.meshgrid(np.linspace(-35, 45, 2), np.linspace(-27, 28, 2))
    fig.add_trace(go.Surface(x=gx, y=gy, z=np.zeros_like(gx)-0.12,
        colorscale=[[0,"#9DBB8C"],[1,"#D5D9B7"]], showscale=False, hoverinfo="skip"))
    add_box(fig, 4, -18, 0, 78, 8, 0.12, "#343B43")
    add_box(fig, 4, -12.5, 0, 78, 2.8, 0.18, "#D0C9B8")
    add_box(fig, 4, 12.5, 0, 78, 2.8, 0.18, "#D0C9B8")
    for xx in np.linspace(-30, 38, 12):
        add_line([xx, xx+2.5], [-18, -18], [0.08,0.08], "#F8E7A1", 4)

    # Burj Khalifa-inspired tier schedule: broad podium, then progressively
    # narrower setbacks to create the recognisable tapering silhouette.
    tiers = [(0,12,18.0),(12,24,14.0),(24,34,10.0),(34,42,6.5),(42,48,3.5)]
    # Central core and each tier are assembled floor-by-floor so the whole
    # tower follows the same increasing sway instead of a fixed solid block.
    for f in range(floors):
        z0, z1 = f*floor_h, (f+1)*floor_h
        mid = (z0+z1)/2
        half = next((w/2 for a,b,w in tiers if a <= mid < b), 1.6)
        dx0, dx1 = offset(z0), offset(z1)
        left0, right0 = dx0-half+local_side_shift(-1, z0), dx0+half+local_side_shift(1, z0)
        left1, right1 = dx1-half+local_side_shift(-1, z1), dx1+half+local_side_shift(1, z1)
        # Each floor follows the global sway; a selected facade side can also show a local kink.
        corners_x = [left0, right0, right0, left0,
                     left1, right1, right1, left1]
        corners_y = [-half*0.72,-half*0.72,half*0.72,half*0.72,
                     -half*0.72,-half*0.72,half*0.72,half*0.72]
        corners_z = [z0]*4 + [z1]*4
        faces = [(0,1,2),(0,2,3),(4,6,5),(4,7,6),(0,4,5),(0,5,1),
                 (1,5,6),(1,6,2),(2,6,7),(2,7,3),(3,7,4),(3,4,0)]
        fig.add_trace(go.Mesh3d(x=corners_x,y=corners_y,z=corners_z,
            i=[q[0] for q in faces],j=[q[1] for q in faces],k=[q[2] for q in faces],
            color="#C9D3DC", opacity=0.98, flatshading=True,
            showlegend=False, hoverinfo="skip"))
        # Front glass facade panel on each floor, also shifted with the tower.
        front_y = -half*0.72 - 0.035
        fig.add_trace(go.Mesh3d(
            x=[dx0-half*0.82+local_side_shift(-1, z0),dx0+half*0.82+local_side_shift(1, z0),
               dx1+half*0.82+local_side_shift(1, z1),dx1-half*0.82+local_side_shift(-1, z1)],
            y=[front_y]*4, z=[z0+0.25,z0+0.25,z1-0.2,z1-0.2],
            i=[0,0],j=[1,2],k=[2,3], color="#5C9DB8", opacity=0.82,
            showlegend=False, hoverinfo="skip"))
        # Horizontal bright floor band.
        add_line([dx0-half,dx0+half],[front_y-0.05,front_y-0.05],[z0,z0],"#F1F5F9",5)

    # Vertical corner ribs run from ground to spire, bending with the tower.
    for side in [-1,1]:
        zvals=np.linspace(0,total_h,100)
        xvals=[]; yvals=[]
        for z in zvals:
            mid=z+0.01
            half=next((w/2 for a,b,w in tiers if a <= mid < b),1.6)
            xvals.append(offset(z)+side*half+local_side_shift(side, z))
            yvals.append(-half*0.72)
        add_line(xvals,yvals,zvals,"#E8EEF2",7)

    # Highlight the localized defect zone on the selected facade side.
    if local_defect_side is not None and load > 0:
        side_sign = -1 if local_defect_side == "left" else 1
        z_low, z_high = 18.0, 30.0
        half_zone = 5.0
        x_low = offset(z_low) + side_sign * half_zone + local_side_shift(side_sign, z_low)
        x_high = offset(z_high) + side_sign * half_zone + local_side_shift(side_sign, z_high)
        front_y = -half_zone * 0.72 - 0.18
        fig.add_trace(go.Mesh3d(
            x=[x_low-side_sign*1.6, x_low, x_high, x_high-side_sign*1.6],
            y=[front_y]*4, z=[z_low,z_low,z_high,z_high],
            i=[0,0], j=[1,2], k=[2,3], color="#EF4444", opacity=0.78,
            name="Localized defect zone", showlegend=True, hovertemplate="Illustrative local defect zone<extra></extra>"
        ))
        fig.add_trace(go.Scatter3d(
            x=[(x_low+x_high)/2], y=[front_y-0.15], z=[24.0], mode="markers+text",
            marker=dict(size=9,color="#B91C1C",line=dict(color="white",width=2)),
            text=[f"{local_defect_side.upper()} DEFECT ZONE"], textposition="top center",
            name="Defect location", showlegend=True, hovertemplate="Illustrative local deformation zone<extra></extra>"
        ))
    # Distinctive slender spire.
    zsp=np.linspace(48,56,30)
    add_line([offset(z) for z in zsp],[0]*len(zsp),zsp,"#DDE7EE",5)

    # Podium, entrance canopy and landscaped plaza.
    add_box(fig, offset(0), -7.5, 0.25, 20, 5, 0.5, "#AAB7C2")
    add_box(fig, offset(0), -10.2, 1.0, 8, 0.45, 1.8, "#5B91A8")

    # Trees along both pavements.
    for tx in [-29,-20,-11,25,34,43]:
        add_line([tx,tx],[ -12.2,-12.2],[0.1,3.0],"#76502E",7)
        fig.add_trace(go.Scatter3d(x=[tx,tx-0.7,tx+0.7],y=[-12.2]*3,z=[4.0,3.5,3.7],
            mode="markers",marker=dict(size=[18,14,15],color=["#237A3B","#2F9147","#1F6B36"]),
            showlegend=False,hoverinfo="skip"))
    # People walking along the morning sidewalk (stylised 3D figures).
    outfits=["#2563EB","#C2410C","#7C3AED","#0F766E","#D97706","#BE185D","#1D4ED8","#15803D"]
    for i,px in enumerate([-18,-13,-7,-1,6,13,19,26,32,38]):
        py=-12.0; sc=0.9
        fig.add_trace(go.Scatter3d(x=[px],y=[py],z=[1.55*sc],mode="markers",
            marker=dict(size=5,color="#D6A477"),showlegend=False,hoverinfo="skip"))
        add_line([px,px],[py,py],[0.85*sc,1.4*sc],outfits[i%len(outfits)],6)
        add_line([px,px-0.2,px+0.18],[py,py,py],[0.85*sc,0.1,0.1],"#263238",4)
    # Cars on the boulevard.
    for cx,color in [(-15,"#D94841"),(1,"#2563EB"),(18,"#E5A000"),(33,"#64748B")]:
        add_box(fig,cx,-18,0.25,4.0,1.8,0.9,color)
        add_box(fig,cx,-18,1.05,2.1,1.45,0.65,"#A9D8E8")

    # Sensor markers distributed vertically on the visible front face.
    sensor_z=np.array([4,11,18,27,36,45],dtype=float)
    sensor_x=np.array([offset(z)-1.2 for z in sensor_z])
    sensor_y=np.array([-7.0]*6)
    sensor_colors=["#94A3B8"]*6 if load==0 else (["#16A34A"]*6 if status=="NORMAL" else ["#DC2626"]*6)
    fig.add_trace(go.Scatter3d(x=sensor_x,y=sensor_y,z=sensor_z,mode="markers+text",
        marker=dict(size=8,color=sensor_colors),text=[f"S{i}" for i in range(1,7)],
        textposition="middle right",showlegend=False,hoverinfo="skip"))

    fig.update_layout(title="SSBT – Burj Khalifa-Inspired Skyscraper Digital Twin | Morning Scene",
        height=820,paper_bgcolor="#10243A",font=dict(color="white"),
        scene=dict(bgcolor="#B9D9EB",
            xaxis=dict(visible=False,range=[-35,45]),
            yaxis=dict(visible=False,range=[-27,28]),
            zaxis=dict(visible=False,range=[-1,58]),
            aspectmode="manual",aspectratio=dict(x=1.25,y=1.0,z=2.0),
            camera=dict(eye=dict(x=1.7,y=-2.6,z=1.25)),
        ),margin=dict(l=0,r=0,t=55,b=0))
    return fig, sway_max
st.markdown("## 1. Interactive 3D Digital Twin")
if structure == "🌉 Bridge":
    visual_fig, visual_deformation = make_bridge()
    st.plotly_chart(visual_fig, use_container_width=True, key="bridge_3d")
    st.caption(f"Bridge visual bending indicator: {visual_deformation:.2f} m (deliberately exaggerated; not a physical bridge prediction).")
else:
    visual_fig, visual_deformation = make_building()
    st.plotly_chart(visual_fig, use_container_width=True, key="building_3d")
    st.caption(f"Building visual deformation indicator: {visual_deformation:.2f} m (illustrative only; not a validated building FEM result).")

# Stage transfer
st.markdown("## 2. Construction → Commissioning → Operation")
stage1, stage2, stage3 = st.columns(3)
stage1.metric("Construction model baseline", f"{MODEL_BASELINE:.4f} mm")
stage2.metric("Commissioning simulated baseline", f"{BASELINE:.4f} mm")
stage2.caption(f"Calibration factor: {BASELINE/MODEL_BASELINE:.4f}")
stage3.metric("Active operation baseline at current load", f"{expected:.4f} mm")
stage3.caption(f"Adaptive baseline v{st.session_state.ssbt_baseline_version}: {ACTIVE_BASELINE:.4f} mm at 500 N reference load")
st.info("The construction model baseline is calibrated using a simulated commissioning measurement. The transferred baseline is then adjusted for the current applied load before comparison.")

# Controlled comparison: identical synthetic readings across loads and stiffness levels.
st.markdown("## 3. With Baseline Transfer vs Without Baseline Transfer")
st.write(
    "Both methods receive identical synthetic measurements across multiple load and stiffness conditions. "
    "The simulated healthy response is centred on the commissioning reference; this tests the effect of the commissioning calibration offset."
)
comparison_threshold = st.slider(
    "Comparison detection threshold (%)", min_value=1, max_value=15, value=int(THRESHOLD), step=1,
    help="Academic comparison threshold. It is not a real bridge safety limit."
)
comparison_trials = st.select_slider(
    "Synthetic trials per load/stiffness condition", options=[200, 500, 1000, 2000], value=500
)
comparison_loads = [250, 500, 1000, 1500, 2000]
stiffness_cases = [100, 90, 80, 70, 60]
rng_compare = np.random.default_rng(42)
noise_fraction = 0.0402 / BASELINE  # relative level derived from the recorded commissioning SD
comparison_rows = []
method_counts = {
    "without": {"FP": 0, "TN": 0, "TP": 0, "FN": 0},
    "with": {"FP": 0, "TN": 0, "TP": 0, "FN": 0},
}

for load_case_n in comparison_loads:
    load_factor_compare = load_case_n / 500.0
    baseline_without = MODEL_BASELINE * load_factor_compare
    baseline_with = BASELINE * load_factor_compare
    for stiffness_case in stiffness_cases:
        # Ground-truth synthetic response is generated once and shared by both methods.
        actual_mean = BASELINE * load_factor_compare * (100.0 / stiffness_case)
        common_noise = rng_compare.normal(0.0, noise_fraction, comparison_trials)
        readings = actual_mean * (1.0 + common_noise)
        dev_without = np.abs(readings - baseline_without) / max(abs(baseline_without), 1e-12) * 100.0
        dev_with = np.abs(readings - baseline_with) / max(abs(baseline_with), 1e-12) * 100.0
        pred_without = dev_without > comparison_threshold
        pred_with = dev_with > comparison_threshold
        actual_abnormal = stiffness_case < 100

        for method, predictions in (("without", pred_without), ("with", pred_with)):
            if actual_abnormal:
                method_counts[method]["TP"] += int(np.sum(predictions))
                method_counts[method]["FN"] += int(np.sum(~predictions))
            else:
                method_counts[method]["FP"] += int(np.sum(predictions))
                method_counts[method]["TN"] += int(np.sum(~predictions))

        comparison_rows.append({
            "Load (N)": load_case_n,
            "Stiffness (%)": stiffness_case,
            "Known condition": "Normal" if not actual_abnormal else "Reduced stiffness",
            "Mean simulated reading (mm)": round(float(np.mean(readings)), 4),
            "Without transfer deviation (%)": round(float(np.mean(dev_without)), 2),
            "Without transfer abnormal (%)": round(float(np.mean(pred_without) * 100.0), 2),
            "With transfer deviation (%)": round(float(np.mean(dev_with)), 2),
            "With transfer abnormal (%)": round(float(np.mean(pred_with) * 100.0), 2),
        })

comparison_df = pd.DataFrame(comparison_rows)

def calculate_method_metrics(counts):
    fp, tn, tp, fn = counts["FP"], counts["TN"], counts["TP"], counts["FN"]
    healthy_total = fp + tn
    abnormal_total = tp + fn
    far = fp / max(healthy_total, 1) * 100.0
    missed = fn / max(abnormal_total, 1) * 100.0
    detection = tp / max(abnormal_total, 1) * 100.0
    specificity = tn / max(healthy_total, 1) * 100.0
    balanced = (specificity + detection) / 2.0
    return {"False alarm rate (%)": far, "Missed detection rate (%)": missed,
            "Detection rate (%)": detection, "Balanced accuracy (%)": balanced,
            "FP": fp, "TN": tn, "TP": tp, "FN": fn}

metrics_without = calculate_method_metrics(method_counts["without"])
metrics_with = calculate_method_metrics(method_counts["with"])

st.caption("The experiment uses the same random readings for both methods at every load/stiffness condition. The healthy reference is the commissioning-centred synthetic response. Results are conditional on this model and noise assumption, not real-world accuracy.")
mc1, mc2 = st.columns(2)
with mc1:
    st.markdown("### Without Baseline Transfer")
    st.metric("False alarm rate", f"{metrics_without['False alarm rate (%)']:.2f}%")
    st.metric("Missed detection rate", f"{metrics_without['Missed detection rate (%)']:.2f}%")
    st.metric("Detection rate", f"{metrics_without['Detection rate (%)']:.2f}%")
    st.metric("Balanced accuracy (demo set)", f"{metrics_without['Balanced accuracy (%)']:.2f}%")
with mc2:
    st.markdown("### With Baseline Transfer")
    st.metric("False alarm rate", f"{metrics_with['False alarm rate (%)']:.2f}%")
    st.metric("Missed detection rate", f"{metrics_with['Missed detection rate (%)']:.2f}%")
    st.metric("Detection rate", f"{metrics_with['Detection rate (%)']:.2f}%")
    st.metric("Balanced accuracy (demo set)", f"{metrics_with['Balanced accuracy (%)']:.2f}%")

st.dataframe(comparison_df, use_container_width=True, hide_index=True)
summary_df = pd.DataFrame([
    {"Method": "Without Baseline Transfer", **metrics_without},
    {"Method": "With Baseline Transfer", **metrics_with},
])
metric_fig = go.Figure()
for metric_name, color in [("False alarm rate (%)", "#D97706"), ("Missed detection rate (%)", "#DC2626"), ("Detection rate (%)", "#16A34A")]:
    metric_fig.add_trace(go.Bar(x=summary_df["Method"], y=summary_df[metric_name], name=metric_name, marker_color=color))
metric_fig.update_layout(title="Comparative performance on identical synthetic trials", barmode="group",
                         yaxis_title="Rate (%)", yaxis=dict(range=[0, 100]), template="plotly_white", height=420)
st.plotly_chart(metric_fig, use_container_width=True)
load_plot = go.Figure()
load_plot.add_trace(go.Scatter(x=comparison_df[comparison_df["Stiffness (%)"] == 100]["Load (N)"],
                               y=comparison_df[comparison_df["Stiffness (%)"] == 100]["With transfer abnormal (%)"],
                               mode="lines+markers", name="With transfer — healthy stiffness"))
load_plot.add_trace(go.Scatter(x=comparison_df[comparison_df["Stiffness (%)"] == 100]["Load (N)"],
                               y=comparison_df[comparison_df["Stiffness (%)"] == 100]["Without transfer abnormal (%)"],
                               mode="lines+markers", name="Without transfer — healthy stiffness"))
load_plot.update_layout(title="Healthy-case false alarms across load levels", xaxis_title="Load (N)",
                        yaxis_title="False alarm rate (%)", yaxis=dict(range=[0, 100]), template="plotly_white", height=360)
st.plotly_chart(load_plot, use_container_width=True)
st.download_button(
    "⬇️ Download With vs Without Transfer Comparison CSV",
    data=comparison_df.to_csv(index=False).encode("utf-8"),
    file_name="SSBT_Baseline_Transfer_Comparison.csv",
    mime="text/csv"
)
st.download_button(
    "⬇️ Download Comparison Metrics CSV",
    data=summary_df.to_csv(index=False).encode("utf-8"),
    file_name="SSBT_Baseline_Transfer_Metrics.csv",
    mime="text/csv"
)
with st.expander("How to interpret this comparison"):
    st.write(
        "False alarm rate is calculated only from the known healthy 100% stiffness cases. "
        "Missed detection rate is calculated from the known reduced-stiffness cases (90%, 80%, 70%, 60%). "
        "Both methods receive identical synthetic readings at every load level. Because the simulated healthy truth is centred on the commissioning measurement, this experiment specifically tests whether commissioning calibration reduces baseline-offset false alarms. "
        "It does not prove that calibration is always more accurate under every possible real structural condition."
    )

# Sensors
st.markdown("## 4. S1–S6 Sensor Monitoring")
shape = np.sin(np.pi*SENSOR_X/100)
baseline_sensor = ACTIVE_BASELINE*shape
expected_sensor = baseline_sensor*(load/500.0)
if load == 0:
    current_sensor=np.zeros(6)
    sensor_deviation=np.zeros(6)
    sensor_status=["NOT ASSESSED"]*6
else:
    current_sensor=expected_sensor*(100.0/stiffness)*SENSOR_NOISE
    sensor_deviation=(current_sensor-expected_sensor)/expected_sensor*100.0
    sensor_status=["NORMAL" if abs(d)<=THRESHOLD else "ABNORMAL" for d in sensor_deviation]

sensor_df=pd.DataFrame({
    "Sensor":[f"S{i}" for i in range(1,7)],
    "Position (m)":SENSOR_X,
    "Baseline Profile (mm)":np.round(baseline_sensor,4),
    "Expected at Load (mm)":np.round(expected_sensor,4),
    "Current Reading (mm)":np.round(current_sensor,4),
    "Deviation (%)":np.round(sensor_deviation,2),
    "Status":sensor_status
})
st.dataframe(sensor_df,use_container_width=True,hide_index=True)

sensor_fig=go.Figure()
sensor_fig.add_trace(go.Bar(x=sensor_df["Sensor"],y=expected_sensor,name="Expected baseline",marker_color="#16A34A"))
sensor_fig.add_trace(go.Bar(x=sensor_df["Sensor"],y=current_sensor,name="Current simulated reading",marker_color="#DC2626"))
sensor_fig.update_layout(title="Baseline vs Current Sensor Readings",barmode="group",
    xaxis_title="Sensor",yaxis_title="Deflection (mm)",height=400,template="plotly_white")
st.plotly_chart(sensor_fig,use_container_width=True)

# Sensor fault versus structural-defect verification
st.markdown("## 5. Sensor Health vs Structural Health Verification")
st.caption(
    "This synthetic test uses independent displacement, strain and inclination channels. "
    "An isolated channel outlier is flagged as a possible sensor fault; a same-side response "
    "confirmed by multiple measurement types is flagged as a possible structural anomaly."
)

sensor_x_local = np.array([20.0, 50.0, 80.0])
profile_local = np.sin(np.pi * sensor_x_local / 100.0)
load_factor_local = load / 500.0 if load > 0 else 0.0
stiffness_factor_local = 100.0 / float(stiffness)

# Expected values account for the selected load and global stiffness setting.
left_disp_expected = ACTIVE_BASELINE * load_factor_local * profile_local * stiffness_factor_local
right_disp_expected = ACTIVE_BASELINE * load_factor_local * profile_local * stiffness_factor_local
left_strain_expected = 120.0 * load_factor_local * stiffness_factor_local  # microstrain
right_strain_expected = 120.0 * load_factor_local * stiffness_factor_local
left_tilt_expected = 0.050 * load_factor_local * stiffness_factor_local  # mrad
right_tilt_expected = 0.050 * load_factor_local * stiffness_factor_local

# Small deterministic variation represents ordinary measurement noise.
left_disp_measured = left_disp_expected * np.array([0.998, 1.003, 0.996])
right_disp_measured = right_disp_expected * np.array([1.002, 0.997, 1.004])
left_strain_measured = left_strain_expected * 1.002
right_strain_measured = right_strain_expected * 0.998
left_tilt_measured = left_tilt_expected * 0.997
right_tilt_measured = right_tilt_expected * 1.003

# Fault injection: one channel is changed while independent local channels remain normal.
if load > 0 and test_scenario == "Single sensor spike (D-L2)":
    left_disp_measured[1] = left_disp_expected[1] * 1.80
elif load > 0 and test_scenario == "Single sensor drift (D-L2)":
    left_disp_measured[1] = left_disp_expected[1] * 1.20

# Structural-defect injection: multiple independent measurements on one side respond together.
if load > 0 and structural_defect_side == "left":
    left_disp_measured[1] = left_disp_expected[1] * 1.35
    left_strain_measured = left_strain_expected * 1.30
    left_tilt_measured = left_tilt_expected * 1.25
elif load > 0 and structural_defect_side == "right":
    right_disp_measured[1] = right_disp_expected[1] * 1.35
    right_strain_measured = right_strain_expected * 1.30
    right_tilt_measured = right_tilt_expected * 1.25

# Manual single-sensor fault injection. Only the selected channel is changed.
manual_fault_applied = False
if test_mode == "Manual sensor test" and load > 0 and manual_sensor_id and manual_fault_type != "No fault":
    expected_map = {}
    measured_map = {}
    for i, sid in enumerate(["D-L1", "D-L2", "D-L3"]):
        expected_map[sid] = float(left_disp_expected[i])
        measured_map[sid] = float(left_disp_measured[i])
    for i, sid in enumerate(["D-R1", "D-R2", "D-R3"]):
        expected_map[sid] = float(right_disp_expected[i])
        measured_map[sid] = float(right_disp_measured[i])
    expected_map.update({"SG-L": float(left_strain_expected), "SG-R": float(right_strain_expected),
                         "I-L": float(left_tilt_expected), "I-R": float(right_tilt_expected)})
    measured_map.update({"SG-L": float(left_strain_measured), "SG-R": float(right_strain_measured),
                         "I-L": float(left_tilt_measured), "I-R": float(right_tilt_measured)})
    exp_val = expected_map[manual_sensor_id]
    sign = 1.0 if manual_fault_direction == "Positive" else -1.0
    if manual_exact_value_enabled:
        injected_value = float(manual_exact_value)
    elif manual_fault_type in {"Spike", "Gradual drift"}:
        injected_value = exp_val * (1.0 + sign * float(manual_fault_magnitude) / 100.0)
    elif manual_fault_type == "Stuck at zero":
        injected_value = 0.0
    elif manual_fault_type == "Out of configured range":
        # Push just beyond the user-configured demo range in the selected direction.
        if manual_fault_direction == "Positive":
            injected_value = float(manual_range_max) + max(1.0, abs(float(manual_range_max))*0.05)
        else:
            injected_value = float(manual_range_min) - max(1.0, abs(float(manual_range_min))*0.05)
    elif manual_fault_type == "Missing reading":
        injected_value = np.nan
    else:
        injected_value = measured_map[manual_sensor_id]
    measured_map[manual_sensor_id] = injected_value
    manual_fault_applied = True
    for i, sid in enumerate(["D-L1", "D-L2", "D-L3"]):
        left_disp_measured[i] = measured_map[sid]
    for i, sid in enumerate(["D-R1", "D-R2", "D-R3"]):
        right_disp_measured[i] = measured_map[sid]
    left_strain_measured = measured_map["SG-L"]
    right_strain_measured = measured_map["SG-R"]
    left_tilt_measured = measured_map["I-L"]
    right_tilt_measured = measured_map["I-R"]
elif test_mode == "Manual sensor test" and load == 0:
    st.sidebar.warning("Set Applied Load above 0% to test a sensor fault. At zero load there is no response to compare.")

sensor_rows = []
def add_sensor_row(sensor_id, side, sensor_type, unit, expected_value, measured_value):
    residual = ((measured_value - expected_value) / abs(expected_value) * 100.0
                if abs(expected_value) > 1e-12 else np.nan)
    sensor_rows.append({
        "Sensor": sensor_id,
        "Side": side,
        "Type": sensor_type,
        "Expected": float(expected_value),
        "Measured": float(measured_value),
        "Unit": unit,
        "Residual (%)": residual,
    })

for idx, pos in enumerate(sensor_x_local):
    add_sensor_row(f"D-L{idx+1}", "Left", f"Displacement @ {pos:.0f} m", "mm",
                   left_disp_expected[idx], left_disp_measured[idx])
for idx, pos in enumerate(sensor_x_local):
    add_sensor_row(f"D-R{idx+1}", "Right", f"Displacement @ {pos:.0f} m", "mm",
                   right_disp_expected[idx], right_disp_measured[idx])
add_sensor_row("SG-L", "Left", "Strain gauge", "µε", left_strain_expected, left_strain_measured)
add_sensor_row("SG-R", "Right", "Strain gauge", "µε", right_strain_expected, right_strain_measured)
add_sensor_row("I-L", "Left", "Inclinometer", "mrad", left_tilt_expected, left_tilt_measured)
add_sensor_row("I-R", "Right", "Inclinometer", "mrad", right_tilt_expected, right_tilt_measured)

sensor_health_df = pd.DataFrame(sensor_rows)
# Sensor diagnostic limit is user-adjustable in the sidebar for manual testing.
SENSOR_DIAGNOSTIC_LIMIT = float(sensor_diagnostic_limit)
DEMO_SENSOR_RANGES = DEFAULT_DEMO_RANGES.copy()
if test_mode == "Manual sensor test" and manual_sensor_id:
    DEMO_SENSOR_RANGES[manual_sensor_id] = (float(manual_range_min), float(manual_range_max))

sensor_health_df["Residual (%)"] = sensor_health_df["Residual (%)"].round(2)
sensor_health_df["Allowed Min"] = sensor_health_df["Sensor"].map(lambda sid: DEMO_SENSOR_RANGES[sid][0])
sensor_health_df["Allowed Max"] = sensor_health_df["Sensor"].map(lambda sid: DEMO_SENSOR_RANGES[sid][1])

def classify_range(row):
    value = row["Measured"]
    if pd.isna(value):
        return "MISSING"
    low = float(row["Allowed Min"])
    high = float(row["Allowed Max"])
    return "OUT OF RANGE" if value < low or value > high else "IN RANGE"

sensor_health_df["Range Status"] = sensor_health_df.apply(classify_range, axis=1)

def row_residual(sensor_id):
    match = sensor_health_df.loc[sensor_health_df["Sensor"] == sensor_id, "Residual (%)"]
    return float(match.iloc[0]) if not match.empty and pd.notna(match.iloc[0]) else np.nan

def is_channel_outlier(sensor_id):
    match = sensor_health_df.loc[sensor_health_df["Sensor"] == sensor_id]
    if match.empty:
        return False
    row = match.iloc[0]
    residual = row["Residual (%)"]
    return (row["Range Status"] == "OUT OF RANGE" or
            (pd.notna(residual) and abs(float(residual)) > SENSOR_DIAGNOSTIC_LIMIT))

left_channels = ["D-L1", "D-L2", "D-L3", "SG-L", "I-L"]
right_channels = ["D-R1", "D-R2", "D-R3", "SG-R", "I-R"]
left_outliers = [sid for sid in left_channels if is_channel_outlier(sid)]
right_outliers = [sid for sid in right_channels if is_channel_outlier(sid)]

# A localized structural response is suspected only when independent measurement
# types on the same side (displacement + strain + inclination) agree.
left_local_residuals = [row_residual("D-L2"), row_residual("SG-L"), row_residual("I-L")]
right_local_residuals = [row_residual("D-R2"), row_residual("SG-R"), row_residual("I-R")]

def independent_signed_votes(residuals, limit):
    """Count independent modalities agreeing on a positive or negative deviation."""
    valid = [float(v) for v in residuals if pd.notna(v)]
    positive_votes = sum(v > limit for v in valid)
    negative_votes = sum(v < -limit for v in valid)
    return max(positive_votes, negative_votes)

left_vote_count = independent_signed_votes(left_local_residuals, SENSOR_DIAGNOSTIC_LIMIT)
right_vote_count = independent_signed_votes(right_local_residuals, SENSOR_DIAGNOSTIC_LIMIT)
# Two of three independent modalities must agree in direction for a localized anomaly flag.
left_local_confirmed = load > 0 and left_vote_count >= 2
right_local_confirmed = load > 0 and right_vote_count >= 2

# If exactly one channel is abnormal on a side while its peers are normal,
# classify it as an isolated sensor fault candidate, not as a structural defect.
isolated_fault_sensors = []
if load > 0 and not left_local_confirmed and len(left_outliers) == 1:
    isolated_fault_sensors.append(left_outliers[0])
if load > 0 and not right_local_confirmed and len(right_outliers) == 1:
    isolated_fault_sensors.append(right_outliers[0])

missing_sensors = sensor_health_df.loc[sensor_health_df["Range Status"] == "MISSING", "Sensor"].tolist()
multiple_unconfirmed_channels = ((len(left_outliers) > 1 and not left_local_confirmed) or
                                 (len(right_outliers) > 1 and not right_local_confirmed))

# Assign channel health separately from structural condition.
health_labels = []
for _, row in sensor_health_df.iterrows():
    sid = row["Sensor"]
    if row["Range Status"] == "MISSING":
        label = "MISSING DATA"
    elif sid in isolated_fault_sensors:
        label = "FAULT SUSPECTED"
    elif ((sid in {"D-L2", "SG-L", "I-L"} and left_local_confirmed) or
          (sid in {"D-R2", "SG-R", "I-R"} and right_local_confirmed)):
        label = "HEALTHY — RESPONSE CORROBORATED"
    elif row["Range Status"] == "OUT OF RANGE":
        label = "OUT OF RANGE — CHECK"
    else:
        label = "HEALTHY"
    health_labels.append(label)
sensor_health_df["Sensor Health"] = health_labels

if load == 0:
    sensor_structural_status = "NO LOAD — NOT ASSESSED"
    sensor_action = "Apply a non-zero test load before assessing sensor response or structural behaviour."
elif left_local_confirmed:
    sensor_structural_status = "LOCAL STRUCTURAL ANOMALY SUSPECTED — LEFT SIDE"
    sensor_action = "Independent left-side displacement, strain and inclination channels agree. Mark the left-side response for engineering review; the opposite side being normal does not rule out a local defect."
elif right_local_confirmed:
    sensor_structural_status = "LOCAL STRUCTURAL ANOMALY SUSPECTED — RIGHT SIDE"
    sensor_action = "Independent right-side displacement, strain and inclination channels agree. Mark the right-side response for engineering review; the opposite side being normal does not rule out a local defect."
elif isolated_fault_sensors:
    sensor_structural_status = "SENSOR FAULT SUSPECTED — STRUCTURAL DEFECT NOT CONFIRMED"
    sensor_action = "One channel disagrees with other channels on its side. Verify wiring, mounting, calibration and compare with an independent reference instrument before using it for structural decisions."
elif multiple_unconfirmed_channels:
    sensor_structural_status = "MULTIPLE SENSOR ANOMALIES — NEEDS REVIEW"
    sensor_action = "More than one channel is abnormal but the independent modalities do not form the expected corroboration pattern. Check sensor installation, temperature compensation and model assumptions; do not force a sensor-fault or structural-defect conclusion."
elif missing_sensors:
    sensor_structural_status = "INSUFFICIENT DATA — SENSOR READING MISSING"
    sensor_action = "Restore or verify the missing sensor channel. Do not classify structural condition until sufficient independent readings are available."
elif status == "ABNORMAL":
    sensor_structural_status = "GLOBAL STRUCTURAL RESPONSE ABOVE BASELINE"
    sensor_action = "The overall response is elevated in this synthetic model. Review the global structural response and confirm with independent channels."
else:
    sensor_structural_status = "NORMAL — NO SIMULATED FAULT DETECTED"
    sensor_action = "Continue routine simulated monitoring and periodically verify sensor calibration and data quality."

h1, h2 = st.columns([1.15, 1])
with h1:
    st.markdown("### Sensor health")
    if load == 0:
        st.info("Sensor condition cannot be assessed at zero load in this test.")
    elif isolated_fault_sensors:
        st.error("Fault suspected in: " + ", ".join(isolated_fault_sensors))
    elif left_local_confirmed or right_local_confirmed:
        st.success("Sensors are mutually consistent with a localized structural response.")
    else:
        st.success("All simulated sensor channels are within the sensor-health check limits.")
with h2:
    st.markdown("### Structural health")
    if "SUSPECTED" in sensor_structural_status or "ABOVE BASELINE" in sensor_structural_status:
        st.warning(sensor_structural_status)
    elif load == 0:
        st.info(sensor_structural_status)
    else:
        st.success(sensor_structural_status)

st.markdown("#### Independent sensor readings")
st.dataframe(
    sensor_health_df.style.format({"Expected": "{:.4f}", "Measured": "{:.4f}", "Residual (%)": "{:+.2f}", "Allowed Min": "{:.3f}", "Allowed Max": "{:.3f}"}),
    use_container_width=True,
    hide_index=True
)

resid_fig = go.Figure()
bar_colors = ["#DC2626" if label == "FAULT SUSPECTED" else ("#D97706" if abs(float(resid)) > SENSOR_DIAGNOSTIC_LIMIT else "#16A34A")
              for label, resid in zip(sensor_health_df["Sensor Health"], sensor_health_df["Residual (%)"].fillna(0))]
resid_fig.add_trace(go.Bar(
    x=sensor_health_df["Sensor"],
    y=sensor_health_df["Residual (%)"].fillna(0),
    marker_color=bar_colors,
    text=[f"{v:+.1f}%" for v in sensor_health_df["Residual (%)"].fillna(0)],
    textposition="outside",
    name="Sensor residual"
))
resid_fig.add_hline(y=SENSOR_DIAGNOSTIC_LIMIT, line_dash="dash", line_color="#D97706", annotation_text=f"+{SENSOR_DIAGNOSTIC_LIMIT:.0f}% demo check")
resid_fig.add_hline(y=-SENSOR_DIAGNOSTIC_LIMIT, line_dash="dash", line_color="#D97706", annotation_text=f"-{SENSOR_DIAGNOSTIC_LIMIT:.0f}% demo check")
resid_fig.update_layout(
    title="Sensor residual by channel (measured vs load/stiffness-adjusted expected)",
    xaxis_title="Sensor channel", yaxis_title="Residual (%)", template="plotly_white", height=390
)
st.plotly_chart(resid_fig, use_container_width=True)
st.info("**Recommended action:** " + sensor_action)
with st.expander("Sensor redundancy voting details"):
    vote_col1, vote_col2 = st.columns(2)
    vote_col1.metric("Left-side independent votes", f"{left_vote_count}/3")
    vote_col2.metric("Right-side independent votes", f"{right_vote_count}/3")
    vote_df = pd.DataFrame([
        {"Side": "Left", "Displacement D-L2 residual (%)": row_residual("D-L2"),
         "Strain SG-L residual (%)": row_residual("SG-L"), "Inclination I-L residual (%)": row_residual("I-L"),
         "Agreed modalities": left_vote_count, "Decision": "Possible local anomaly" if left_local_confirmed else "No 2-of-3 agreement"},
        {"Side": "Right", "Displacement D-R2 residual (%)": row_residual("D-R2"),
         "Strain SG-R residual (%)": row_residual("SG-R"), "Inclination I-R residual (%)": row_residual("I-R"),
         "Agreed modalities": right_vote_count, "Decision": "Possible local anomaly" if right_local_confirmed else "No 2-of-3 agreement"},
    ])
    st.dataframe(vote_df.style.format({c: "{:+.2f}" for c in vote_df.columns if "residual" in c.lower()}),
                 use_container_width=True, hide_index=True)
    st.caption("Demonstration rule: at least two independent measurement types on the same side must exceed the configured residual threshold in the same direction. This is a screening rule, not a validated engineering diagnosis.")
if structure == "🏢 Building" and structural_defect_side is not None:
    st.caption(
        f"Building local defect visual: {structural_defect_side.upper()} side, "
        f"display intensity {building_defect_severity}%. The red zone and local kink are deliberately exaggerated visual cues, not a validated building analysis."
    )

if test_mode == "Manual sensor test":
    st.info(f"Manual test: {manual_sensor_id} | Fault: {manual_fault_type} | Magnitude: {manual_fault_magnitude:.0f}% | Configured range: {manual_range_min} to {manual_range_max} {SENSOR_UNITS[manual_sensor_id]}" if manual_sensor_id else "Manual sensor test selected.")

st.caption(
    "Decision logic for this demonstration: an isolated outlier with normal peer channels is marked SENSOR FAULT SUSPECTED. "
    "A same-side displacement change corroborated by strain and inclination is marked LOCAL STRUCTURAL ANOMALY SUSPECTED. "
    "The threshold and operating ranges are editable demonstration settings, not manufacturer specifications or bridge safety limits."
)


# Sensor installation and calibration register (editable manual metadata)
st.markdown("## 6. Sensor Installation & Calibration Register")
st.caption("Enter the physical installation and calibration details for your sensors. In simulation mode these are user-entered records only; they do not prove that a sensor is physically installed. Records are held in this Streamlit session and can be exported as CSV.")

SENSOR_META = {
    "D-L1": ("Displacement", "Left side — near quarter span"),
    "D-L2": ("Displacement", "Left side — mid span"),
    "D-L3": ("Displacement", "Left side — near three-quarter span"),
    "D-R1": ("Displacement", "Right side — near quarter span"),
    "D-R2": ("Displacement", "Right side — mid span"),
    "D-R3": ("Displacement", "Right side — near three-quarter span"),
    "SG-L": ("Strain Gauge", "Left girder"),
    "SG-R": ("Strain Gauge", "Right girder"),
    "I-L": ("Inclinometer", "Left side"),
    "I-R": ("Inclinometer", "Right side"),
}
if "ssbt_sensor_registry" not in st.session_state:
    st.session_state.ssbt_sensor_registry = {
        sid: {
            "Sensor ID": sid,
            "Sensor Type": SENSOR_META[sid][0],
            "Location": SENSOR_META[sid][1],
            "Model / Serial No.": "Not entered",
            "Installation Date": "Not entered",
            "Last Calibration Date": "Not entered",
            "Next Calibration Due": "Not entered",
            "Calibration Result": "Not checked",
            "Notes": "",
        } for sid in SENSOR_IDS
    }
if "ssbt_calibration_history" not in st.session_state:
    st.session_state.ssbt_calibration_history = []

reg_sensor = st.selectbox("Select sensor to register / update", SENSOR_IDS, key="registry_sensor_select")
existing_record = st.session_state.ssbt_sensor_registry[reg_sensor]
today_default = dt.date.today()
def parse_saved_date(value, fallback):
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str) and value not in {"", "Not entered"}:
        try:
            return dt.date.fromisoformat(value)
        except ValueError:
            return fallback
    return fallback

with st.form("sensor_install_calibration_form"):
    reg_col1, reg_col2 = st.columns(2)
    with reg_col1:
        install_date = st.date_input(
            "Installation date", value=parse_saved_date(existing_record["Installation Date"], today_default),
            help="Enter the actual installation date for a physical prototype, or a clearly labelled demo date for simulation."
        )
        last_cal_date = st.date_input(
            "Last calibration date", value=parse_saved_date(existing_record["Last Calibration Date"], today_default)
        )
        next_cal_date = st.date_input(
            "Next calibration due", value=parse_saved_date(existing_record["Next Calibration Due"], today_default + dt.timedelta(days=180))
        )
    with reg_col2:
        sensor_model = st.text_input("Sensor model / serial number", value="" if existing_record["Model / Serial No."] == "Not entered" else existing_record["Model / Serial No."])
        calibration_result = st.selectbox(
            "Calibration result", ["Not checked", "Passed", "Recalibration required", "Sensor replaced"],
            index=["Not checked", "Passed", "Recalibration required", "Sensor replaced"].index(existing_record["Calibration Result"])
            if existing_record["Calibration Result"] in ["Not checked", "Passed", "Recalibration required", "Sensor replaced"] else 0
        )
        calibration_notes = st.text_input("Calibration / maintenance notes", value=existing_record["Notes"])
    save_record = st.form_submit_button("Save sensor installation / calibration record", type="primary")

if save_record:
    if install_date > last_cal_date:
        st.error("Installation date cannot be later than the last calibration date. Please correct the dates.")
    elif next_cal_date < last_cal_date:
        st.error("Next calibration due date cannot be earlier than the last calibration date. Please correct the dates.")
    else:
        saved = {
            "Sensor ID": reg_sensor,
            "Sensor Type": SENSOR_META[reg_sensor][0],
            "Location": SENSOR_META[reg_sensor][1],
            "Model / Serial No.": sensor_model.strip() or "Not entered",
            "Installation Date": install_date.isoformat(),
            "Last Calibration Date": last_cal_date.isoformat(),
            "Next Calibration Due": next_cal_date.isoformat(),
            "Calibration Result": calibration_result,
            "Notes": calibration_notes.strip(),
        }
        st.session_state.ssbt_sensor_registry[reg_sensor] = saved
        st.session_state.ssbt_calibration_history.append({
            "Recorded At (IST)": dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).isoformat(timespec="seconds"),
            "Sensor ID": reg_sensor,
            "Installation Date": install_date.isoformat(),
            "Calibration Date": last_cal_date.isoformat(),
            "Next Due": next_cal_date.isoformat(),
            "Result": calibration_result,
            "Notes": calibration_notes.strip(),
        })
        st.success(f"Saved installation / calibration details for {reg_sensor}.")

registry_df = pd.DataFrame(list(st.session_state.ssbt_sensor_registry.values()))
if not registry_df.empty:
    registry_df["Due Status"] = registry_df["Next Calibration Due"].apply(
        lambda value: "NOT ENTERED" if value == "Not entered" else
        ("CALIBRATION DUE" if dt.date.fromisoformat(value) <= today_default else "UP TO DATE")
    )
    st.dataframe(registry_df, use_container_width=True, hide_index=True)
    st.download_button(
        "⬇️ Download Sensor Register CSV",
        data=registry_df.to_csv(index=False).encode("utf-8"),
        file_name="SSBT_Sensor_Installation_Register.csv",
        mime="text/csv"
    )

history_registry_df = pd.DataFrame(st.session_state.ssbt_calibration_history)
st.markdown("### Calibration history log")
if history_registry_df.empty:
    st.info("No calibration history has been saved yet. Select a sensor above and save its dates and calibration result to create the first record.")
else:
    st.dataframe(history_registry_df, use_container_width=True, hide_index=True)
    st.download_button(
        "⬇️ Download Calibration History CSV",
        data=history_registry_df.to_csv(index=False).encode("utf-8"),
        file_name="SSBT_Calibration_History.csv",
        mime="text/csv"
    )


sensor_csv = sensor_health_df.to_csv(index=False).encode("utf-8")
st.download_button(
    "⬇️ Download Sensor Health Test CSV",
    data=sensor_csv,
    file_name="SSBT_Sensor_Health_Test.csv",
    mime="text/csv"
)

# Deflection comparison
st.markdown("## 7. SSBT Detection & Response")
r1,r2,r3=st.columns(3)
r1.metric("Transferred baseline",f"{expected:.4f} mm")
r2.metric("Current simulated response",f"{current:.4f} mm")
r3.metric("Detection threshold",f"{THRESHOLD:.1f}%")
response_fig=go.Figure()
response_fig.add_trace(go.Bar(x=["Transferred baseline","Current response"],y=[expected,current],
    text=[f"{expected:.3f} mm",f"{current:.3f} mm"],textposition="outside",
    marker_color=["#16A34A","#DC2626"]))
response_fig.update_layout(title="SSBT Baseline Comparison",yaxis_title="Deflection (mm)",
    template="plotly_white",height=370)
st.plotly_chart(response_fig,use_container_width=True)

# History
st.markdown("## 8. Monitoring History")
history_df=pd.DataFrame(st.session_state.history)
if not history_df.empty:
    st.dataframe(history_df,use_container_width=True,hide_index=True)
    hist_fig=go.Figure()
    hist_fig.add_trace(go.Scatter(x=history_df["Reading"],y=history_df["Deviation (%)"],
        mode="lines+markers",name="Deviation"))
    hist_fig.add_hline(y=THRESHOLD,line_dash="dash",line_color="red",
        annotation_text="5% alert threshold")
    hist_fig.update_layout(title="Deviation History",xaxis_title="Reading",
        yaxis_title="Deviation (%)",template="plotly_white",height=370)
    st.plotly_chart(hist_fig,use_container_width=True)
    csv=history_df.to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Download Monitoring History CSV",data=csv,
        file_name="SSBT_Monitoring_Report.csv",mime="text/csv")
else:
    st.write("Change the controls to start collecting demo history.")

# Advanced research modules: temperature compensation, adaptive baseline and simplified FEM response.
st.markdown("## 9. Advanced SSBT Research Modules")
tab_temp, tab_adapt, tab_redundancy, tab_fem = st.tabs([
    "Temperature Compensation", "Adaptive Baseline", "Sensor Redundancy", "FEM Stress & Strain"
])

with tab_temp:
    st.markdown("### Environmental response compensation")
    st.write(
        "A uniform temperature change mainly causes thermal expansion/contraction, while a temperature difference through the beam depth can create curvature. "
        "This simplified illustration separates the temperature-gradient contribution from the mechanical deflection."
    )
    t1, t2, t3, t4 = st.columns(4)
    t1.metric("Ambient temperature", f"{ambient_temperature_c:.0f} °C")
    t2.metric("Top-bottom gradient", f"{temperature_gradient_c:+.0f} °C")
    t3.metric("Thermal curvature deflection", f"{thermal_deflection_mm:+.4f} mm")
    t4.metric("Uniform axial expansion", f"{thermal_axial_expansion_mm:+.4f} mm")
    temperature_df = pd.DataFrame([
        {"Quantity": "Mechanical deflection", "Value (mm)": mechanical_current, "Meaning": "Load/stiffness response"},
        {"Quantity": "Thermal gradient contribution", "Value (mm)": thermal_deflection_mm, "Meaning": "Illustrative through-depth thermal curvature"},
        {"Quantity": "Raw combined response", "Value (mm)": raw_observed_response, "Meaning": "Mechanical + thermal gradient"},
        {"Quantity": "After temperature compensation", "Value (mm)": current, "Meaning": "Thermal contribution removed"},
    ])
    st.dataframe(temperature_df, use_container_width=True, hide_index=True)
    temp_fig = go.Figure()
    temp_fig.add_trace(go.Bar(x=temperature_df["Quantity"], y=temperature_df["Value (mm)"],
                              marker_color=["#2563EB", "#D97706", "#DC2626", "#16A34A"]))
    temp_fig.update_layout(title="Mechanical and temperature-related response separation",
                           yaxis_title="Deflection contribution (mm)", template="plotly_white", height=390)
    st.plotly_chart(temp_fig, use_container_width=True)
    st.caption(
        f"Illustrative assumptions: α = {THERMAL_ALPHA_PER_C:.1e}/°C, beam depth = {BEAM_DEPTH_M:.3f} m, span = {BEAM_LENGTH_M:.2f} m, reference temperature = {temperature_reference_c:.0f} °C. "
        "Actual thermal correction requires material-specific coefficients, sensor placement, temperature gradients and validated structural modelling."
    )

with tab_adapt:
    st.markdown("### Controlled adaptive baseline updating")
    st.write(
        "The baseline may be updated gradually only when a validated healthy sample set is available. "
        "Updates are frozen when structural abnormality, sensor faults, missing data or strong thermal gradients are present."
    )
    ab1, ab2, ab3 = st.columns(3)
    ab1.metric("Current adaptive baseline", f"{ACTIVE_BASELINE:.4f} mm")
    ab2.metric("Baseline version", str(st.session_state.ssbt_baseline_version))
    ab3.metric("Update gain", "10%")
    sample_count = st.slider("Simulated validated healthy samples", min_value=30, max_value=500, value=100, step=10,
                             key="adaptive_sample_count")
    candidate_bias_pct = st.slider("Simulated candidate sample bias (%)", min_value=-5, max_value=5, value=0, step=1,
                                   key="adaptive_candidate_bias")
    rng_adapt = np.random.default_rng(8128 + int(sample_count) + int(candidate_bias_pct) * 100)
    candidate_samples = rng_adapt.normal(
        loc=ACTIVE_BASELINE * (1.0 + candidate_bias_pct / 100.0),
        scale=0.0402,
        size=int(sample_count)
    )
    candidate_mean = float(np.mean(candidate_samples))
    candidate_sd = float(np.std(candidate_samples, ddof=1)) if len(candidate_samples) > 1 else 0.0
    aa1, aa2 = st.columns(2)
    aa1.metric("Candidate normalized sample mean", f"{candidate_mean:.4f} mm")
    aa2.metric("Sample standard deviation", f"{candidate_sd:.4f} mm")

    freeze_reasons = []
    if load <= 0:
        freeze_reasons.append("No applied load: response cannot be assessed.")
    if stiffness < 95 or status != "NORMAL":
        freeze_reasons.append("Current structural response is not in the healthy reference condition (requires stiffness ≥95% and NORMAL status).")
    if isolated_fault_sensors or missing_sensors or multiple_unconfirmed_channels:
        freeze_reasons.append("Sensor fault, missing data or unresolved channel anomalies are present.")
    if left_local_confirmed or right_local_confirmed:
        freeze_reasons.append("A localized structural anomaly is suspected.")
    if abs(float(temperature_gradient_c)) > 2:
        freeze_reasons.append("Temperature gradient is too large for this simplified update demonstration; compensate/verify first.")
    candidate_shift_pct = abs(candidate_mean - ACTIVE_BASELINE) / max(abs(ACTIVE_BASELINE), 1e-9) * 100.0
    if candidate_shift_pct > 3.0:
        freeze_reasons.append("Candidate baseline differs by more than 3%; require engineering review rather than automatic update.")

    if freeze_reasons:
        st.warning("BASELINE UPDATE FROZEN — " + " ".join(freeze_reasons))
    else:
        st.success("UPDATE ELIGIBLE — simulated health checks passed. A controlled update still requires the user to approve it.")
    st.caption("This module uses a reproducible synthetic sample set. It is a demonstration of a guarded update policy, not an automatic real-structure baseline update.")
    update_cols = st.columns(2)
    with update_cols[0]:
        if st.button("Apply controlled baseline update", type="primary", disabled=bool(freeze_reasons), key="apply_adaptive_baseline"):
            update_gain = 0.10
            old_value = float(st.session_state.ssbt_adaptive_baseline_mm)
            new_value = old_value + update_gain * (candidate_mean - old_value)
            st.session_state.ssbt_adaptive_baseline_mm = float(new_value)
            st.session_state.ssbt_baseline_version += 1
            st.session_state.ssbt_adaptive_history.append({
                "Recorded At (IST)": dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).isoformat(timespec="seconds"),
                "Version": int(st.session_state.ssbt_baseline_version),
                "Previous baseline (mm)": old_value,
                "Candidate mean (mm)": candidate_mean,
                "Updated baseline (mm)": float(new_value),
                "Sample count": int(sample_count),
                "Update gain": update_gain,
                "Candidate bias (%)": int(candidate_bias_pct),
            })
            st.success(f"Baseline updated from {old_value:.4f} mm to {new_value:.4f} mm.")
            st.rerun()
    with update_cols[1]:
        if st.button("Reset adaptive baseline to commissioning value", key="reset_adaptive_baseline"):
            st.session_state.ssbt_adaptive_baseline_mm = BASELINE
            st.session_state.ssbt_baseline_version = 1
            st.session_state.ssbt_adaptive_history = []
            st.rerun()
    adaptive_history_df = pd.DataFrame(st.session_state.ssbt_adaptive_history)
    if adaptive_history_df.empty:
        st.info("No adaptive baseline updates recorded in this session.")
    else:
        st.dataframe(adaptive_history_df, use_container_width=True, hide_index=True)
        st.download_button("Download adaptive baseline history CSV",
                           data=adaptive_history_df.to_csv(index=False).encode("utf-8"),
                           file_name="SSBT_Adaptive_Baseline_History.csv", mime="text/csv")

with tab_redundancy:
    st.markdown("### Independent sensor redundancy and voting")
    st.write(
        "Sensor residuals are normalized by their own expected values, so displacement, strain and inclination are not compared in raw units. "
        "A localized event is flagged when at least two of three independent measurement types on the same side show a threshold-exceeding residual in the same direction."
    )
    red1, red2 = st.columns(2)
    red1.metric("Left-side votes", f"{left_vote_count}/3")
    red2.metric("Right-side votes", f"{right_vote_count}/3")
    redundancy_df = pd.DataFrame([
        {"Side": "Left", "Displacement residual (%)": row_residual("D-L2"),
         "Strain residual (%)": row_residual("SG-L"), "Inclination residual (%)": row_residual("I-L"),
         "Votes": f"{left_vote_count}/3", "Result": "LOCAL ANOMALY SUSPECTED" if left_local_confirmed else "NO MAJORITY"},
        {"Side": "Right", "Displacement residual (%)": row_residual("D-R2"),
         "Strain residual (%)": row_residual("SG-R"), "Inclination residual (%)": row_residual("I-R"),
         "Votes": f"{right_vote_count}/3", "Result": "LOCAL ANOMALY SUSPECTED" if right_local_confirmed else "NO MAJORITY"},
    ])
    st.dataframe(redundancy_df.style.format({"Displacement residual (%)": "{:+.2f}",
                                               "Strain residual (%)": "{:+.2f}",
                                               "Inclination residual (%)": "{:+.2f}"}),
                 use_container_width=True, hide_index=True)
    st.info("An isolated sensor fault should produce one-channel disagreement. A localized structural response should be corroborated by independent measurement types. If evidence is insufficient, the dashboard must report uncertainty rather than force a diagnosis.")

with tab_fem:
    st.markdown("### Simplified Euler–Bernoulli beam FEM — displacement, stress and strain")
    st.write(
        "This module solves the simplified cantilever using 2-DOF Euler–Bernoulli beam elements. "
        "Bending moment is recovered from section equilibrium; bending stress and strain are then calculated from the section properties. "
        "This remains a reference beam model, not a complete bridge or building FEM model."
    )
    mesh_elements = st.select_slider("Beam FEM elements", options=[2, 4, 8, 10, 20], value=10, key="beam_fem_elements")

    def solve_cantilever_beam_fem(element_count, applied_force_n, youngs_modulus_pa):
        """Solve a cantilever beam with Euler-Bernoulli elements and a tip point load."""
        n = int(element_count)
        le = BEAM_LENGTH_M / n
        total_dofs = 2 * (n + 1)
        global_k = np.zeros((total_dofs, total_dofs), dtype=float)
        load_vector = np.zeros(total_dofs, dtype=float)
        ke_base = youngs_modulus_pa * BEAM_I_M4 / le**3
        ke = ke_base * np.array([
            [12, 6*le, -12, 6*le],
            [6*le, 4*le**2, -6*le, 2*le**2],
            [-12, -6*le, 12, -6*le],
            [6*le, 2*le**2, -6*le, 4*le**2],
        ], dtype=float)
        for e in range(n):
            dofs = [2*e, 2*e+1, 2*(e+1), 2*(e+1)+1]
            global_k[np.ix_(dofs, dofs)] += ke
        load_vector[-2] = float(applied_force_n)
        fixed_dofs = [0, 1]
        free_dofs = [d for d in range(total_dofs) if d not in fixed_dofs]
        displacement = np.zeros(total_dofs, dtype=float)
        if applied_force_n > 0:
            displacement[free_dofs] = np.linalg.solve(
                global_k[np.ix_(free_dofs, free_dofs)], load_vector[free_dofs]
            )
        x_samples, v_samples = [], []
        xi_values = np.linspace(0.0, 1.0, 16)
        for e in range(n):
            ue = displacement[[2*e, 2*e+1, 2*(e+1), 2*(e+1)+1]]
            for j, xi in enumerate(xi_values):
                if e > 0 and j == 0:
                    continue
                n1 = 1 - 3*xi**2 + 2*xi**3
                n2 = le * (xi - 2*xi**2 + xi**3)
                n3 = 3*xi**2 - 2*xi**3
                n4 = le * (-xi**2 + xi**3)
                v = n1*ue[0] + n2*ue[1] + n3*ue[2] + n4*ue[3]
                x_samples.append(e*le + xi*le)
                v_samples.append(v)
        return np.asarray(x_samples), np.asarray(v_samples), float(displacement[-2])

    force_n = float(load)
    effective_e_pa = BEAM_E_PA * (float(stiffness) / 100.0)
    fem_x, fem_v_m, fem_tip_m = solve_cantilever_beam_fem(mesh_elements, force_n, effective_e_pa)
    moment_nm = force_n * (BEAM_LENGTH_M - fem_x)
    stress_pa = moment_nm * BEAM_C_M / BEAM_I_M4
    strain_micro = stress_pa / effective_e_pa * 1e6
    analytical_tip_mm = (force_n * BEAM_LENGTH_M**3 / (3.0 * effective_e_pa * BEAM_I_M4)) * 1000.0
    fem_tip_mm = fem_tip_m * 1000.0
    fem_error_pct = abs(fem_tip_mm - analytical_tip_mm) / max(abs(analytical_tip_mm), 1e-12) * 100.0 if force_n > 0 else 0.0

    mesh_rows = []
    for n_elem in [2, 4, 8, 10, 20]:
        _, _, tip_value_m = solve_cantilever_beam_fem(n_elem, force_n, effective_e_pa)
        tip_value_mm = tip_value_m * 1000.0
        mesh_error = abs(tip_value_mm - analytical_tip_mm) / max(abs(analytical_tip_mm), 1e-12) * 100.0 if force_n > 0 else 0.0
        mesh_rows.append({"Elements": n_elem, "FEM tip deflection (mm)": tip_value_mm,
                          "Analytical deflection (mm)": analytical_tip_mm, "Relative error (%)": mesh_error})
    mesh_df = pd.DataFrame(mesh_rows)
    st.markdown("#### FEM mesh-size comparison")
    st.dataframe(mesh_df.style.format({"FEM tip deflection (mm)": "{:.8f}",
                                       "Analytical deflection (mm)": "{:.8f}",
                                       "Relative error (%)": "{:.3e}"}),
                 use_container_width=True, hide_index=True)

    fem_metrics = st.columns(5)
    fem_metrics[0].metric("Applied force", f"{force_n:.0f} N")
    fem_metrics[1].metric("Effective E", f"{effective_e_pa/1e9:.2f} GPa")
    fem_metrics[2].metric("Max bending moment", f"{np.max(moment_nm):.2f} N·m")
    fem_metrics[3].metric("Max bending stress", f"{np.max(stress_pa)/1e6:.3f} MPa")
    fem_metrics[4].metric("Max bending strain", f"{np.max(strain_micro):.1f} µε")

    fem_fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.10,
                            subplot_titles=("Bending moment", "Bending stress", "Bending strain"))
    fem_fig.add_trace(go.Scatter(x=fem_x, y=moment_nm, mode="lines", name="Moment (N·m)"), row=1, col=1)
    fem_fig.add_trace(go.Scatter(x=fem_x, y=stress_pa/1e6, mode="lines", name="Stress (MPa)"), row=2, col=1)
    fem_fig.add_trace(go.Scatter(x=fem_x, y=strain_micro, mode="lines", name="Strain (µε)"), row=3, col=1)
    fem_fig.update_xaxes(title_text="Distance from fixed support (m)", row=3, col=1)
    fem_fig.update_yaxes(title_text="N·m", row=1, col=1)
    fem_fig.update_yaxes(title_text="MPa", row=2, col=1)
    fem_fig.update_yaxes(title_text="µε", row=3, col=1)
    fem_fig.update_layout(title="FEM beam internal response distribution", height=760, template="plotly_white")
    st.plotly_chart(fem_fig, use_container_width=True)

    def_fig = go.Figure()
    def_fig.add_trace(go.Scatter(x=fem_x, y=fem_v_m*1000.0, mode="lines+markers", name="FEM displacement"))
    def_fig.update_layout(title="FEM cantilever deflection shape", xaxis_title="Distance from fixed support (m)",
                          yaxis_title="Deflection (mm)", template="plotly_white", height=360)
    st.plotly_chart(def_fig, use_container_width=True)
    d1, d2, d3 = st.columns(3)
    d1.metric("FEM free-end deflection", f"{fem_tip_mm:.6f} mm")
    d2.metric("Analytical free-end deflection", f"{analytical_tip_mm:.6f} mm")
    d3.metric("FEM vs analytical error", f"{fem_error_pct:.3e}%")
    st.caption(
        f"Assumptions: L={BEAM_LENGTH_M:.2f} m, E={effective_e_pa/1e9:.2f} GPa after the selected stiffness scaling, "
        f"I={BEAM_I_M4:.3e} m⁴, rectangular section {BEAM_WIDTH_M:.2f} m × {BEAM_DEPTH_M:.2f} m, "
        f"{mesh_elements} Euler–Bernoulli beam elements and a tip load of {force_n:.0f} N. "
        "Stress is recovered from M·c/I and strain from stress/E. This is a simplified beam FEM demonstration, not a full bridge or building analysis."
    )

with st.expander("About this simulation and its limitations"):
    st.write("""
    - The Bridge option uses the notebook-derived stylized 3D cable-stayed bridge visualization; the Building option is a Burj Khalifa-inspired stepped skyscraper scene with illustrative lateral sway. Building mode includes an independent left/right local-defect visual control and highlighted defect zone.
    - Bridge and building deformation is a visual indicator with a deliberately selected display scale; at 100% stiffness it remains very small under normal loads, while reduced stiffness increases the visible response. It is not a physical prediction.
    - Sensor values are synthetic simulated readings; no physical sensors are connected.
    - Sensor fault and one-side structural-defect scenarios are controlled software injections for testing the diagnostic logic.
    - Manual sensor test mode lets the user select one channel, choose a fault type, set a magnitude or exact measured value, and edit the demonstration operating range.
    - Installation and calibration records are manually entered metadata held in session state and can be exported; they are not proof of physical installation and are not permanently stored without a database.
    - The isolated-sensor versus corroborated-structure decision uses a signed 2-of-3 independent-modality screening rule.
    - The With vs Without Baseline Transfer experiment uses identical synthetic readings across several load and stiffness conditions; its false-alarm and missed-detection rates are conditional simulation results, not field accuracy.
    - Temperature compensation and adaptive baseline updating use simplified, explicitly stated assumptions and synthetic samples.
    - The stress/strain charts use a simplified cantilever beam FEM and section-recovery model, not a validated bridge or building FEM model. Real deployment requires sensor-specific calibration, material-specific thermal coefficients, validated structural models and engineering review.
    - The numerical calibration example is based on the simplified cantilever-beam simulation in the notebook, not a validated finite-element model of either displayed structure.
    - The NORMAL / ABNORMAL label is a demonstration of the selected 5% response-deviation rule, not a real-world bridge safety certification or structural diagnosis.
    """)

st.markdown("---")
st.caption("SSBT Digital Twin Demo | Academic simulation prototype – not for real bridge safety decisions.")
