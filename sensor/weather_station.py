#!/usr/bin/env python3
"""Smart Weather Station - Sense HAT -> JSON (SQLite) + MQTT (Mosquitto)."""
import argparse, configparser, json, logging, math, random, signal, sqlite3, sys, time
from datetime import datetime, timezone
from pathlib import Path

import paho.mqtt.client as mqtt
import calc

log = logging.getLogger("weather")
RANGES = {"pressure_hpa": (260, 1260), "temperature_c": (-40, 85), "humidity_pct": (0, 100)}


class SenseHatSensor:
    def __init__(self):
        from sense_hat import SenseHat
        self.sense = SenseHat()
        self.sense.low_light = True
        self.sense.clear()

    def read(self):
        return {"pressure_hpa": self.sense.get_pressure(),
                "temp_h": self.sense.get_temperature_from_humidity(),
                "temp_p": self.sense.get_temperature_from_pressure(),
                "humidity_pct": self.sense.get_humidity()}

    def show(self, trend):
        colours = {"rising": (0, 120, 0), "steady": (120, 90, 0),
                   "falling": (140, 0, 0), "unknown": (0, 0, 90)}
        self.sense.clear(colours.get(trend, (0, 0, 90)))

    def close(self):
        self.sense.clear()


class SimulatedSensor:
    def __init__(self, speedup=1.0):
        self.t0 = time.time(); self.speedup = speedup

    def read(self):
        h = (time.time() - self.t0) * self.speedup / 3600.0
        p = 1012.0 + 4.0 * math.sin(h / 6.0) + random.uniform(-0.05, 0.05)
        t = 24.0 + random.uniform(-0.2, 0.2)
        return {"pressure_hpa": p, "temp_h": t, "temp_p": t - 0.3, "humidity_pct": 55 + random.uniform(-1, 1)}

    def show(self, trend): pass
    def close(self): pass


def cpu_temp_c():
    try:
        return int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000.0
    except (OSError, ValueError):
        return None


class Store:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute("""CREATE TABLE IF NOT EXISTS readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT, epoch INTEGER NOT NULL,
            device TEXT NOT NULL, payload TEXT NOT NULL)""")
        self.db.execute("CREATE INDEX IF NOT EXISTS idx_epoch ON readings(epoch)")
        self.db.commit()

    def save(self, epoch, device, record):
        self.db.execute("INSERT INTO readings(epoch, device, payload) VALUES (?,?,?)",
                        (epoch, device, json.dumps(record)))
        self.db.commit()

    def mslp_near(self, epoch, window_s=900):
        row = self.db.execute(
            "SELECT payload FROM readings WHERE epoch BETWEEN ? AND ? ORDER BY ABS(epoch - ?) LIMIT 1",
            (epoch - window_s, epoch + window_s, epoch)).fetchone()
        return None if not row else json.loads(row[0])["derived"]["mslp_hpa"]


def make_client(cfg, base_topic, device):
    cid = f"{device}-sensor"
    try:
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cid)
    except AttributeError:
        client = mqtt.Client(client_id=cid)
    user = cfg.get("mqtt", "username", fallback="")
    if user:
        client.username_pw_set(user, cfg.get("mqtt", "password", fallback=""))
    if cfg.getboolean("mqtt", "tls", fallback=False):
        client.tls_set(ca_certs=cfg.get("mqtt", "cafile", fallback=None) or None)
    status_topic = f"{base_topic}/status"
    client.will_set(status_topic, json.dumps({"device": device, "state": "offline"}), qos=1, retain=True)

    def on_connect(c, userdata, flags, rc, *args):
        if getattr(rc, "value", rc) == 0:
            log.info("MQTT connected")
            c.publish(status_topic, json.dumps({"device": device, "state": "online"}), qos=1, retain=True)
        else:
            log.error("MQTT connect failed rc=%s", rc)

    def on_disconnect(c, userdata, *args):
        log.warning("MQTT disconnected, will retry")

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.reconnect_delay_set(min_delay=1, max_delay=60)
    client.max_queued_messages_set(1000)
    client.connect_async(cfg.get("mqtt", "host", fallback="localhost"),
                         cfg.getint("mqtt", "port", fallback=1883), keepalive=60)
    client.loop_start()
    return client, status_topic


def valid(readings):
    for k, (lo, hi) in RANGES.items():
        v = readings.get(k)
        if v is None or math.isnan(v) or not (lo <= v <= hi):
            return False, k
    return True, None


def build_record(cfg, raw, cpu, store, now_epoch):
    device = cfg.get("device", "label")
    elev = cfg.getfloat("device", "elev_m")
    factor = cfg.getfloat("sensor", "temp_factor", fallback=0)
    t_sensor = (raw["temp_h"] + raw["temp_p"]) / 2.0
    t_true = calc.correct_temp(t_sensor, cpu, factor) if cpu is not None else t_sensor
    rh_true = calc.correct_rh(raw["humidity_pct"], t_sensor, t_true)
    p = raw["pressure_hpa"] + cfg.getfloat("sensor", "pressure_offset", fallback=0)
    mslp = calc.mslp_hpa(p, t_true, elev)
    old = store.mslp_near(now_epoch - 3 * 3600)
    delta = None if old is None else mslp - old
    dew = calc.dew_point_c(t_true, rh_true)
    z = calc.zambretti(mslp, delta)
    return {
        "device": device,
        "timestamp": datetime.fromtimestamp(now_epoch, timezone.utc).astimezone().isoformat(timespec="seconds"),
        "location": {"name": cfg.get("device", "location_name", fallback=""),
                     "lat": cfg.getfloat("device", "lat"), "lon": cfg.getfloat("device", "lon"), "elev_m": elev},
        "readings": {"pressure_hpa": round(p, 2), "temperature_c": round(t_true, 2), "humidity_pct": round(rh_true, 1)},
        "raw": {"temp_sensor_c": round(t_sensor, 2), "humidity_raw_pct": round(raw["humidity_pct"], 1),
                "cpu_temp_c": None if cpu is None else round(cpu, 1)},
        "derived": {
            "mslp_hpa": round(mslp, 2),
            "altitude_m": round(calc.altitude_m(p, mslp), 1),
            "dewpoint_c": round(dew, 2),
            "cloud_base_m": round(calc.cloud_base_m(t_true, dew)),
            "air_density": round(calc.air_density(p, t_true, rh_true), 4),
            "tendency_3h_hpa": None if delta is None else round(delta, 2),
            "tendency": z["trend"],
            "tendency_rate": calc.tendency_rate(delta),
            "zambretti_code": z["code"],
            "zambretti": z["text"],
            "storm_warning": delta is not None and delta <= -3.0,
        },
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.ini")
    ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--speedup", type=float, default=1.0)
    ap.add_argument("--once", action="store_true")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = configparser.ConfigParser()
    if not cfg.read(args.config):
        sys.exit(f"config file not found: {args.config}")

    device = cfg.get("device", "label")
    base = cfg.get("mqtt", "base_topic", fallback=f"weather/{device}")
    interval = cfg.getint("sensor", "interval_s", fallback=60)
    simulate = args.simulate or cfg.getboolean("sensor", "simulate", fallback=False)
    sensor = SimulatedSensor(args.speedup) if simulate else SenseHatSensor()
    store = Store(cfg.get("storage", "db_path", fallback="data/weather.db"))
    client, status_topic = make_client(cfg, base, device)

    running = True
    def stop(*_):
        nonlocal running
        running = False
    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)

    log.info("started device=%s interval=%ss simulate=%s", device, interval, simulate)
    while running:
        start = time.time()
        try:
            raw = sensor.read()
            now = int(time.time())
            rec = build_record(cfg, raw, None if simulate else cpu_temp_c(), store, now)
            ok, bad = valid(rec["readings"])
            if not ok:
                log.warning("reading rejected, %s out of range: %s", bad, rec["readings"])
            else:
                store.save(now, device, rec)
                client.publish(f"{base}/telemetry", json.dumps(rec), qos=1)
                client.publish(f"{base}/derived", json.dumps(
                    {"device": device, "timestamp": rec["timestamp"], **rec["derived"]}), qos=1)
                sensor.show(rec["derived"]["tendency"])
                log.info("P=%.2f MSLP=%.2f T=%.2f RH=%.1f trend=%s Z=%s",
                         rec["readings"]["pressure_hpa"], rec["derived"]["mslp_hpa"],
                         rec["readings"]["temperature_c"], rec["readings"]["humidity_pct"],
                         rec["derived"]["tendency"], rec["derived"]["zambretti"])
        except Exception:
            log.exception("read cycle failed")
        if args.once:
            time.sleep(1)
            break
        while running and time.time() - start < interval:
            time.sleep(0.5)

    client.publish(status_topic, json.dumps({"device": device, "state": "offline"}), qos=1, retain=True)
    time.sleep(0.5)
    client.loop_stop()
    client.disconnect()
    sensor.close()
    log.info("stopped")


if __name__ == "__main__":
    main()
