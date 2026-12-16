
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
    st.markdown("1. Choose **Bridge** or **Building** in the sidebar.\n2. Adjust **Applied Load (%)** and **Structural Stiffness (%)**. At 100% stiffness, normal load produces only a small expected bend.\n3. Observe the illustrative 3D deformation and S1–S6 simulated readings.\n4. Compare the transferred baseline with the current simulated response.\n5. Review monitoring history and download its CSV.")

# Controls
with st.sidebar:
    st.title("🎛️ Simulation Controls")
    structure = st.radio("Choose Structure", ["🌉 Bridge", "🏢 Building"], index=0)
    load_pct = st.slider("Applied Load (%)", min_value=0, max_value=100, value=25, step=5)
    load = int(load_pct * 20)  # 100% demo load = 2000 N
    stiffness = st.slider("Structural Stiffness (%)", min_value=10, max_value=100, value=100, step=5)
    st.markdown("---")
    st.caption("At 100% stiffness, the structure is intact: applied load causes only a small normal deflection. Lower stiffness increases deflection under the same load.")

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
state = (structure, int(load_pct), int(load), int(stiffness))
if state != st.session_state.last_state:
    st.session_state.history.append({
        "Reading": len(st.session_state.history) + 1,
        "Structure": structure,
        "Load (%)": int(load_pct),
        "Load (N)": int(load),
        "Stiffness (%)": int(stiffness),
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
    Z = np.tile(deck,(len(y),1))
    fig = go.Figure()

    sx,sy = np.meshgrid(np.linspace(-15,115,25),np.linspace(-35,35,25))
    fig.add_trace(go.Surface(x=sx,y=sy,z=np.zeros_like(sx)-2,
        colorscale=[[0,"#075985"],[1,"#38BDF8"]],showscale=False,opacity=0.95,hoverinfo="skip"))

    for side in [-1,1]:
        add_box(fig,50,side*20,-1.8,110,9,0.5,"#287A35")

    fig.add_trace(go.Surface(x=X,y=Y,z=Z,colorscale=[[0,"#30343B"],[1,"#555B64"]],
        showscale=False,hoverinfo="skip"))

    for lane in [-4.5,0,4.5]:
        fig.add_trace(go.Scatter3d(x=x,y=np.full_like(x,lane),z=deck+0.05,mode="lines",
            line=dict(color="white",width=3,dash="dash"),showlegend=False,hoverinfo="skip"))

    for side in [-1,1]:
        fig.add_trace(go.Scatter3d(x=x,y=np.full_like(x,side*7),z=deck-0.5,mode="lines",
            line=dict(color="#475569",width=15),showlegend=False,hoverinfo="skip"))
        fig.add_trace(go.Scatter3d(x=x,y=np.full_like(x,side*7),z=deck+0.7,mode="lines",
            line=dict(color="#E2E8F0",width=7),showlegend=False,hoverinfo="skip"))
        for px in range(0,101,5):
            pz=np.interp(px,x,deck)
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
            vz=np.interp(vx,x,deck)+0.15
            add_vehicle(fig,vx,-2 if i%2==0 else 2,vz,kinds[i])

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
    """Morning streetscape around an illustrative multi-storey building; deformation is exaggerated, not FEM."""
    fig = go.Figure()
    floors = 6
    floor_h = 4.0
    width, depth = 26.0, 16.0
    total_h = floors * floor_h

    # Building response is intentionally exaggerated for visual demonstration.
    sag = (load / 2000.0) * (100.0 / stiffness) * 0.015 if load > 0 else 0.0

    def line3d(x, y, z, color, width_px=4):
        fig.add_trace(go.Scatter3d(
            x=x, y=y, z=z, mode="lines",
            line=dict(color=color, width=width_px),
            showlegend=False, hoverinfo="skip"
        ))

    def add_tree_scene(tx, ty, scale=1.0):
        # Trunk and layered green canopy
        line3d([tx, tx], [ty, ty], [0, 3.2*scale], "#76502E", 8)
        for dx, dy, dz, size in [
            (0, 0, 4.0, 15), (-0.45, 0.05, 4.45, 12),
            (0.42, -0.05, 4.55, 13), (0.05, 0.10, 5.0, 11)
        ]:
            fig.add_trace(go.Scatter3d(
                x=[tx+dx*scale], y=[ty+dy*scale], z=[dz*scale],
                mode="markers",
                marker=dict(size=size*scale, color=["#237A3B", "#2F9147", "#1F6B36", "#48A64F"][
                    [15,12,13,11].index(size)]),
                showlegend=False, hoverinfo="skip"
            ))

    def add_person(px, py, pz, scale=1.0, shirt="#2563EB", walking=1):
        # Small stylized pedestrians: head, torso, arms and walking legs.
        head_z = pz + 1.62*scale
        fig.add_trace(go.Scatter3d(
            x=[px], y=[py], z=[head_z], mode="markers",
            marker=dict(size=5.5*scale, color="#D6A477"),
            showlegend=False, hoverinfo="skip"
        ))
        line3d([px, px], [py, py], [pz+0.85*scale, pz+1.42*scale], shirt, 6)
        line3d([px, px-0.22*scale], [py, py], [pz+1.28*scale, pz+0.95*scale], "#D6A477", 3)
        line3d([px, px+0.22*scale], [py, py], [pz+1.28*scale, pz+0.98*scale], "#D6A477", 3)
        step = 0.24*scale*walking
        line3d([px, px-step], [py, py], [pz+0.86*scale, pz+0.12*scale], "#263238", 4)
        line3d([px, px+step], [py, py], [pz+0.86*scale, pz+0.12*scale], "#263238", 4)

    def add_car(cx, cy, color="#D94841"):
        # Compact road vehicles, with dark windows and wheels.
        add_box(fig, cx, cy, 0.35, 4.2, 1.9, 1.05, color)
        add_box(fig, cx, cy, 1.15, 2.2, 1.55, 0.75, "#A9D8E8")
        fig.add_trace(go.Scatter3d(
            x=[cx-1.25, cx+1.25], y=[cy-0.83, cy-0.83], z=[0.32,0.32],
            mode="markers", marker=dict(size=5, color="#20252B"),
            showlegend=False, hoverinfo="skip"
        ))
        fig.add_trace(go.Scatter3d(
            x=[cx-1.25, cx+1.25], y=[cy+0.83, cy+0.83], z=[0.32,0.32],
            mode="markers", marker=dict(size=5, color="#20252B"),
            showlegend=False, hoverinfo="skip"
        ))

    # Morning environment: ground, road, pavements and lane markings.
    gx, gy = np.meshgrid(np.linspace(-34, 48, 2), np.linspace(-27, 29, 2))
    fig.add_trace(go.Surface(x=gx, y=gy, z=np.zeros_like(gx)-0.12,
        colorscale=[[0, "#B8C9A5"], [1, "#D7DDBB"]],
        showscale=False, hoverinfo="skip", opacity=1))
    add_box(fig, 8, -17.0, 0.0, 78, 8.0, 0.12, "#343B43")  # road
    add_box(fig, 8, -11.5, 0.0, 78, 2.7, 0.18, "#C9C6B8") # front pavement
    add_box(fig, 8, 11.0, 0.0, 78, 2.5, 0.18, "#C9C6B8")  # rear pavement
    for xx in np.linspace(-28, 44, 12):
        line3d([xx, xx+2.5], [-17, -17], [0.09,0.09], "#F8E7A1", 4)

    # Main building: light stone frame, blue glass windows and floor slabs.
    # Rear and side massing
    add_box(fig, 8, 1.0, 0.1, width+1.0, depth+1.0, total_h, "#D8DDE2")
    # Recessed blue-glass facade on front
    add_box(fig, 8, -7.15, 0.35, width-1.0, 0.16, total_h-0.5, "#5A91AD")
    # Floor slabs and facade bands
    for f in range(floors+1):
        z0 = f*floor_h
        xx = np.linspace(-5, 21, 40)
        yy = np.linspace(-7.0, 9.0, 22)
        X,Y = np.meshgrid(xx,yy)
        Z = z0 - sag*np.sin(np.pi*(xx+5)/width)*(f/floors if f else 0)
        ZZ = np.tile(Z, (len(yy),1))
        fig.add_trace(go.Surface(x=X,y=Y,z=ZZ,
            colorscale=[[0,"#BFC9D2"],[1,"#E6E9EC"]],
            showscale=False, opacity=0.96, hoverinfo="skip"))
        line3d(xx, np.full_like(xx,-7.3),
               z0-sag*np.sin(np.pi*(xx+5)/width)*(f/floors if f else 0),
               "#F1F3F5", 7)

    # Vertical facade piers and repeated windows.
    for xx in [-4.5, 0, 4.5, 9, 13.5, 20.5]:
        line3d([xx,xx],[-7.35,-7.35],[0,total_h], "#E9EEF2", 7)
    for f in range(floors):
        zbase = f*floor_h + 0.75
        for xx in np.linspace(-3,19,8):
            fig.add_trace(go.Mesh3d(
                x=[xx-1.0,xx+1.0,xx+1.0,xx-1.0],
                y=[-7.27,-7.27,-7.27,-7.27],
                z=[zbase,zbase,zbase+2.45,zbase+2.45],
                i=[0,0], j=[1,2], k=[2,3],
                color="#9ED8EE", opacity=0.82,
                showlegend=False, hoverinfo="skip"
            ))
    # Entrance canopy and glass doors
    add_box(fig, 8, -8.0, 1.1, 7.0, 2.0, 0.28, "#4B6475")
    add_box(fig, 8, -7.36, 0.25, 4.2, 0.12, 2.6, "#315C72")
    # Roof parapet and rooftop equipment
    add_box(fig, 8, 1.0, total_h, width+1.3, depth+1.3, 0.55, "#AEB8C1")
    add_box(fig, 1.5, 3.0, total_h+0.6, 3.5, 3.0, 1.5, "#AAB7C2")
    add_box(fig, 14.5, 3.0, total_h+0.6, 3.5, 3.0, 1.5, "#AAB7C2")

    # Sidewalk landscaping and rows of trees.
    for tx in [-27,-18,-9,27,36,45]:
        add_tree_scene(tx, -10.1, 1.0)
    for tx in [-25,-14,25,36]:
        add_tree_scene(tx, 13.2, 0.9)

    # Morning pedestrians walking along the front pavement.
    people = [
        (-18,-11.0,"#2563EB"),(-13,-11.2,"#C2410C"),(-7,-10.9,"#7C3AED"),
        (-1,-11.1,"#0F766E"),(5,-10.8,"#D97706"),(12,-11.0,"#BE185D"),
        (18,-11.2,"#1D4ED8"),(25,-10.9,"#15803D"),(32,-11.0,"#9333EA"),
        (39,-11.1,"#B45309")
    ]
    for i,(px,py,shirt) in enumerate(people):
        add_person(px,py,0.12,0.92 if i%3 else 1.0,shirt,1 if i%2==0 else -1)

    # A few pedestrians on the far-side walkway.
    for i,px in enumerate([-20,-4,16,31,42]):
        add_person(px, 12.0, 0.12, 0.88, ["#0F766E","#B91C1C","#1D4ED8","#7C3AED","#A16207"][i], -1)

    # Vehicles on the road create a recognisable morning city scene.
    add_car(-14,-17.0,"#D94841")
    add_car(2,-17.0,"#2563EB")
    add_car(20,-17.0,"#E5A000")
    add_car(36,-17.0,"#64748B")

    # Six sensor markers on the front face.
    sx=np.linspace(-2.5,18.5,6)
    sz=np.array([floor_h*3]*6) - sag*np.sin(np.pi*(sx+5)/width)*(3/floors)
    colors=["#94A3B8"]*6 if load==0 else (["#16A34A"]*6 if status=="NORMAL" else ["#DC2626"]*6)
    fig.add_trace(go.Scatter3d(x=sx,y=np.full(6,-7.55),z=sz,mode="markers+text",
        marker=dict(size=8,color=colors),text=[f"S{i}" for i in range(1,7)],
        textposition="top center",showlegend=False,
        hovertemplate="Sensor %{text}<extra></extra>"))

    fig.update_layout(
        title="SSBT – Morning Urban Building Digital Twin",
        height=780, paper_bgcolor="#10243A", font=dict(color="white"),
        scene=dict(
            bgcolor="#B9D9EB",
            xaxis=dict(title="Street / Building width", range=[-34,48], visible=False),
            yaxis=dict(title="Street depth", range=[-25,25], visible=False),
            zaxis=dict(title="Height (m)", range=[-1,28], visible=False),
            aspectmode="manual", aspectratio=dict(x=2.0,y=1.2,z=1.0),
            camera=dict(eye=dict(x=1.65,y=-2.35,z=1.15))
        ),
        margin=dict(l=0,r=0,t=55,b=0)
    )
    return fig, sag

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

# Deflection comparison
st.markdown("## 4. SSBT Detection & Response")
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
st.markdown("## 5. Monitoring History")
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
    - The Bridge option uses the notebook-derived stylized 3D cable-stayed bridge visualization; the Building option is a separate illustrative multi-storey frame.
    - Bridge and building deformation is a visual indicator with a deliberately selected display scale; at 100% stiffness it remains very small under normal loads, while reduced stiffness increases the visible response. It is not a physical prediction.
    - Sensor values are synthetic simulated readings with fixed small noise factors; no physical sensors are connected.
    - The numerical calibration example is based on the simplified cantilever-beam simulation in the notebook, not a validated finite-element model of either displayed structure.
    - The NORMAL / ABNORMAL label is a demonstration of the selected 5% response-deviation rule, not a real-world bridge safety certification or structural diagnosis.
    """)

st.markdown("---")
st.caption("SSBT Digital Twin Demo | Academic simulation prototype – not for real bridge safety decisions.")
