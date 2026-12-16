
import streamlit as st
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
    st.markdown("1. Choose **Bridge** or **Building** in the sidebar.\n2. Adjust **Applied Load (%)** and **Structural Stiffness (%)**.\n3. Select a **Sensor / structural test scenario** to inject a synthetic sensor fault or one-side structural response.\n4. Observe the 3D model, sensor-health table and structural-health status.\n5. Review monitoring history and download the CSV reports.")

# Controls
with st.sidebar:
    st.title("🎛️ Simulation Controls")
    structure = st.radio("Choose Structure", ["🌉 Bridge", "🏢 Building"], index=0)
    load_pct = st.slider("Applied Load (%)", min_value=0, max_value=100, value=25, step=5)
    load = int(load_pct * 20)  # 100% demo load = 2000 N
    stiffness = st.slider("Structural Stiffness (%)", min_value=5, max_value=100, value=100, step=5)
    test_scenario = st.selectbox(
        "Sensor / structural test scenario",
        [
            "Normal operation",
            "Single sensor spike (D-L2)",
            "Single sensor drift (D-L2)",
            "Localized structural defect (left side)",
            "Localized structural defect (right side)",
        ],
        index=0,
        help="Select a synthetic test case to verify whether the dashboard separates an isolated sensor fault from a corroborated one-side structural response."
    )
    st.markdown("---")
    st.caption("Stiffness slider minimum is 5% (zero stiffness means loss of structural stability and is not represented as an ordinary operating condition). At 100% stiffness, the structure is intact: applied load causes only a small normal deflection. Lower stiffness increases deflection under the same load.")
    st.caption("The selected sensor / defect scenario changes synthetic test data only; no physical sensors are connected.")

# SSBT calculation (same simple load-adjusted comparison used in notebook)
expected = BASELINE * load / 500.0
current = expected * 100.0 / stiffness if load > 0 else 0.0
deviation = abs(current - expected) / expected * 100.0 if load > 0 and expected else 0.0
status = "NO LOAD - NOT ASSESSED" if load == 0 else ("ABNORMAL" if deviation > THRESHOLD else "NORMAL")

# Persistent demo history (records on each distinct slider/preset state)
if "history" not in st.session_state:
    st.session_state.history = []
if "last_state" not in st.session_state:
    st.session_state.last_state = None
state = (structure, int(load_pct), int(load), int(stiffness), test_scenario)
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
    local_side = None
    if test_scenario == "Localized structural defect (left side)" and load > 0:
        local_amp = 0.55 * (load / 2000.0) * (100.0 / stiffness)
        local_side = "left"
    elif test_scenario == "Localized structural defect (right side)" and load > 0:
        local_amp = 0.55 * (load / 2000.0) * (100.0 / stiffness)
        local_side = "right"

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

    def offset(z):
        return sway_max * (z / total_h) ** 2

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
        # Slab as a sheared quadrilateral mesh (front and rear edges follow sway).
        corners_x = [dx0-half, dx0+half, dx0+half, dx0-half,
                     dx1-half, dx1+half, dx1+half, dx1-half]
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
            x=[dx0-half*0.82,dx0+half*0.82,dx1+half*0.82,dx1-half*0.82],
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
            xvals.append(offset(z)+side*half)
            yvals.append(-half*0.72)
        add_line(xvals,yvals,zvals,"#E8EEF2",7)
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
stage3.metric("Operation baseline at current load", f"{expected:.4f} mm")
st.info("The construction model baseline is calibrated using a simulated commissioning measurement. The transferred baseline is then adjusted for the current applied load before comparison.")

# Sensors
st.markdown("## 3. S1–S6 Sensor Monitoring")
shape = np.sin(np.pi*SENSOR_X/100)
baseline_sensor = BASELINE*shape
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
st.markdown("## 4. Sensor Health vs Structural Health Verification")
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
left_disp_expected = BASELINE * load_factor_local * profile_local * stiffness_factor_local
right_disp_expected = BASELINE * load_factor_local * profile_local * stiffness_factor_local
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
if load > 0 and test_scenario == "Localized structural defect (left side)":
    left_disp_measured[1] = left_disp_expected[1] * 1.35
    left_strain_measured = left_strain_expected * 1.30
    left_tilt_measured = left_tilt_expected * 1.25
elif load > 0 and test_scenario == "Localized structural defect (right side)":
    right_disp_measured[1] = right_disp_expected[1] * 1.35
    right_strain_measured = right_strain_expected * 1.30
    right_tilt_measured = right_tilt_expected * 1.25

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
SENSOR_DIAGNOSTIC_LIMIT = 10.0  # Demonstration threshold only; not a field alarm limit.
sensor_health_df["Residual (%)"] = sensor_health_df["Residual (%)"].round(2)

# Determine whether a local response is corroborated by different sensor types.
def row_residual(sensor_id):
    match = sensor_health_df.loc[sensor_health_df["Sensor"] == sensor_id, "Residual (%)"]
    return float(match.iloc[0]) if not match.empty and pd.notna(match.iloc[0]) else 0.0

left_local_residuals = [row_residual("D-L2"), row_residual("SG-L"), row_residual("I-L")]
right_local_residuals = [row_residual("D-R2"), row_residual("SG-R"), row_residual("I-R")]
left_local_confirmed = load > 0 and all(v > SENSOR_DIAGNOSTIC_LIMIT for v in left_local_residuals)
right_local_confirmed = load > 0 and all(v > SENSOR_DIAGNOSTIC_LIMIT for v in right_local_residuals)

# A single displacement channel that disagrees with same-location independent channels
# and neighbouring displacement channels is a suspected sensor fault, not a confirmed defect.
left_neighbours_ok = abs(row_residual("D-L1")) <= SENSOR_DIAGNOSTIC_LIMIT and abs(row_residual("D-L3")) <= SENSOR_DIAGNOSTIC_LIMIT
right_neighbours_ok = abs(row_residual("D-R1")) <= SENSOR_DIAGNOSTIC_LIMIT and abs(row_residual("D-R3")) <= SENSOR_DIAGNOSTIC_LIMIT
left_independent_ok = abs(row_residual("SG-L")) <= SENSOR_DIAGNOSTIC_LIMIT and abs(row_residual("I-L")) <= SENSOR_DIAGNOSTIC_LIMIT
right_independent_ok = abs(row_residual("SG-R")) <= SENSOR_DIAGNOSTIC_LIMIT and abs(row_residual("I-R")) <= SENSOR_DIAGNOSTIC_LIMIT
isolated_fault_sensors = []
if load > 0 and abs(row_residual("D-L2")) > SENSOR_DIAGNOSTIC_LIMIT and left_neighbours_ok and left_independent_ok and not left_local_confirmed:
    isolated_fault_sensors.append("D-L2")
if load > 0 and abs(row_residual("D-R2")) > SENSOR_DIAGNOSTIC_LIMIT and right_neighbours_ok and right_independent_ok and not right_local_confirmed:
    isolated_fault_sensors.append("D-R2")

# Assign channel health separately from structural condition.
health_labels = []
for row in sensor_rows:
    sid = row["Sensor"]
    residual = row["Residual (%)"]
    if load == 0:
        label = "NOT ASSESSED"
    elif (sid in isolated_fault_sensors):
        label = "FAULT SUSPECTED"
    elif ((sid in {"D-L2", "SG-L", "I-L"} and left_local_confirmed) or
          (sid in {"D-R2", "SG-R", "I-R"} and right_local_confirmed)):
        label = "HEALTHY — RESPONSE CORROBORATED"
    else:
        label = "HEALTHY"
    health_labels.append(label)
sensor_health_df["Sensor Health"] = health_labels

if load == 0:
    sensor_structural_status = "NO LOAD — NOT ASSESSED"
    sensor_action = "Apply a non-zero test load before assessing sensor response or structural behaviour."
elif left_local_confirmed:
    sensor_structural_status = "LOCAL STRUCTURAL ANOMALY SUSPECTED — LEFT SIDE"
    sensor_action = "Several independent left-side measurements agree. Flag the local response for engineering review; do not label it as a sensor fault solely because the right side is normal."
elif right_local_confirmed:
    sensor_structural_status = "LOCAL STRUCTURAL ANOMALY SUSPECTED — RIGHT SIDE"
    sensor_action = "Several independent right-side measurements agree. Flag the local response for engineering review; do not label it as a sensor fault solely because the left side is normal."
elif isolated_fault_sensors:
    sensor_structural_status = "SENSOR FAULT SUSPECTED — STRUCTURAL DEFECT NOT CONFIRMED"
    sensor_action = "Temporarily mark the isolated channel as suspect, check its wiring and calibration, and verify it with an independent instrument before using it for structural decisions."
elif status == "ABNORMAL":
    sensor_structural_status = "GLOBAL STRUCTURAL RESPONSE ABOVE BASELINE"
    sensor_action = "The response is elevated consistently with the selected reduced stiffness. Review the global structural response; the synthetic channels themselves do not indicate an isolated sensor fault."
else:
    sensor_structural_status = "NORMAL — NO SIMULATED FAULT DETECTED"
    sensor_action = "Continue routine simulated monitoring and periodically verify calibration and data quality."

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
    sensor_health_df.style.format({"Expected": "{:.4f}", "Measured": "{:.4f}", "Residual (%)": "{:+.2f}"}),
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
resid_fig.add_hline(y=SENSOR_DIAGNOSTIC_LIMIT, line_dash="dash", line_color="#D97706", annotation_text="+10% demo check")
resid_fig.add_hline(y=-SENSOR_DIAGNOSTIC_LIMIT, line_dash="dash", line_color="#D97706", annotation_text="-10% demo check")
resid_fig.update_layout(
    title="Sensor residual by channel (measured vs load/stiffness-adjusted expected)",
    xaxis_title="Sensor channel", yaxis_title="Residual (%)", template="plotly_white", height=390
)
st.plotly_chart(resid_fig, use_container_width=True)
st.info("**Recommended action:** " + sensor_action)
if structure == "🏢 Building" and test_scenario.startswith("Localized structural defect"):
    st.caption("The selected one-side defect is injected into the diagnostic sensor data. The Building 3D scene continues to show its global illustrative sway; local building-defect geometry is not modelled in this version.")

st.caption(
    "Decision logic for this demonstration: an isolated outlier with normal neighbouring and independent channels is marked SENSOR FAULT SUSPECTED. "
    "A local displacement change corroborated by strain and inclination on the same side is marked LOCAL STRUCTURAL ANOMALY SUSPECTED. "
    "The 10% sensor check is an illustrative software threshold, not a real sensor specification or bridge safety limit."
)

sensor_csv = sensor_health_df.to_csv(index=False).encode("utf-8")
st.download_button(
    "⬇️ Download Sensor Health Test CSV",
    data=sensor_csv,
    file_name="SSBT_Sensor_Health_Test.csv",
    mime="text/csv"
)

# Deflection comparison
st.markdown("## 5. SSBT Detection & Response")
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
st.markdown("## 6. Monitoring History")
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

with st.expander("About this simulation and its limitations"):
    st.write("""
    - The Bridge option uses the notebook-derived stylized 3D cable-stayed bridge visualization; the Building option is a Burj Khalifa-inspired stepped skyscraper scene with illustrative lateral sway.
    - Bridge and building deformation is a visual indicator with a deliberately selected display scale; at 100% stiffness it remains very small under normal loads, while reduced stiffness increases the visible response. It is not a physical prediction.
    - Sensor values are synthetic simulated readings; no physical sensors are connected.
    - Sensor fault and one-side structural-defect scenarios are controlled software injections for testing the diagnostic logic.
    - The isolated-sensor versus corroborated-structure decision is a demonstration rule; real deployment requires sensor-specific calibration, redundancy design, validated structural models and engineering review.
    - The numerical calibration example is based on the simplified cantilever-beam simulation in the notebook, not a validated finite-element model of either displayed structure.
    - The NORMAL / ABNORMAL label is a demonstration of the selected 5% response-deviation rule, not a real-world bridge safety certification or structural diagnosis.
    """)

st.markdown("---")
st.caption("SSBT Digital Twin Demo | Academic simulation prototype – not for real bridge safety decisions.")
