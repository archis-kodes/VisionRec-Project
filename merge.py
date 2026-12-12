import os
import shutil
import subprocess
import time

from led import trigger

FLAG_FILE = "/home/pi/save_now.flag"
CLIPS_DIR = "/home/pi/pending_clips"
VIDEOS_DIR = "/home/pi/pending_videos"
WORK_DIR = "/home/pi/.merge_work"

os.makedirs(CLIPS_DIR, exist_ok=True)
os.makedirs(VIDEOS_DIR, exist_ok=True)
os.makedirs(WORK_DIR, exist_ok=True)


def merge_clips(name):
    job_dir = os.path.join(WORK_DIR, name)
    try:
        # Oldest first; skip the newest clip because it is still being written
        clips = sorted(f for f in os.listdir(CLIPS_DIR) if f.endswith(".mp4"))
        clips = clips[:-1]

        if not clips:
            print("No finished clips to merge.")
            return False

        os.makedirs(job_dir, exist_ok=True)

        # Hard-link clips so cleaner.py can't delete them mid-merge
        linked = []
        for c in clips:
            src = os.path.join(CLIPS_DIR, c)
            dst = os.path.join(job_dir, c)
            try:
                try:
                    os.link(src, dst)
                except OSError:
                    shutil.copy2(src, dst)
                linked.append(dst)
            except FileNotFoundError:
                pass

        if not linked:
            print("Clips disappeared before merging.")
            return False

        list_file = os.path.join(job_dir, "list.txt")
        with open(list_file, "w") as f:
            for p in linked:
                f.write(f"file '{p}'\n")

        tmp_out = os.path.join(job_dir, "merged.mp4")
        result = subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error",
             "-f", "concat", "-safe", "0", "-i", list_file,
             "-c", "copy", tmp_out],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            print("ffmpeg failed:", result.stderr)
            return False

        final = os.path.join(VIDEOS_DIR, f"{name}.mp4")
        n = 1
        while os.path.exists(final):
            final = os.path.join(VIDEOS_DIR, f"{name}_{n}.mp4")
            n += 1

        os.replace(tmp_out, final)   # atomic move: uploader never sees a half-written file
        print(f"Saved {final} ({len(linked)} clips)")
        return True

    except Exception as e:
        print("Merge error:", e)
        return False
    finally:
        shutil.rmtree(job_dir, ignore_errors=True)


print("Merger started. Waiting for record flag...")

try:
    while True:
        if os.path.exists(FLAG_FILE):
            # Claim the flag by renaming it, then read the press timestamp
            claimed = FLAG_FILE + ".processing"
            try:
                os.replace(FLAG_FILE, claimed)
                with open(claimed) as f:
                    name = f.read().strip()
                os.remove(claimed)
            except OSError:
                time.sleep(0.2)
                continue

            if not name:
                name = time.strftime("%Y%m%d_%H%M%S")

            print(f"Flag received, merging for {name}...")
            if merge_clips(name):
                trigger("saved")     # 2 blinks

        time.sleep(0.2)

except KeyboardInterrupt:
    print("\nStopped.")
