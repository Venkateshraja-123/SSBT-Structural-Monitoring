st.info(
    "The construction model baseline is calibrated using a simulated commissioning measurement. "
    "The transferred baseline is then adjusted for the current applied load before comparison."
)

# -------------------- SENSOR MONITORING --------------------
st.markdown("## 3. S1–S6 Sensor Monitoring")
shape = np.sin(np.pi*SENSOR_X/100)
baseline_sensor = BASELINE*shape
expected_sensor = baseline_sensor*(load/500.0)
if load == 0:
    current_sensor = np.zeros(6)
    sensor_deviation = np.zeros(6)
    sensor_status = ["NOT ASSESSED"]*6
else:
    current_sensor = expected_sensor*(100.0/stiffness)*SENSOR_NOISE
    sensor_deviation = (current_sensor-expected_sensor)/expected_sensor*100.0
    sensor_status = ["NORMAL" if abs(d)<=THRESHOLD else "ABNORMAL" for d in sensor_deviation]

sensor_df = pd.DataFrame({
    "Sensor":[f"S{i}" for i in range(1,7)],
    "Position / Index":SENSOR_X,
    "Baseline Profile (mm)":np.round(baseline_sensor,4),
    "Expected at Load (mm)":np.round(expected_sensor,4),
    "Current Reading (mm)":np.round(current_sensor,4),
    "Deviation (%)":np.round(sensor_deviation,2),
    "Status":sensor_status
})
st.dataframe(sensor_df,use_container_width=True,hide_index=True)

sensor_fig = go.Figure()
sensor_fig.add_trace(go.Bar(
    x=sensor_df["Sensor"], y=expected_sensor,
    name="Expected baseline", marker_color="#16A34A"
))
sensor_fig.add_trace(go.Bar(
    x=sensor_df["Sensor"], y=current_sensor,
    name="Current simulated reading", marker_color="#DC2626"
))
sensor_fig.update_layout(
    title="Baseline vs Current Sensor Readings", barmode="group",
    xaxis_title="Sensor", yaxis_title="Deflection (mm)",
    height=400, template="plotly_white"
)
st.plotly_chart(sensor_fig,use_container_width=True)

# -------------------- DETECTION AND RESPONSE --------------------
st.markdown("## 4. SSBT Detection & Response")
r1,r2,r3 = st.columns(3)
r1.metric("Transferred baseline",f"{expected:.4f} mm")
r2.metric("Current simulated response",f"{current:.4f} mm")
r3.metric("Detection threshold",f"{THRESHOLD:.1f}%")

response_fig = go.Figure()
response_fig.add_trace(go.Bar(
    x=["Transferred baseline","Current response"], y=[expected,current],
    text=[f"{expected:.3f} mm",f"{current:.3f} mm"], textposition="outside",
    marker_color=["#16A34A","#DC2626"]
))
response_fig.update_layout(
    title="SSBT Baseline Comparison", yaxis_title="Deflection (mm)",
    template="plotly_white", height=370
)
st.plotly_chart(response_fig,use_container_width=True)

# -------------------- HISTORY AND CSV EXPORT --------------------
st.markdown("## 5. Monitoring History")
history_df = pd.DataFrame(st.session_state.history)
if not history_df.empty:
    st.dataframe(history_df,use_container_width=True,hide_index=True)
    hist_fig = go.Figure()
    hist_fig.add_trace(go.Scatter(
        x=history_df["Reading"], y=history_df["Deviation (%)"],
        mode="lines+markers", name="Deviation"
    ))
    hist_fig.add_hline(
        y=THRESHOLD, line_dash="dash", line_color="red",
        annotation_text="5% alert threshold"
    )
    hist_fig.update_layout(
        title="Deviation History", xaxis_title="Reading",
        yaxis_title="Deviation (%)", template="plotly_white", height=370
    )
    st.plotly_chart(hist_fig,use_container_width=True)
    csv = history_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        "⬇️ Download Monitoring History CSV",
        data=csv, file_name="SSBT_Monitoring_Report.csv", mime="text/csv"
    )
else:
    st.write("Change the controls to start collecting demo history.")

with st.expander("About this simulation and its limitations"):
    st.write("""
    - Bridge and building 3D scenes are illustrative visual models.
    - Displayed structural deformation is exaggerated for visibility and is not a validated physical prediction.
    - Sensor values are synthetic simulated readings; no physical sensors are connected.
    - The underlying numerical calibration example is based on the simplified cantilever-beam simulation in the project notebook, not a validated finite-element model of the full bridge or building.
    - The NORMAL / ABNORMAL label demonstrates the selected 5% response-deviation rule; it is not a real-world structural diagnosis or safety certification.
    """)

st.markdown("---")
st.caption(
    "SSBT Digital Twin Demo | Academic simulation prototype – "
    "not for real bridge/building safety decisions."
)
