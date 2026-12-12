// OpenWeatherMap free API (current weather)
const KEY = "YOUR_OWM_API_KEY";
const LAT = -36.89, LON = 174.69;
msg.url = `https://api.openweathermap.org/data/2.5/weather?lat=${LAT}&lon=${LON}&units=metric&appid=${KEY}`;
flow.set("owm_key", KEY);
return msg;
