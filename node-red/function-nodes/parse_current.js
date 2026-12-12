if (msg.statusCode !== 200) { node.error("OWM current failed: " + msg.statusCode + " " + JSON.stringify(msg.payload)); node.status({fill:"red",shape:"ring",text:"error " + msg.statusCode}); return null; }
const m = msg.payload.main;
const cur = { temperature_c: m.temp, humidity_pct: m.humidity, mslp_hpa: m.sea_level || m.pressure,
              wind_ms: msg.payload.wind ? msg.payload.wind.speed : 0, description: msg.payload.weather[0].description };
flow.set("owm_current", cur);
node.status({fill:"green",shape:"dot",text:`${cur.temperature_c} C, ${cur.mslp_hpa} hPa`});
const KEY = flow.get("owm_key");
const LAT = -36.89, LON = 174.69;
return [
  { payload: `${cur.description}, ${cur.temperature_c} °C, ${cur.humidity_pct} %, ${cur.mslp_hpa} hPa, wind ${cur.wind_ms} m/s` },
  { payload: cur.mslp_hpa, topic: "OpenWeatherMap MSLP" },
  { payload: cur.temperature_c, topic: "OpenWeatherMap" },
  { url: `https://api.openweathermap.org/data/2.5/forecast?lat=${LAT}&lon=${LON}&units=metric&cnt=17&appid=${KEY}` }
];
