import time
import random
import cloud_storage

# ── Thresholds ────────────────────────────────────────────────────────────────
THRESHOLDS = {
    "co2_ppm":     {"limit": 1000, "label": "CO2"},
    "co_ppm":      {"limit": 9,    "label": "CO"},
    "pm25":        {"limit": 35,   "label": "PM2.5"},
    "temperature": {"limit": 40,   "label": "Temperature"},
    "humidity":    {"limit": 80,   "label": "Humidity"},
}

# ── Fog Node assignments ───────────────────────────────────────────────────────
FOG_NODES = {
    "FOG_NODE_1": ["SENSOR_01"],   # Task: Data Aggregation
    "FOG_NODE_2": ["SENSOR_02"],   # Task: Anomaly Detection
    "FOG_NODE_3": ["SENSOR_03"],   # Task: AQI Calculation
}

FOG_NODE_TASKS = {
    "FOG_NODE_1": "Data Aggregation",
    "FOG_NODE_2": "Anomaly Detection",
    "FOG_NODE_3": "AQI Calculation",
}

# ── In-memory local storage per fog node ─────────────────────────────────────
_local_buffer = {
    "FOG_NODE_1": [],
    "FOG_NODE_2": [],
    "FOG_NODE_3": [],
}

# Previous readings for anomaly detection
_previous_readings = {}

# Bandwidth tracking
_bandwidth_stats = {"fog_handled": 0, "cloud_sent": 0}


# ── Helper: threshold alerts ──────────────────────────────────────────────────
def _check_thresholds(reading, processed_by):
    alerts = []
    for field, config in THRESHOLDS.items():
        if reading[field] > config["limit"]:
            alert = {
                "sensor_id":    reading["sensor_id"],
                "timestamp":    reading["timestamp"],
                "alert_type":   config["label"],
                "value":        reading[field],
                "threshold":    config["limit"],
                "processed_by": processed_by,
            }
            alerts.append(alert)
            cloud_storage.store_alert(alert)
    return alerts


# ── FOG NODE 1: Data Aggregation ──────────────────────────────────────────────
def _fog_node_1_aggregate(reading):
    """
    Collects readings locally. Every 5 readings, computes avg/min/max
    and sends ONE summary to cloud instead of 5 raw readings.
    """
    buf = _local_buffer["FOG_NODE_1"]
    buf.append(reading)
    cloud_storage.store_fog_reading(reading)  # save ALL to fog DB

    result = {"task": "aggregation", "status": "buffered", "buffer_size": len(buf)}

    # Smart sending: send immediately if alert, otherwise every 5th as summary
    has_alert = any(reading[f] > THRESHOLDS[f]["limit"] for f in THRESHOLDS)

    if has_alert:
        # Send this reading to cloud immediately
        cloud_storage.store_reading(reading, reason="alert")
        _bandwidth_stats["cloud_sent"] += 1
        result = {"task": "aggregation", "status": "alert_sent_immediately", "buffer_size": len(buf)}
    elif len(buf) >= 10:
        fields = ["co2_ppm", "co_ppm", "pm25", "temperature", "humidity"]
        summary = {
            "sensor_id": reading["sensor_id"],
            "timestamp": reading["timestamp"],
            "type": "aggregated_summary",
        }
        for f in fields:
            values = [r[f] for r in buf]
            summary[f] = round(sum(values) / len(values), 2)

        cloud_storage.store_reading(summary, reason="summary")
        _bandwidth_stats["cloud_sent"] += 1

        result = {
            "task": "aggregation",
            "status": "summary_sent",
            "readings_aggregated": len(buf),
            "averages": {f: summary[f] for f in fields},
        }
        buf.clear()

    return result


# ── FOG NODE 2: Anomaly Detection ─────────────────────────────────────────────
def _fog_node_2_anomaly(reading):
    """
    Compares current reading with previous one.
    If any value jumps by more than 30% suddenly -> anomaly alert.
    """
    sensor_id = reading["sensor_id"]
    prev = _previous_readings.get(sensor_id)
    anomalies = []

    if prev:
        fields = ["co2_ppm", "co_ppm", "pm25", "temperature", "humidity"]
        for f in fields:
            old_val = prev[f]
            new_val = reading[f]
            if old_val > 0:
                change_pct = abs(new_val - old_val) / old_val * 100
                if change_pct > 30:
                    anomaly = {
                        "sensor_id":    sensor_id,
                        "timestamp":    reading["timestamp"],
                        "alert_type":   f"ANOMALY_{f.upper()}",
                        "value":        round(new_val, 2),
                        "threshold":    round(old_val, 2),
                        "processed_by": "FOG_NODE_2",
                    }
                    anomalies.append(anomaly)
                    cloud_storage.store_alert(anomaly)

    _previous_readings[sensor_id] = reading
    cloud_storage.store_fog_reading(reading)  # save ALL to fog DB

    _local_buffer["FOG_NODE_2"].append(reading)

    # Smart sending: send immediately if alert, otherwise every 5th as summary
    has_alert = any(reading[f] > THRESHOLDS[f]["limit"] for f in THRESHOLDS)

    if has_alert:
        cloud_storage.store_reading(reading, reason="alert")
        _bandwidth_stats["cloud_sent"] += 1
    elif len(_local_buffer["FOG_NODE_2"]) >= 10:
        fields = ["co2_ppm", "co_ppm", "pm25", "temperature", "humidity"]
        buf = _local_buffer["FOG_NODE_2"]
        summary = {
            "sensor_id": reading["sensor_id"],
            "timestamp": reading["timestamp"],
            "type": "anomaly_node_summary",
        }
        for f in fields:
            summary[f] = round(sum(r[f] for r in buf) / len(buf), 2)
        cloud_storage.store_reading(summary, reason="summary")
        _bandwidth_stats["cloud_sent"] += 1
        _local_buffer["FOG_NODE_2"].clear()

    return {
        "task": "anomaly_detection",
        "anomalies_found": len(anomalies),
        "anomaly_details": anomalies,
    }


# ── FOG NODE 3: AQI Calculation ───────────────────────────────────────────────
def _calculate_aqi(co2, co, pm25):
    co2_score  = min((co2 / 2000) * 200, 200)
    co_score   = min((co / 50)   * 200, 200)
    pm25_score = min((pm25 / 250) * 200, 200)
    aqi = round((co2_score * 0.4) + (co_score * 0.35) + (pm25_score * 0.25), 1)
    return aqi


def _aqi_category(aqi):
    if aqi <= 50:   return "Good",           "🟢"
    if aqi <= 100:  return "Moderate",       "🟡"
    if aqi <= 200:  return "Unhealthy",      "🟠"
    if aqi <= 300:  return "Very Unhealthy", "🔴"
    return               "Hazardous",        "🚨"


def _fog_node_3_aqi(reading):
    """
    Calculates Air Quality Index from raw sensor values.
    Sends AQI-processed record to cloud every 5 readings.
    """
    aqi = _calculate_aqi(reading["co2_ppm"], reading["co_ppm"], reading["pm25"])
    category, icon = _aqi_category(aqi)

    _local_buffer["FOG_NODE_3"].append(reading)
    cloud_storage.store_fog_reading(reading)  # save ALL to fog DB

    # Smart sending: send immediately if alert, otherwise every 5th as avg summary
    has_alert = any(reading[f] > THRESHOLDS[f]["limit"] for f in THRESHOLDS)

    if has_alert:
        # Send immediately with AQI attached
        aqi_record = {
            "sensor_id":   reading["sensor_id"],
            "timestamp":   reading["timestamp"],
            "co2_ppm":     reading["co2_ppm"],
            "co_ppm":      reading["co_ppm"],
            "pm25":        reading["pm25"],
            "temperature": reading["temperature"],
            "humidity":    reading["humidity"],
            "type":        "aqi_alert",
        }
        cloud_storage.store_reading(aqi_record, reason="alert")
        _bandwidth_stats["cloud_sent"] += 1
        if aqi > 200:
            cloud_storage.store_alert({
                "sensor_id":    reading["sensor_id"],
                "timestamp":    reading["timestamp"],
                "alert_type":   f"AQI {category}",
                "value":        aqi,
                "threshold":    200,
                "processed_by": "FOG_NODE_3",
            })
    elif len(_local_buffer["FOG_NODE_3"]) >= 10:
        fields = ["co2_ppm", "co_ppm", "pm25", "temperature", "humidity"]
        buf = _local_buffer["FOG_NODE_3"]
        avg = {f: round(sum(r[f] for r in buf) / len(buf), 2) for f in fields}
        avg_aqi = _calculate_aqi(avg["co2_ppm"], avg["co_ppm"], avg["pm25"])
        aqi_record = {
            "sensor_id":   reading["sensor_id"],
            "timestamp":   reading["timestamp"],
            "co2_ppm":     avg["co2_ppm"],
            "co_ppm":      avg["co_ppm"],
            "pm25":        avg["pm25"],
            "temperature": avg["temperature"],
            "humidity":    avg["humidity"],
            "type":        "aqi_processed",
        }
        cloud_storage.store_reading(aqi_record, reason="summary")
        _bandwidth_stats["cloud_sent"] += 1
        _local_buffer["FOG_NODE_3"].clear()

    return {
        "task":     "aqi_calculation",
        "aqi":      aqi,
        "category": category,
        "icon":     icon,
    }


# ── Main process function ─────────────────────────────────────────────────────
def get_fog_node_for_sensor(sensor_id):
    for node, sensors in FOG_NODES.items():
        if sensor_id in sensors:
            return node
    nodes = list(FOG_NODES.keys())
    return nodes[hash(sensor_id) % len(nodes)]


def process_at_fog(reading):
    fog_node_id = get_fog_node_for_sensor(reading["sensor_id"])

    start = time.time()
    time.sleep(random.uniform(0.008, 0.02))

    alerts = _check_thresholds(reading, fog_node_id)

    if fog_node_id == "FOG_NODE_1":
        task_result = _fog_node_1_aggregate(reading)
    elif fog_node_id == "FOG_NODE_2":
        task_result = _fog_node_2_anomaly(reading)
    else:
        task_result = _fog_node_3_aqi(reading)

    fog_latency = round((time.time() - start) * 1000, 2)
    _bandwidth_stats["fog_handled"] += 1

    return alerts, fog_latency, fog_node_id, task_result


# ── Cloud comparison ──────────────────────────────────────────────────────────
def process_at_cloud(reading):
    start = time.time()
    time.sleep(random.uniform(0.10, 0.25))
    alerts = _check_thresholds(reading, "CLOUD")
    cloud_latency = round((time.time() - start) * 1000, 2)
    return alerts, cloud_latency


def run_comparison(reading):
    _, fog_latency, fog_node_id, _ = process_at_fog(reading)
    _, cloud_latency = process_at_cloud(reading)
    return {
        "fog_ms":      fog_latency,
        "cloud_ms":    cloud_latency,
        "fog_node":    fog_node_id,
        "improvement": f"{round((cloud_latency - fog_latency) / cloud_latency * 100, 1)}% faster",
    }


# ── Stats helpers ─────────────────────────────────────────────────────────────
def get_bandwidth_stats():
    total = _bandwidth_stats["fog_handled"]
    sent  = _bandwidth_stats["cloud_sent"]
    saved = total - sent
    pct   = round((saved / total * 100), 1) if total > 0 else 0
    return {
        "total_readings":      total,
        "cloud_sent":          sent,
        "fog_only":            saved,
        "bandwidth_saved_pct": pct,
    }


def get_fog_node_status():
    return [
        {
            "node":    node,
            "sensors": sensors,
            "task":    FOG_NODE_TASKS[node],
            "status":  "Active",
        }
        for node, sensors in FOG_NODES.items()
    ]