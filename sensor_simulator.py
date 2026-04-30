import random
import time
from datetime import datetime

SENSOR_IDS = ["SENSOR_01", "SENSOR_02", "SENSOR_03"]

def generate_reading(sensor_id=None):
    """Generate a fake air quality sensor reading."""
    if sensor_id is None:
        sensor_id = random.choice(SENSOR_IDS)

    # Each parameter spikes independently with 15% probability
    # This means ~54% of readings are fully normal (0.85^5)
    # and only ~46% trigger at least one alert — realistic for air quality

    def val(normal_low, normal_high, spike_low, spike_high, spike_prob=0.15):
        if random.random() < spike_prob:
            return round(random.uniform(spike_low, spike_high), 2)
        return round(random.uniform(normal_low, normal_high), 2)

    return {
        "sensor_id":   sensor_id,
        "timestamp":   datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "co2_ppm":     val(400,  850,  1010, 1400, 0.08),  # threshold 1000
        "co_ppm":      val(0,    7,    10,   18,  0.07),   # threshold 9
        "pm25":        val(5,    28,   36,   90,  0.08),   # threshold 35
        "temperature": val(18,   36,   41,   44,  0.05),   # threshold 40
        "humidity":    val(30,   65,   81,   88,  0.05),   # threshold 80
    }

def generate_batch(n=10):
    """Generate n readings across all sensors."""
    return [generate_reading(SENSOR_IDS[i % len(SENSOR_IDS)]) for i in range(n)]


if __name__ == "__main__":
    print("Simulating sensor readings (Ctrl+C to stop)...\n")
    while True:
        reading = generate_reading()
        print(reading)
        time.sleep(2)