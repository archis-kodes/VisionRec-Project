# Raspberry Pi 5 Dash-Cam Style Recorder

Continuously records 3-second clips from an OV5647 camera, keeps the last 10, and on a button press
merges them into one video. A second button uploads pending videos to Google Drive. One LED gives
feedback for every event.

## 1. Hardware

| Part | GPIO | Physical pin | Wiring |
|---|---|---|---|
| Record button | 17 | 11 | other leg to GND (internal pull-up is used) |
| Upload button | 27 | 13 | other leg to GND (internal pull-up is used) |
| LED | 22 | 15 | GPIO 22 → 330 Ω resistor → LED long leg; short leg → GND |
| Camera | CSI port | | Pi 5 uses the small 22-pin connector (use the 15→22 pin adapter cable) |

Check the camera: `rpicam-hello --list-cameras`

## 2. Files

| File | Runs with | Purpose |
|---|---|---|
| `led.py` | system python | **Only script that touches the LED.** Plays queued blink patterns. Also provides `trigger()` |
| `record.py` | system python | Records 3 s clips (1080p30, rotated 180°) into `pending_clips/` |
| `cleaner.py` | system python | Wipes `pending_clips/` at start, then keeps at most 10 files (checks every 1 s) |
| `merge.py` | system python | Waits for the record flag, merges clips into `pending_videos/<press_timestamp>.mp4` |
| `buttons.py` | system python | Listens to both buttons; sets flags and launches the upload |
| `upload.py` | **venv python** | Uploads `pending_videos/*.mp4` to Google Drive, deletes each after success |
| `install_services.sh` | bash | Creates and enables the systemd services |

## 3. How it works

```
 record.py ──► pending_clips/ ◄── cleaner.py (keeps 10)
                    │
 [Record button] ─► buttons.py ─► save_now.flag (contains press timestamp)
                                        │
                                   merge.py ─► pending_videos/20261212_101530.mp4
                                        
 [Upload button] ─► buttons.py ─► venv/bin/python upload.py ─► Google Drive

 record.py / buttons.py / merge.py / upload.py ──► led_queue/*.led ──► led.py ──► LED
```

**Recording.** `record.py` keeps the camera running and restarts only the encoder every 3 s, so the gap
between clips is tiny. Files are named `YYYYMMDD_HHMMSS.mp4` by start time. `cleaner.py` deletes the
oldest file whenever the count goes above 10.

**Merging.** A record press makes `buttons.py` write the press time into `/home/pi/save_now.flag`.
`merge.py` picks it up, skips the newest clip (still being written), hard-links the rest into a temp
folder (so the cleaner can't delete them mid-merge), joins them with `ffmpeg -c copy` (no re-encoding,
about a second), and atomically moves the result to `pending_videos/`. With 10 clips kept you get 9
finished clips, about 27 s of footage. If you press again during a merge, only the latest press is kept.

**Uploading.** An upload press makes `buttons.py` start `/home/pi/venv/bin/python /home/pi/upload.py`
with `cwd=/home/pi`. Running the venv's python is equivalent to `source venv/bin/activate && python upload.py`.
A second press while an upload is running is ignored. Each video is deleted only after a successful
upload, so failed ones are retried on the next press.

**LED queue.** No script except `led.py` opens GPIO 22, so "LED busy" cannot happen. To blink, a script
calls `trigger("pattern")`, which just creates a file such as `led_queue/00000001765...._press.led`
(written as `.tmp`, then renamed atomically). `led.py` plays the oldest flag first, deletes it, and
moves on, so overlapping events are queued and played in order with a 0.15 s gap. Flags older than
30 s are dropped (for example, leftovers from before a reboot).

## 4. LED patterns

| Pattern | Blinks | Meaning |
|---|---|---|
| `start` | 3 × 0.3 s | Recording started (once each time `record.py` starts) |
| `press` | 1 × 0.2 s | Any button pressed |
| `saved` | 2 × 0.2 s | Merged video saved to `pending_videos/` |
| `upload_ok` | 2 × 0.2 s | All videos uploaded |
| `error` | 3 × 0.1 s | Upload failed (no internet, auth error, Drive error, unreadable folder) |

No blink when there is nothing to merge or nothing to upload. Test any pattern by hand:

```bash
python3 /home/pi/led.py error
```

## 5. Setup

Put all files in `/home/pi`.

**System packages**

```bash
sudo apt update
sudo apt install -y python3-picamera2 python3-gpiozero python3-lgpio ffmpeg
```

**Venv for upload.py** (only `upload.py` uses it; it needs the Google libraries)

```bash
cd /home/pi
python3 -m venv venv
source venv/bin/activate
pip install google-api-python-client google-auth google-auth-oauthlib
deactivate
```

`upload.py` imports `led.py` only for `trigger()`, which uses the standard library, so the venv does
not need gpiozero.

**Google token.** Place your token at `/home/pi/secret/token.json`.

**Install autorun services**

```bash
bash /home/pi/install_services.sh                      # led, cleaner, record, merge, buttons
bash /home/pi/install_services.sh --with-boot-upload   # also upload once at every boot
```

Start order is handled for you: `led` first, `cleaner` before `record` (plus a 3 s delay) so the
cleaner's startup wipe never deletes a clip being recorded.

## 6. Everyday commands

```bash
systemctl status led cleaner record merge buttons
journalctl -u record -f                  # live log of one service
sudo systemctl restart buttons           # after editing a script
sudo systemctl stop record               # stop one
sudo systemctl disable --now record      # remove from autorun
ls /home/pi/pending_clips /home/pi/pending_videos /home/pi/led_queue
```

Manual upload from a terminal:

```bash
cd /home/pi && source venv/bin/activate && python upload.py
```

## 7. Settings you may want to change

| Setting | File | Default |
|---|---|---|
| Resolution / FPS / bitrate | `record.py` | 1920×1080, 30, 10 Mbps (720p: `(1280, 720)`, 5 Mbps) |
| Clip length | `record.py` | 3 s |
| Max clips kept | `cleaner.py` | 10 |
| Button / LED pins | `buttons.py`, `led.py` | 17, 27 / 22 |
| Blink patterns | `led.py` → `PATTERNS` | see table above |
| Drive folder / token | `upload.py` | `DRIVE_FOLDER_ID`, `secret/token.json` |
| Venv path | `buttons.py` → `VENV_PYTHON` | `/home/pi/venv/bin/python` |

All folders use absolute `/home/pi/...` paths. If your user is not `pi`, change them in every file and
in `install_services.sh`.

## 8. Troubleshooting

| Problem | Check |
|---|---|
| LED never blinks | `systemctl status led`; `python3 led.py press` then `ls led_queue` (empty = played). Check wiring and resistor direction |
| Flags pile up in `led_queue/` | `led` service isn't running |
| `GPIO busy` from `led.py` | A second copy is running: `ps aux \| grep led.py`, kill the manual one |
| No video appears after pressing record | `journalctl -u merge -f`. "No finished clips" means `record` hasn't produced a clip yet. Check `which ffmpeg` |
| Upload error blink every time | `journalctl` won't help here as upload is launched by `buttons`: run `cd /home/pi && venv/bin/python upload.py` by hand and read the message |
| `secret/token.json` not found | `upload.py` must start from `/home/pi` (the button launch does this) |
| Camera not found | Cable orientation, 22-pin adapter, `rpicam-hello --list-cameras` |
| Footage upside down | `Transform(hflip=1, vflip=1)` in `record.py` |
| Disk filling | `pending_videos/` only shrinks through uploads. Press upload regularly. Each video is about 100 MB at 10 Mbps |

## 9. Notes

- The Pi 5 has no hardware H.264 encoder; 1080p30 is software-encoded and handled fine by the CPU.
- Pressing record right after boot may say "No finished clips" until the first 3 s clip completes.
- Merged videos have a visible cut at clip joins only if the camera stalled; normally they play smoothly.
