// One sensor JSON record -> values for each dashboard widget
const r = msg.payload;
if (!r || !r.readings || !r.derived) { node.warn("bad record"); return null; }
const d = r.derived;
flow.set("zambretti", { code: d.zambretti_code, text: d.zambretti, trend: d.tendency, mslp_hpa: d.mslp_hpa });
const tend = d.tendency_3h_hpa === null ? "need 3 h of data" : `${d.tendency_3h_hpa} hPa (${d.tendency}, ${d.tendency_rate})`;
return [
  { payload: r.readings.pressure_hpa },
  { payload: r.readings.temperature_c },
  { payload: r.readings.humidity_pct },
  { payload: d.mslp_hpa, topic: "Sensor MSLP" },
  { payload: r.readings.temperature_c, topic: "Sensor" },
  { payload: d.zambretti },
  { payload: tend },
  { payload: d.storm_warning ? "STORM WARNING - pressure falling fast" : "No warning" },
  { payload: `${d.dewpoint_c} °C  |  cloud base ~${d.cloud_base_m} m  |  altitude ${d.altitude_m} m` },
  { payload: r.timestamp }
];
