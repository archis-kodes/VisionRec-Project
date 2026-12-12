import os
import time

# ---- Settings ----
FOLDER = "/home/pi/pending_clips"
MAX_FILES = 10
COOLDOWN = 1  # seconds between checks

os.makedirs(FOLDER, exist_ok=True)


def list_files():
    """Return full paths of files in FOLDER, oldest first."""
    paths = []
    for name in os.listdir(FOLDER):
        p = os.path.join(FOLDER, name)
        if os.path.isfile(p):
            paths.append(p)
    paths.sort(key=lambda p: (os.path.getmtime(p), p))
    return paths


def safe_remove(path):
    try:
        os.remove(path)
        print(f"Removed {path}")
    except FileNotFoundError:
        pass
    except OSError as e:
        print(f"Could not remove {path}: {e}")


# 1) Clear everything at startup
for f in list_files():
    safe_remove(f)
print(f"Cleared '{FOLDER}/'. Enforcing a limit of {MAX_FILES} files.")

# 2) Enforce the limit
try:
    while True:
        try:
            files = list_files()
        except FileNotFoundError:
            os.makedirs(FOLDER, exist_ok=True)
            files = []

        while len(files) > MAX_FILES:
            safe_remove(files.pop(0))   # remove oldest

        time.sleep(COOLDOWN)

except KeyboardInterrupt:
    print("\nStopped.")
