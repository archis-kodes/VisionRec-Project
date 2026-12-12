from gpiozero import Device
from gpiozero.pins.lgpio import LGPIOFactory
Device.pin_factory = LGPIOFactory()

from gpiozero import Button
from signal import pause
from datetime import datetime
import os
import subprocess

from led import trigger

RECORD_BUTTON_PIN = 17
UPLOAD_BUTTON_PIN = 27

FLAG_FILE = "/home/pi/save_now.flag"
UPLOAD_SCRIPT = "/home/pi/upload.py"
VENV_PYTHON = "/home/pi/venv/bin/python"     # same as: source venv/bin/activate; python

upload_proc = None


def record_callback():
    press_time = datetime.now().strftime("%Y%m%d_%H%M%S")
    print(f"Record button pressed at {press_time}")
    trigger("press")                          # 1 blink

    # Write timestamp atomically so merge.py never reads a half-written file
    tmp = FLAG_FILE + ".tmp"
    with open(tmp, "w") as f:
        f.write(press_time)
    os.replace(tmp, FLAG_FILE)


def upload_callback():
    global upload_proc
    print("Upload button pressed.")
    trigger("press")                          # 1 blink

    # Ignore the press if an upload is still running (avoids double uploads)
    if upload_proc is not None and upload_proc.poll() is None:
        print("Upload already running.")
        return

    # upload.py needs the venv; cwd matters because it reads secret/token.json by relative path
    upload_proc = subprocess.Popen([VENV_PYTHON, UPLOAD_SCRIPT], cwd="/home/pi")


record_button = Button(RECORD_BUTTON_PIN, pull_up=True, bounce_time=0.05)
upload_button = Button(UPLOAD_BUTTON_PIN, pull_up=True, bounce_time=0.05)

record_button.when_pressed = record_callback
upload_button.when_pressed = upload_callback

print("Button listener started. Waiting for presses...")
pause()
