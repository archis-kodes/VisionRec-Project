#!/bin/bash
# Creates and enables the systemd services. Run once:  bash install_services.sh
# Add --with-boot-upload to also upload pending videos once at every boot.
set -e

make_service() {   # name, description, ExecStart, After, extra line
  sudo tee /etc/systemd/system/$1.service > /dev/null <<SVC
[Unit]
Description=$2
After=$4
Wants=$4

[Service]
User=pi
WorkingDirectory=/home/pi
$5
ExecStart=$3
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
SVC
}

make_service led      "LED worker"         "/usr/bin/python3 -u /home/pi/led.py"      "multi-user.target" ""
make_service cleaner  "Clip cleaner"       "/usr/bin/python3 -u /home/pi/cleaner.py"  "multi-user.target" ""
make_service record   "Camera recorder"    "/usr/bin/python3 -u /home/pi/record.py"   "cleaner.service led.service" "ExecStartPre=/bin/sleep 3"
make_service merge    "Clip merger"        "/usr/bin/python3 -u /home/pi/merge.py"    "led.service" ""
make_service buttons  "Button listener"    "/usr/bin/python3 -u /home/pi/buttons.py"  "led.service" ""

if [ "$1" == "--with-boot-upload" ]; then
sudo tee /etc/systemd/system/upload.service > /dev/null <<SVC
[Unit]
Description=Upload pending videos at boot
After=network-online.target led.service
Wants=network-online.target

[Service]
Type=oneshot
User=pi
WorkingDirectory=/home/pi
ExecStart=/home/pi/venv/bin/python /home/pi/upload.py

[Install]
WantedBy=multi-user.target
SVC
fi

sudo systemctl daemon-reload
sudo systemctl enable --now led cleaner record merge buttons
if [ "$1" == "--with-boot-upload" ]; then sudo systemctl enable upload; fi

echo "Done. Check with: systemctl status led cleaner record merge buttons"
