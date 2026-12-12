"""
led.py - the ONLY script that touches the LED.

Run with no arguments  -> worker mode: watches the queue folder and plays
                          blink patterns one after another (FIFO).
Run with a pattern name -> sends that pattern to the queue (handy for testing):
                          python3 led.py start

Other scripts do:   from led import trigger ; trigger("press")
trigger() only creates a small flag file, so it never blocks and never
fails with "LED busy". Patterns pile up in the queue and play in order.
"""
import os
import sys
import time

LED_PIN = 22
QUEUE_DIR = "/home/pi/led_queue"
STALE_SECONDS = 30      # flags older than this are discarded (e.g. left over from before a reboot)
GAP_SECONDS = 0.15      # pause between two queued patterns so they stay distinguishable
POLL_SECONDS = 0.05

# name: (blinks, on_time, off_time)
PATTERNS = {
    "start":     (3, 0.3, 0.3),   # recording started
    "press":     (1, 0.2, 0.2),   # any button pressed
    "saved":     (2, 0.2, 0.2),   # merged video saved to pending_videos
    "upload_ok": (2, 0.2, 0.2),   # upload finished
    "error":     (3, 0.1, 0.1),   # upload failed / no internet
}


def trigger(pattern):
    """Queue a blink pattern by creating a flag file. Uses only the standard library."""
    if pattern not in PATTERNS:
        print(f"led: unknown pattern '{pattern}'")
        return False
    try:
        os.makedirs(QUEUE_DIR, exist_ok=True)
        name = f"{time.time_ns():020d}_{pattern}"
        tmp = os.path.join(QUEUE_DIR, name + ".tmp")
        final = os.path.join(QUEUE_DIR, name + ".led")
        open(tmp, "w").close()
        os.replace(tmp, final)          # atomic: the worker never sees a half-made flag
        return True
    except OSError as e:
        print(f"led: could not queue '{pattern}': {e}")
        return False


def run_worker():
    from gpiozero import Device, LED
    from gpiozero.pins.lgpio import LGPIOFactory
    Device.pin_factory = LGPIOFactory()

    os.makedirs(QUEUE_DIR, exist_ok=True)
    led = LED(LED_PIN)
    print(f"LED worker started on GPIO {LED_PIN}. Queue: {QUEUE_DIR}")

    try:
        while True:
            flags = sorted(f for f in os.listdir(QUEUE_DIR) if f.endswith(".led"))
            if not flags:
                time.sleep(POLL_SECONDS)
                continue

            flag = flags[0]                      # oldest first
            path = os.path.join(QUEUE_DIR, flag)

            try:
                age = time.time() - os.path.getmtime(path)
                os.remove(path)                  # remove first so a crash can't replay it forever
            except FileNotFoundError:
                continue

            if age > STALE_SECONDS:
                print(f"Dropped stale flag {flag}")
                continue

            pattern = flag[:-4].split("_", 1)[1]
            if pattern not in PATTERNS:
                continue

            blinks, on_time, off_time = PATTERNS[pattern]
            print(f"LED: {pattern}")
            for _ in range(blinks):
                led.on()
                time.sleep(on_time)
                led.off()
                time.sleep(off_time)
            time.sleep(GAP_SECONDS)

    except KeyboardInterrupt:
        print("\nLED worker stopped.")
    finally:
        led.off()
        led.close()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        ok = trigger(sys.argv[1])
        print("queued" if ok else f"valid patterns: {', '.join(PATTERNS)}")
    else:
        run_worker()
