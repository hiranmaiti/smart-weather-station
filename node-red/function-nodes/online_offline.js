msg.payload = (msg.payload && msg.payload.state === "online") ? "online" : "offline";
return msg;
