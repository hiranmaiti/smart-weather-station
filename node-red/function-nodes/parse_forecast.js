// 17 steps x 3 h = 48 h ahead
if (msg.statusCode !== 200) { node.error("OWM forecast failed: " + msg.statusCode); node.status({fill:"red",shape:"ring",text:"error " + msg.statusCode}); return null; }
const list = msg.payload.list || [];
const temp = [], pres = [], pop = [], rows = [];
for (const it of list) {
  const t = it.dt * 1000;
  const p = it.main.sea_level || it.main.pressure;
  temp.push({ x: t, y: it.main.temp });
  pres.push({ x: t, y: p });
  pop.push({ x: t, y: Math.round((it.pop || 0) * 100) });
  rows.push({ time: new Date(t).toLocaleString("en-NZ", { timeZone: "Pacific/Auckland", weekday: "short", hour: "2-digit", minute: "2-digit" }),
              temp: it.main.temp.toFixed(1), rh: it.main.humidity, hpa: p,
              pop: Math.round((it.pop || 0) * 100), desc: it.weather[0].description });
}
node.status({ fill: "green", shape: "dot", text: `${rows.length} steps (48 h)` });
const z = flow.get("zambretti") || null;
const forecastMsg = { payload: { device: "ws01-unitec", timestamp: new Date().toISOString(),
    local_zambretti: z, owm_current: flow.get("owm_current") || null, owm_48h: rows } };
return [
  { payload: [{ series: ["Temperature °C", "Rain chance %"], data: [temp, pop], labels: [""] }] },
  { payload: [{ series: ["Sea-level pressure hPa"], data: [pres], labels: [""] }] },
  { payload: rows },
  forecastMsg
];
