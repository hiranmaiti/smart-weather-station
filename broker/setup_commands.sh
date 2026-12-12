#!/usr/bin/env bash
# Commands used on the Pi to set up the broker and the sensor service.
# Replace <PASSWORD> with a strong, unique password for each user.

# MQTT users (hashed passwords)
sudo mosquitto_passwd -c -b /etc/mosquitto/passwd ws01-sensor <PASSWORD>
sudo mosquitto_passwd -b /etc/mosquitto/passwd nodered <PASSWORD>
sudo mosquitto_passwd -b /etc/mosquitto/passwd viewer <PASSWORD>
sudo chown mosquitto:mosquitto /etc/mosquitto/passwd /etc/mosquitto/acl
sudo chmod 600 /etc/mosquitto/passwd /etc/mosquitto/acl

# removed the old open listener from the main config, then restarted
sudo sed -i '/^listener 1883$/d; /^allow_anonymous true$/d' /etc/mosquitto/mosquitto.conf
sudo systemctl restart mosquitto

# security test: must say "not authorised"
mosquitto_pub -h localhost -t test -m hi

# sensor service
sudo systemctl daemon-reload
sudo systemctl enable --now weather-station
journalctl -u weather-station -f

# Node-RED dashboard nodes
cd ~/.node-red && npm install node-red-dashboard
sudo systemctl restart nodered
