from picamera2 import Picamera2
from picamera2.encoders import H264Encoder
from picamera2.outputs import FfmpegOutput
from libcamera import Transform
from datetime import datetime
import time
import os

from led import trigger

# ---- Settings ----
OUTPUT_DIR = "/home/pi/pending_clips"
CLIP_SECONDS = 3
RESOLUTION = (1280,720)   # use (1920,1080) for 1080p
FPS = 30
BITRATE = 5_000_000        # 5 Mbps (use 10_000_000 for 1080p)

os.makedirs(OUTPUT_DIR, exist_ok=True)

picam2 = Picamera2()

config = picam2.create_video_configuration(
    main={"size": RESOLUTION},
    controls={"FrameRate": FPS},
    transform=Transform(hflip=1, vflip=1),   # rotate 180 degrees
)
picam2.configure(config)
picam2.start()          # camera keeps running between clips

print(f"Recording {CLIP_SECONDS}s clips to '{OUTPUT_DIR}/'.")

first_clip = True

try:
    while True:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = os.path.join(OUTPUT_DIR, f"{timestamp}.mp4")

        encoder = H264Encoder(bitrate=BITRATE)
        output = FfmpegOutput(filename)

        picam2.start_encoder(encoder, output)

        if first_clip:
            trigger("start")        # 3 slow blinks, once per script start
            first_clip = False

        time.sleep(CLIP_SECONDS)
        picam2.stop_encoder()

        print(f"Saved {filename}")

except KeyboardInterrupt:
    print("\nStopping...")

finally:
    try:
        picam2.stop_encoder()
    except Exception:
        pass
    picam2.stop()
    picam2.close()
