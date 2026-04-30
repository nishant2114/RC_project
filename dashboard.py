import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import time
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

import cloud_storage
import fog_node
from sensor_simulator import generate_reading, generate_batch

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="AirFog Monitor",
    page_icon="🌫️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .main { background-color: #0e1117; }
    .metric-card {
        background: linear-gradient(135deg, #1e2130, #252a3a);
        border-radius: 12px;
        padding: 16px 20px;
        border: 1px solid #2e3347;
        margin-bottom: 8px;
    }
    .alert-box {
        background: linear-gradient(135deg, #2d1515, #3a1a1a);
        border-left: 4px solid #ff4b4b;
        border-radius: 8px;
        padding: 10px 14px;
        margin: 4px 0;
        font-size: 0.9rem;
    }
    .fog-badge {
        background: #1a3a5c;
        color: #4da6ff;
        padding: 2px 8px;
        border-radius: 4px;
        font-size: 0.75rem;
        font-weight: bold;
    }
    .cloud-badge {
        background: #2a1f4a;
        color: #b388ff;
        padding: 2px 8px;
        border-radius: 4px;
        font-size: 0.75rem;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.title("🌫️ AirFog Monitor")
    st.caption("Fog Computing — Air Quality Simulation")
    st.divider()

    st.subheader("⚙️ Simulation Controls")
    auto_refresh = st.toggle("Auto Refresh (3s)", value=False)
    batch_size = st.slider("Readings per batch", 1, 20, 5)

    if st.button("▶ Generate New Readings", use_container_width=True, type="primary"):
        readings = generate_batch(batch_size)
        for r in readings:
            alerts, lat, node_id, task_result = fog_node.process_at_fog(r)
        st.success(f"✅ {batch_size} readings processed via Fog nodes")

    if st.button("🗑 Clear All Data", use_container_width=True):
        cloud_storage.clear_all()
        st.warning("Data cleared.")

    st.divider()
    st.subheader("🖥️ Fog Node Status")
    for node in fog_node.get_fog_node_status():
        st.markdown(f"🟢 **{node['node']}** — `{', '.join(node['sensors'])}`")

    st.divider()
    st.subheader("📊 Thresholds")
    for field, cfg in fog_node.THRESHOLDS.items():
        st.caption(f"{cfg['label']}: > {cfg['limit']}")

# ── Load data ─────────────────────────────────────────────────────────────────
readings = cloud_storage.get_recent_readings(100)
alerts = cloud_storage.get_recent_alerts(30)

df = pd.DataFrame(readings) if readings else pd.DataFrame()
df_alerts = pd.DataFrame(alerts) if alerts else pd.DataFrame()

# ── Header ────────────────────────────────────────────────────────────────────
st.title("Real-time Air Quality Monitoring")
st.caption("Fog Computing Academic Project — IoT → Fog Node → Cloud Storage")
st.divider()

# ── KPI row ───────────────────────────────────────────────────────────────────
col1, col2, col3, col4, col5 = st.columns(5)

if not df.empty:
    latest = df.iloc[0]
    col1.metric("CO₂ (ppm)", f"{latest['co2_ppm']:.0f}",
                delta="⚠ HIGH" if latest['co2_ppm'] > 1000 else "✅ OK",
                delta_color="inverse" if latest['co2_ppm'] > 1000 else "normal")
    col2.metric("CO (ppm)", f"{latest['co_ppm']:.1f}",
                delta="⚠ HIGH" if latest['co_ppm'] > 9 else "✅ OK",
                delta_color="inverse" if latest['co_ppm'] > 9 else "normal")
    col3.metric("PM2.5 (µg/m³)", f"{latest['pm25']:.1f}",
                delta="⚠ HIGH" if latest['pm25'] > 35 else "✅ OK",
                delta_color="inverse" if latest['pm25'] > 35 else "normal")
    col4.metric("Temp (°C)", f"{latest['temperature']:.1f}")
    col5.metric("Humidity (%)", f"{latest['humidity']:.1f}")
else:
    for col in [col1, col2, col3, col4, col5]:
        col.metric("—", "No data yet")

st.divider()

# ── Bandwidth Savings Row ─────────────────────────────────────────────────────
bw = fog_node.get_bandwidth_stats()
b1, b2, b3, b4 = st.columns(4)
b1.metric("📡 Total Readings", bw["total_readings"])
b2.metric("☁️ Sent to Cloud", bw["cloud_sent"])
b3.metric("🌫️ Handled by Fog Only", bw["fog_only"])
b4.metric("💾 Bandwidth Saved", f"{bw['bandwidth_saved_pct']}%",
          delta="vs cloud-only approach")

st.divider()

# ── Charts ────────────────────────────────────────────────────────────────────
tab1, tab2, tab3, tab4, tab5 = st.tabs(["📈 Sensor Readings", "🚨 Alerts", "⚡ Fog vs Cloud Latency", "🖥️ Fog Nodes", "🗄️ Fog vs Cloud DB"])

with tab1:
    if not df.empty:
        df_plot = df.sort_values("timestamp").tail(50)

        c1, c2 = st.columns(2)
        with c1:
            fig = px.line(df_plot, x="timestamp", y="co2_ppm", color="sensor_id",
                          title="CO₂ Levels Over Time",
                          labels={"co2_ppm": "CO₂ (ppm)", "timestamp": "Time"},
                          template="plotly_dark")
            fig.add_hline(y=1000, line_dash="dash", line_color="red",
                          annotation_text="Threshold: 1000 ppm")
            st.plotly_chart(fig, use_container_width=True)

        with c2:
            fig2 = px.line(df_plot, x="timestamp", y="pm25", color="sensor_id",
                           title="PM2.5 Levels Over Time",
                           labels={"pm25": "PM2.5 (µg/m³)", "timestamp": "Time"},
                           template="plotly_dark")
            fig2.add_hline(y=35, line_dash="dash", line_color="orange",
                           annotation_text="Threshold: 35")
            st.plotly_chart(fig2, use_container_width=True)

        c3, c4 = st.columns(2)
        with c3:
            fig3 = px.line(df_plot, x="timestamp", y="temperature", color="sensor_id",
                           title="Temperature (°C)", template="plotly_dark")
            st.plotly_chart(fig3, use_container_width=True)
        with c4:
            fig4 = px.line(df_plot, x="timestamp", y="co_ppm", color="sensor_id",
                           title="CO Levels (ppm)", template="plotly_dark")
            fig4.add_hline(y=9, line_dash="dash", line_color="red",
                           annotation_text="Threshold: 9 ppm")
            st.plotly_chart(fig4, use_container_width=True)

        st.subheader("📋 Raw Readings")
        st.dataframe(df.head(20), use_container_width=True)
    else:
        st.info("No readings yet. Click **Generate New Readings** in the sidebar.")

with tab2:
    if not df_alerts.empty:
        st.subheader(f"🚨 {len(df_alerts)} Alerts Triggered")

        alert_counts = df_alerts["alert_type"].value_counts().reset_index()
        alert_counts.columns = ["Alert Type", "Count"]
        fig_a = px.bar(alert_counts, x="Alert Type", y="Count",
                       title="Alert Frequency by Type", template="plotly_dark",
                       color="Alert Type")
        st.plotly_chart(fig_a, use_container_width=True)

        st.subheader("Alert Log")

        # Color scheme per alert type
        alert_styles = {
            "CO2":                  {"bg": "#1a0a00", "border": "#ff6600", "icon": "🟠", "text": "#ff9944"},
            "CO":                   {"bg": "#1a0000", "border": "#ff2222", "icon": "🔴", "text": "#ff6666"},
            "PM2.5":                {"bg": "#1a1500", "border": "#ffcc00", "icon": "🟡", "text": "#ffd700"},
            "Temperature":          {"bg": "#1a000a", "border": "#ff44aa", "icon": "🌡️", "text": "#ff88cc"},
            "Humidity":             {"bg": "#001a1a", "border": "#00ccff", "icon": "💧", "text": "#44ddff"},
        }
        anomaly_style =             {"bg": "#0a001a", "border": "#bb44ff", "icon": "⚡", "text": "#cc88ff"}
        aqi_style =                 {"bg": "#001a0a", "border": "#44ff88", "icon": "🌫️", "text": "#66ffaa"}
        default_style =             {"bg": "#1a1a1a", "border": "#888888", "icon": "⚠️", "text": "#cccccc"}

        for _, row in df_alerts.iterrows():
            atype = row["alert_type"]
            if "ANOMALY" in atype:
                s = anomaly_style
            elif "AQI" in atype:
                s = aqi_style
            else:
                s = alert_styles.get(atype, default_style)

            st.markdown(f"""
            <div style="background:{s['bg']};border-left:4px solid {s['border']};
                        border-radius:8px;padding:10px 16px;margin:4px 0;
                        display:flex;align-items:center;gap:10px">
                <span style="font-size:1.2rem">{s['icon']}</span>
                <span>
                    <b style="color:{s['text']}">{atype}</b>
                    <span style="color:#ccc"> — Sensor: <b>{row['sensor_id']}</b> |
                    Value: <b>{row['value']:.1f}</b>
                    <span style="color:#888">(threshold: {row['threshold']})</span> |
                    <span style="background:#1a3a5c;color:#4da6ff;padding:1px 7px;
                                 border-radius:4px;font-size:0.75rem;font-weight:bold">
                        {row['processed_by']}
                    </span> |
                    <span style="color:#666;font-size:0.85rem">{row['timestamp']}</span>
                    </span>
                </span>
            </div>
            """, unsafe_allow_html=True)
    else:
        st.success("✅ No alerts triggered yet. Generate some readings first.")

with tab3:
    st.subheader("⚡ Fog vs Cloud Processing — Latency Comparison")
    st.caption("This demo shows WHY fog computing matters: local processing is much faster than sending to cloud.")

    if st.button("🔬 Run Latency Test", type="primary"):
        reading = generate_reading()
        with st.spinner("Running comparison..."):
            result = fog_node.run_comparison(reading)

        c1, c2, c3 = st.columns(3)
        c1.metric("🟦 Fog Latency", f"{result['fog_ms']} ms", delta=f"via {result['fog_node']}")
        c2.metric("🟣 Cloud Latency", f"{result['cloud_ms']} ms", delta="Network round-trip")
        c3.metric("🚀 Speed Improvement", result["improvement"])

        fig_lat = go.Figure(go.Bar(
            x=[result["fog_node"], "Cloud"],
            y=[result["fog_ms"], result["cloud_ms"]],
            marker_color=["#4da6ff", "#b388ff"],
            text=[f"{result['fog_ms']}ms", f"{result['cloud_ms']}ms"],
            textposition="outside"
        ))
        fig_lat.update_layout(
            title="Processing Latency: Fog vs Cloud",
            yaxis_title="Latency (ms)",
            template="plotly_dark",
            height=350
        )
        st.plotly_chart(fig_lat, use_container_width=True)

        st.info("""
        **Why Fog is faster:**
        - Fog processes data **locally** on the edge node (~8-20ms)
        - Cloud requires **network transmission** + server processing (~100-250ms variable)
        - For real-time alerts (gas leaks, fire), those milliseconds matter!
        """)

    st.divider()
    st.subheader("🏛️ Architecture Diagram")
    st.markdown("""
    ```
    ┌─────────────────────────────────────────────────────────┐
    │                    IoT LAYER                            │
    │   [SENSOR_01]   [SENSOR_02]   [SENSOR_03]               │
    │   CO2, CO, PM2.5, Temp, Humidity readings               │
    └───────┬───────────────┬───────────────┬─────────────────┘
            │               │               │
            ▼               ▼               ▼
    ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
    │ FOG_NODE_1   │ │ FOG_NODE_2   │ │ FOG_NODE_3   │
    │ SENSOR_01    │ │ SENSOR_02    │ │ SENSOR_03    │
    │ ~8-20ms      │ │ ~8-20ms      │ │ ~8-20ms      │
    └──────┬───────┘ └──────┬───────┘ └──────┬───────┘
           └────────────────┼────────────────┘
                            │ Summarized data only
                            ▼
    ┌─────────────────────────────────────────────────────────┐
    │                  CLOUD LAYER  ☁️                         │
    │   • SQLite database (simulates remote cloud)            │
    │   • Historical storage & analytics                      │
    │   • ~100-250ms variable latency                         │
    └─────────────────────────────────────────────────────────┘
    ```
    """)

with tab4:
    st.subheader("🖥️ Fog Node Overview — Each Node Has a Unique Task")

    nodes = fog_node.get_fog_node_status()
    task_icons = {"Data Aggregation": "📊", "Anomaly Detection": "🔍", "AQI Calculation": "🌡️"}
    task_colors = {"Data Aggregation": "#1a3a5c", "Anomaly Detection": "#3a1a5c", "AQI Calculation": "#1a3a2a"}
    task_text_colors = {"Data Aggregation": "#4da6ff", "Anomaly Detection": "#b388ff", "AQI Calculation": "#4caf50"}
    task_descriptions = {
        "Data Aggregation":  "Collects 5 readings locally, computes avg/min/max, sends 1 summary to cloud",
        "Anomaly Detection": "Compares each reading to previous — if any value jumps >30%, raises anomaly alert",
        "AQI Calculation":   "Converts raw CO2/CO/PM2.5 into Air Quality Index score (0–500) with category",
    }

    nc1, nc2, nc3 = st.columns(3)
    for col, node in zip([nc1, nc2, nc3], nodes):
        task = node["task"]
        with col:
            st.markdown(f"""
            <div style="background:linear-gradient(135deg,{task_colors[task]},#1a1a2e);
                        border-radius:12px;padding:20px;border:1px solid #2e3347;text-align:center;min-height:180px">
                <div style="font-size:2rem">{task_icons[task]}</div>
                <div style="font-size:1.05rem;font-weight:bold;color:{task_text_colors[task]};margin-top:6px">{node['node']}</div>
                <div style="color:#fff;font-weight:600;margin-top:4px">{task}</div>
                <div style="color:#aaa;font-size:0.8rem;margin-top:8px">{task_descriptions[task]}</div>
                <div style="margin-top:10px">
                    <span style="background:#1a3a1a;color:#4caf50;padding:3px 10px;
                                 border-radius:4px;font-size:0.8rem">● Active — {', '.join(node['sensors'])}</span>
                </div>
            </div>
            """, unsafe_allow_html=True)

    st.divider()

    # ── Live task demo ────────────────────────────────────────────────────────
    st.subheader("🔬 Live Task Demo — See Each Node in Action")
    if st.button("▶ Run One Reading Through All 3 Nodes", type="primary"):
        from sensor_simulator import generate_reading

        d1, d2, d3 = st.columns(3)

        # FOG NODE 1 — Aggregation
        with d1:
            st.markdown("**📊 FOG_NODE_1 — Aggregation**")
            for i in range(5):
                r = generate_reading("SENSOR_01")
                _, _, _, result = fog_node.process_at_fog(r)
            st.success(f"5 readings buffered → 1 summary sent to cloud")
            if result.get("status") == "summary_sent":
                avgs = result.get("averages", {})
                st.json({k: v for k, v in avgs.items()})

        # FOG NODE 2 — Anomaly
        with d2:
            st.markdown("**🔍 FOG_NODE_2 — Anomaly Detection**")
            r = generate_reading("SENSOR_02")
            _, _, _, result = fog_node.process_at_fog(r)
            found = result.get("anomalies_found", 0)
            if found > 0:
                st.error(f"⚠️ {found} anomaly(ies) detected!")
                for a in result["anomaly_details"]:
                    st.caption(f"{a['alert_type']}: {a['threshold']} → {a['value']}")
            else:
                st.success("✅ No anomalies — readings are stable")

        # FOG NODE 3 — AQI
        with d3:
            st.markdown("**🌡️ FOG_NODE_3 — AQI Calculation**")
            r = generate_reading("SENSOR_03")
            _, _, _, result = fog_node.process_at_fog(r)
            aqi   = result.get("aqi", 0)
            cat   = result.get("category", "—")
            icon  = result.get("icon", "")
            color = "#4caf50" if aqi <= 50 else "#ffeb3b" if aqi <= 100 else "#ff9800" if aqi <= 200 else "#f44336"
            st.markdown(f"""
            <div style="background:#1a1a2e;border-radius:10px;padding:16px;text-align:center">
                <div style="font-size:2.5rem;font-weight:bold;color:{color}">{aqi}</div>
                <div style="color:#fff;font-size:1rem">{icon} {cat}</div>
                <div style="color:#aaa;font-size:0.75rem;margin-top:4px">AQI Score (0–500)</div>
            </div>
            """, unsafe_allow_html=True)

    st.divider()

    # ── Bandwidth pie chart ───────────────────────────────────────────────────
    st.subheader("💾 Bandwidth Saving")
    bw = fog_node.get_bandwidth_stats()
    if bw["total_readings"] > 0:
        fig_bw = go.Figure(go.Pie(
            labels=["Handled by Fog Only", "Sent to Cloud"],
            values=[max(bw["fog_only"], 0), bw["cloud_sent"]],
            hole=0.5,
            marker_colors=["#4da6ff", "#b388ff"]
        ))
        fig_bw.update_layout(title="Data Distribution: Fog vs Cloud",
                             template="plotly_dark", height=320)
        st.plotly_chart(fig_bw, use_container_width=True)
        st.info(f"**{bw['bandwidth_saved_pct']}% of readings** were fully handled by fog nodes — never sent to cloud.")
    else:
        st.info("Generate some readings first to see bandwidth stats.")


with tab5:
    st.subheader("🗄️ Fog Database vs Cloud Database — Side by Side")
    st.caption("Fog DB saves ALL readings locally. Cloud DB saves only every 5th (summarized). Compare them here.")

    fog_count   = cloud_storage.get_fog_count()
    cloud_count = cloud_storage.get_cloud_count()
    saved_count = fog_count - cloud_count

    m1, m2, m3 = st.columns(3)
    m1.metric("🌫️ Fog DB — Total Readings",  fog_count,   delta="All readings stored locally")
    m2.metric("☁️ Cloud DB — Total Readings", cloud_count, delta="Summary sent every 10 readings")
    m3.metric("💾 Readings NOT sent to cloud", max(saved_count, 0),
              delta=f"{round(saved_count/fog_count*100,1) if fog_count>0 else 0}% bandwidth saved")

    st.divider()

    fog_readings   = cloud_storage.get_fog_readings(50)
    cloud_readings = cloud_storage.get_recent_readings(50)

    df_fog   = pd.DataFrame(fog_readings)   if fog_readings   else pd.DataFrame()
    df_cloud = pd.DataFrame(cloud_readings) if cloud_readings else pd.DataFrame()

    col_fog, col_cloud = st.columns(2)

    with col_fog:
        st.markdown("### 🌫️ Fog Database")
        st.caption(f"Stores every single reading — {fog_count} total")
        if not df_fog.empty:
            st.dataframe(df_fog[["id","sensor_id","timestamp","co2_ppm","co_ppm","pm25"]].head(20),
                         use_container_width=True)
        else:
            st.info("No fog readings yet.")

    with col_cloud:
        st.markdown("### ☁️ Cloud Database")
        st.caption(f"Stores only every 10th summary — {cloud_count} total")
        if not df_cloud.empty:
            st.dataframe(df_cloud[["id","sensor_id","timestamp","co2_ppm","co_ppm","pm25","reason"]].head(20),
                         use_container_width=True)
        else:
            st.info("No cloud readings yet.")

    st.divider()

    # Visual comparison chart
    if not df_fog.empty:
        st.subheader("📊 CO₂ Comparison — Fog DB vs Cloud DB")
        st.caption("Fog DB has all data points. Cloud DB has fewer but summarized points.")

        c1, c2 = st.columns(2)
        with c1:
            df_fog_plot = df_fog.sort_values("timestamp").tail(30)
            fig_f = px.line(df_fog_plot, x="timestamp", y="co2_ppm", color="sensor_id",
                            title=f"Fog DB — {len(df_fog_plot)} data points",
                            template="plotly_dark")
            fig_f.add_hline(y=1000, line_dash="dash", line_color="red")
            st.plotly_chart(fig_f, use_container_width=True)

        with c2:
            if not df_cloud.empty:
                df_cloud_plot = df_cloud.sort_values("timestamp").tail(30)
                fig_c = px.line(df_cloud_plot, x="timestamp", y="co2_ppm", color="sensor_id",
                                title=f"Cloud DB — {len(df_cloud_plot)} data points",
                                template="plotly_dark")
                fig_c.add_hline(y=1000, line_dash="dash", line_color="red")
                st.plotly_chart(fig_c, use_container_width=True)
            else:
                st.info("No cloud readings yet — generate more readings.")

        st.info("""
        **What this shows:**
        - **Fog DB** has full granular data — every reading from every sensor
        - **Cloud DB** has fewer entries — only aggregated summaries sent every 5 readings
        - This is exactly how real fog computing works: process everything locally, send only what's necessary to cloud
        """)


# ── Auto refresh ──────────────────────────────────────────────────────────────
if auto_refresh:
    time.sleep(3)
    st.rerun()