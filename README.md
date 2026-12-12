# Smart Weather Station ws01: IoT Weather Monitoring Prototype

A working IoT weather station built on a **Raspberry Pi 3B+** and a **Sense HAT**. It reads air pressure, temperature and humidity every 60 seconds and saves each reading as a JSON record in SQLite. It publishes every record to a **secured personal MQTT broker** (Mosquitto). A **Node-RED dashboard** shows the live data beside a **48-hour forecast** from OpenWeatherMap and a local **Zambretti** forecast worked out from the station's own pressure trend.

Group project, Master of Applied Technologies (IoT course, Part B), Unitec, November 2026.
Built by Hiranmoy Maiti with two teammates.

![Dashboard after the 24-hour test](docs/images/dashboard.png)

## Features

- Reads pressure (LPS25H), temperature and humidity (HTS221) every 60 s
- Corrects for CPU heat (`T = Ts − (Tcpu − Ts) / 1.5`) and a calibrated pressure offset (−10 hPa)
- Works out sea-level pressure, dew point, cloud base, altitude, air density and the 3-hour pressure trend
- Local **Zambretti forecast** (runs offline, with no internet needed)
- **Storm alert** when pressure falls 3 hPa or more in 3 hours
- One JSON record per reading (timestamp, readings, location, device label) in SQLite
- MQTT QoS 1, retained online/offline status, and a **Last Will** message
- Secured broker: no anonymous clients, hashed passwords, and a per-user **ACL**
- Node-RED dashboard: gauges, sensor vs OpenWeatherMap charts, and a 48 h forecast table
- Runs as a **systemd** service: starts on boot and restarts if it crashes

## Architecture

![Architecture](docs/images/architecture.png)

Four layers:

| Layer | What runs there |
|---|---|
| Perception | Sense HAT: LPS25H pressure sensor, HTS221 humidity/temperature sensor (I²C) |
| Edge | Raspberry Pi 3B+: Python service, SQLite, Mosquitto broker, Node-RED |
| Cloud | OpenWeatherMap current weather + 5 day / 3 hour forecast (HTTPS, every 10 min) |
| Application | Node-RED Dashboard; laptop with MQTT Explorer |

![Network](docs/images/network.png)

## Protocols and ports

| Protocol | Port | Used for |
|---|---|---|
| I²C | – | Sense HAT to the Pi |
| MQTT 3.1.1/5 (QoS 1, retained status, Last Will) | 1883 | Sensor → broker → Node-RED and laptop |
| HTTPS / REST (JSON) | 443 | Node-RED → OpenWeatherMap |
| HTTP / WebSocket | 1880 | Node-RED editor and dashboard |
| SSH | 22 | Remote setup |
| MQTT over TLS (planned) | 8883 | Bridge to HiveMQ Cloud |

## MQTT topics and access

| Topic | Content | Access |
|---|---|---|
| `weather/ws01/telemetry` | Full JSON record | `ws01-sensor` writes; `nodered`, `viewer` read |
| `weather/ws01/derived` | MSLP, dew point, trend, Zambretti, storm flag | `ws01-sensor` writes; `nodered`, `viewer` read |
| `weather/ws01/forecast` | Zambretti + OpenWeatherMap 48 h (retained) | `nodered` writes; `viewer` reads |
| `weather/ws01/status` | online/offline, Last Will (retained) | `ws01-sensor` writes; others read |

## Repository layout

```
sensor/
  weather_station.py     reads Sense HAT, builds JSON, saves to SQLite, publishes MQTT
  calc.py                weather formulas and Zambretti forecast
  config.example.ini     copy to config.ini and set your own password
  requirements.txt
broker/
  weather.conf           Mosquitto: no anonymous, password file, ACL, port 1883
  acl                    topic permissions per user
  setup_commands.sh      commands used to set up the broker and service
systemd/
  weather-station.service
node-red/
  function-nodes/        code of every Node-RED function node
docs/images/             screenshots and diagrams
```

## Setup (Raspberry Pi OS)

```bash
# 1. Packages
sudo apt install mosquitto mosquitto-clients python3-sense-hat python3-paho-mqtt

# 2. Config
cp sensor/config.example.ini sensor/config.ini    # set the MQTT password and db_path
# the service file uses user "comitup" and /home/comitup/...: change these to your own user and folder

# 3. Broker
sudo cp broker/weather.conf /etc/mosquitto/conf.d/
sudo cp broker/acl /etc/mosquitto/acl
# create users and restart: see broker/setup_commands.sh

# 4. Test once, then run as a service
python3 sensor/weather_station.py --config sensor/config.ini --once
sudo cp systemd/weather-station.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now weather-station
```

No Sense HAT? Run it with simulated data:

```bash
python3 sensor/weather_station.py --config sensor/config.ini --simulate --speedup 60
```

## Example JSON record

```json
{
  "device": "ws01-unitec",
  "timestamp": "2026-11-DDTHH:MM:SS+13:00",
  "location": {"name": "Avondale, Auckland", "lat": -36.89, "lon": 174.69, "elev_m": 40},
  "readings": {"pressure_hpa": 1016.07, "temperature_c": 28.11, "humidity_pct": 91.7},
  "raw": {"temp_sensor_c": "...", "humidity_raw_pct": "...", "cpu_temp_c": "..."},
  "derived": {"mslp_hpa": 1020.69, "altitude_m": 38.2, "dewpoint_c": 26.63, "cloud_base_m": 185,
              "air_density": 1.1597, "tendency_3h_hpa": null, "tendency": "unknown",
              "tendency_rate": "unknown", "zambretti_code": 11, "zambretti": "Fine weather",
              "storm_warning": false}
}
```

*(Real readings stored in November 2026. The derived values are worked out from those readings with `calc.py`. The trend is "unknown" until 3 hours of data exist.)*

## Results (24-hour test, November 2026, Avondale)

- **1,489 readings in 24 h 50 min**, with no gaps
- Sea-level pressure rose 6–7 hPa, the same rise OpenWeatherMap recorded. The largest 3-hour rise was +2.6 hPa, and the forecast moved to "Settled fine"
- **Pressure calibration:** a steady +10.09 hPa offset was found, then cut to **+0.08 hPa** after applying `pressure_offset = -10`
- Broker refused a client with no password ("not authorised")
- **Known limitation:** the corrected temperature still reads 11–12.5 °C high, because the Sense HAT sits on the Pi's CPU (average 59.5 °C)

| Calibration | Broker security |
|---|---|
| ![Calibration](docs/images/calibration.png) | ![Refused](docs/images/broker-refuses-anonymous.png) |

![Node-RED flow](docs/images/node-red-flow.png)

## Problems found and fixes

| Problem | Cause | Fix |
|---|---|---|
| Mosquitto failed to restart ("Address already in use") | Main `mosquitto.conf` already opened port 1883 with `allow_anonymous true` | Removed those lines; `weather.conf` now controls the listener and security |
| Temperature too high (raw 36.2 °C vs 21 °C outside) | Sense HAT sits on the Pi CPU | CPU heat correction (factor 1.5); humidity recalculated for the corrected temperature |
| Pressure 10 hPa too high | Fixed sensor offset | `pressure_offset = -10`; stored readings corrected so the 3 h trend shows no false storm |
| OpenWeatherMap One Call 3.0 not usable | Needs bank card details | Used the free current + 5 day / 3 hour APIs (17 steps = 48 h) |

## Future work

- Move the Sense HAT off the CPU with a ribbon cable, or use an outdoor sensor in a shelter
- Turn on TLS on the LAN and give every MQTT user its own password
- Add a TLS bridge to HiveMQ Cloud for access from anywhere
- Add an optional health alert for pressure drops of 6–10 hPa (linked to migraines)

## Security note

Passwords and the OpenWeatherMap API key are **not** in this repo. `config.ini` and the Node-RED `flows*.json` are git-ignored. Set your own values before running.
