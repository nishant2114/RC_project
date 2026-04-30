# 🌫️ Real-Time Air Quality Monitoring Using Fog Computing

A simulation-based project demonstrating **Fog Computing architecture** for real-time air quality monitoring. Built using Python and Streamlit.

---

## 📌 Project Overview

This project implements a **three-tier Fog Computing architecture** consisting of:

- **IoT Layer** — 3 simulated sensors generating CO2, CO, PM2.5, Temperature, and Humidity readings
- **Fog Layer** — 3 intelligent fog nodes processing data locally
- **Cloud Layer** — SQLite database storing only summaries and alerts

### Key Results
- ⚡ **87% faster** alert response — fog nodes respond in 8-20ms vs 100-250ms for cloud
- 💾 **65-70% bandwidth saved** — only alerts and summaries sent to cloud
- 🧠 **3 intelligent fog nodes** — each performing a unique task

---

## 🏗️ Architecture

```
IoT Layer          →        Fog Layer         →       Cloud Layer
─────────────────        ─────────────────         ─────────────────
SENSOR_01          →     FOG_NODE_1                 cloud_database.db
SENSOR_02          →     FOG_NODE_2                 (alerts + summaries)
SENSOR_03          →     FOG_NODE_3
                         fog_database.db
                         (all raw readings)
```

---

## 🖥️ Fog Nodes — What Each One Does

| Fog Node | Task | Description |
|---|---|---|
| FOG_NODE_1 | Data Aggregation | Buffers 10 readings, computes average, sends 1 summary to cloud |
| FOG_NODE_2 | Anomaly Detection | Detects sudden spikes >30% between consecutive readings |
| FOG_NODE_3 | AQI Calculation | Converts CO2/CO/PM2.5 into Air Quality Index score (0–500) |

---

## 📊 Smart Cloud-Sending Logic

```
New Reading Arrives
        ↓
Any threshold crossed?
    ├── YES → Send to cloud IMMEDIATELY (alert)
    └── NO  → Buffer locally → Send average every 10th reading (summary)
```

Each cloud entry has a `reason` column — either `alert` or `summary`.

---

## 🚨 Alert Thresholds

| Parameter | Normal Range | Alert Threshold |
|---|---|---|
| CO2 | 400 – 850 ppm | > 1000 ppm |
| CO | 0 – 7 ppm | > 9 ppm |
| PM2.5 | 5 – 28 µg/m³ | > 35 µg/m³ |
| Temperature | 18 – 36 °C | > 40 °C |
| Humidity | 30 – 65 % | > 80 % |

---

## 📁 Project Structure

```
project/
├── sensor_simulator.py   # Simulates IoT sensor readings
├── fog_node.py           # 3 intelligent fog nodes
├── cloud_storage.py      # Dual database management
├── dashboard.py          # Streamlit dashboard (5 tabs)
└── requirements.txt      # Python dependencies
```

---

## ⚙️ Setup & Installation

### 1. Clone the repository
```bash
git clone https://github.com/your-username/fog-computing-air-quality.git
cd fog-computing-air-quality
```

### 2. Create and activate virtual environment
```bash
# Create
python -m venv venv

# Activate (Windows CMD)
venv\Scripts\activate

# Activate (Git Bash / Mac / Linux)
source venv/Scripts/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Run the dashboard
```bash
streamlit run dashboard.py
```

The dashboard will open at `http://localhost:8501`

---

## 📱 Dashboard Features

| Tab | Description |
|---|---|
| 📈 Sensor Readings | Live line charts for all sensors with threshold lines |
| 🚨 Alerts | Color-coded alert log by type |
| ⚡ Fog vs Cloud Latency | Live latency test with bar chart |
| 🖥️ Fog Nodes | Node status, live task demo, bandwidth pie chart |
| 🗄️ Fog vs Cloud DB | Side-by-side database comparison |

---

## 🛠️ Tech Stack

- **Language:** Python 3.12
- **Dashboard:** Streamlit + Plotly
- **Database:** SQLite (via `sqlite3`)
- **Dependencies:** `streamlit`, `plotly`, `pandas`

---

## 📚 Subject

**Real-Time & Cloud Computing (RC)**
Department of Artificial Intelligence and Data Science
VIIT — 2025-2026

---

## 👥 Team

| Name | Roll No. | PRN |
|---|---|---|
| Member 1 | 472001 | 22210001 |
| Member 2 | 472002 | 22210002 |
| Member 3 | 472003 | 22210003 |
| Member 4 | 472004 | 22210004 |

---

## 📄 License

This project is for academic purposes only.
