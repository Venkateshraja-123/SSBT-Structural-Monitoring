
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
    st.markdown("1. Choose **Bridge** or **Building** in the sidebar.\n2. Adjust **Applied Load** and **Structural Stiffness**.\n3. Observe the illustrative 3D deformation and S1–S6 simulated readings.\n4. Compare the transferred baseline with the current simulated response.\n5. Review monitoring history and download its CSV.")

# Controls
with st.sidebar:
    st.title("🎛️ Simulation Controls")
    structure = st.radio("Choose Structure", ["🌉 Bridge", "🏢 Building"], index=0)
    load = st.slider("Applied Load (N)", min_value=0, max_value=2000, value=500, step=100)
    stiffness = st.slider("Structural Stiffness (%)", min_value=10, max_value=100, value=100, step=5)
    st.markdown("---")
    st.caption("Change the controls to update the selected structure, sensors, metrics and graphs.")
    st.markdown("**Demo presets**")
    preset = st.selectbox("Choose a test condition", ["Manual control", "Normal condition", "Heavy traffic", "Structural change"])
    if preset == "Normal condition":
        load, stiffness = 500, 100
    elif preset == "Heavy traffic":
        load, stiffness = 1500, 100
    elif preset == "Structural change":
        load, stiffness = 500, 50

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
state = (structure, int(load), int(stiffness))
if state != st.session_state.last_state:
    st.session_state.history.append({
        "Reading": len(st.session_state.history) + 1,
        "Structure": structure,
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
    (c1, "APPLIED LOAD", f"{load} N"),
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
    bend = 2.5 * (load / 500.0) * (100.0 / stiffness) if load > 0 else 0.0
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
    """Illustrative 3D multi-storey frame; deformation is exaggerated, not FEM."""
    fig = go.Figure()
    floors = 5
    height = 5.0
    width = 24.0
    depth = 16.0
    # Larger load and lower stiffness produce more visible floor sag.
    sag = (load / 2000.0) * (100.0 / stiffness) * 1.8 if load > 0 else 0.0
    xs = [0, width]
    ys = [0, depth]
    # Columns
    for x0 in [0, width/2, width]:
        for y0 in [0, depth]:
            fig.add_trace(go.Scatter3d(x=[x0,x0], y=[y0,y0], z=[0,floors*height],
                mode="lines", line=dict(color="#64748B", width=13), showlegend=False, hoverinfo="skip"))
    # Floor slabs and beams
    for f in range(floors+1):
        z0 = f*height
        xx = np.linspace(0,width,35)
        yy = np.linspace(0,depth,25)
        X,Y = np.meshgrid(xx,yy)
        Z = z0 - sag*np.sin(np.pi*X/width)*(f/floors if f else 0)
        fig.add_trace(go.Surface(x=X,y=Y,z=Z, colorscale=[[0,"#94A3B8"],[1,"#CBD5E1"]],
            showscale=False, opacity=0.9, hoverinfo="skip", showlegend=False))
        for y0 in ys:
            fig.add_trace(go.Scatter3d(x=xx,y=np.full_like(xx,y0),z=z0-sag*np.sin(np.pi*xx/width)*(f/floors if f else 0),
                mode="lines",line=dict(color="#334155",width=8),showlegend=False,hoverinfo="skip"))
    # Facade window panels on front and rear
    for f in range(floors):
        z0=f*height+1.2
        for x0 in np.linspace(2,width-2,8):
            fig.add_trace(go.Mesh3d(x=[x0-0.8,x0+0.8,x0+0.8,x0-0.8],
                y=[-0.08,-0.08,-0.08,-0.08], z=[z0,z0,z0+2.4,z0+2.4],
                i=[0,0],j=[1,2],k=[2,3],color="#7DD3FC",opacity=0.55,showlegend=False,hoverinfo="skip"))
    # Sensor markers along front edge
    sx=np.linspace(2,width-2,6)
    sz=np.array([height*2]*6) - sag*np.sin(np.pi*sx/width)*(2/floors)
    colors=["#94A3B8"]*6 if load==0 else (["#16A34A"]*6 if status=="NORMAL" else ["#DC2626"]*6)
    fig.add_trace(go.Scatter3d(x=sx,y=np.full(6,-0.4),z=sz,mode="markers+text",
        marker=dict(size=8,color=colors),text=[f"S{i}" for i in range(1,7)],
        textposition="top center",showlegend=False,hovertemplate="Sensor %{text}<extra></extra>"))
    fig.update_layout(title="SSBT – Illustrative 3D Building Digital Twin",height=720,
        paper_bgcolor="#10243A",font=dict(color="white"),
        scene=dict(bgcolor="#DCEAF3",xaxis=dict(title="Width (m)"),
        yaxis=dict(title="Depth (m)"),zaxis=dict(title="Height (m)"),
        aspectmode="manual",aspectratio=dict(x=1.5,y=1,z=1.6),
        camera=dict(eye=dict(x=1.7,y=-2.0,z=1.3))),margin=dict(l=0,r=0,t=55,b=0))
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
    - Bridge and building deformations shown in 3D are deliberately exaggerated for visual demonstration.
    - Sensor values are synthetic simulated readings with fixed small noise factors; no physical sensors are connected.
    - The numerical calibration example is based on the simplified cantilever-beam simulation in the notebook, not a validated finite-element model of either displayed structure.
    - The NORMAL / ABNORMAL label is a demonstration of the selected 5% response-deviation rule, not a real-world bridge safety certification or structural diagnosis.
    """)

st.markdown("---")
st.caption("SSBT Digital Twin Demo | Academic simulation prototype – not for real bridge safety decisions.")
