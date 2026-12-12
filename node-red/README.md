# Node-RED flow

The full flow export (`flows.json`) is not in this repo because it holds the MQTT password and the OpenWeatherMap API key. The code of every function node is in `function-nodes/`.

**Part 1: sensor data from the personal broker**
`mqtt in` (weather/ws01/telemetry, user `nodered`) → `split for dashboard` → 3 gauges, 2 charts, 5 text widgets
`mqtt in` (weather/ws01/status) → `online/offline` → station status

**Part 2: OpenWeatherMap every 10 minutes**
`inject` (every 10 min) → `OWM current URL` → `http request` → `parse current` → `http request` (5 day / 3 h, cnt=17) → `parse forecast` → 48 h charts, forecast table, `mqtt out` (weather/ws01/forecast, retained)

Put your own key in place of `YOUR_OWM_API_KEY` in `owm_current_url.js`.

Dashboard palette: `node-red-dashboard`. Dashboard URL: `http://<pi-address>:1880/ui`
