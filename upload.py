import os
import sys
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

from led import trigger      # standard library only, works inside the venv

TOKEN_FILE = "secret/token.json"          # relative: run from /home/pi
DRIVE_FOLDER_ID = "1hinR7iVsygIO6i1xDXgAxqI9f8py5BxP"
PENDING_DIR = "/home/pi/pending_videos"
# PENDING_DIR = "pending_videos"

SCOPES = ["https://www.googleapis.com/auth/drive"]


def get_drive_service():
    creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    if not creds.valid:
        creds.refresh(Request())
        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())
    return build("drive", "v3", credentials=creds)


def upload_video(service, video_path):
    """Returns True if uploaded, False on any failure."""
    try:
        file_metadata = {
            "name": os.path.basename(video_path),
            "parents": [DRIVE_FOLDER_ID],
        }
        media = MediaFileUpload(video_path, mimetype="video/mp4", resumable=True)
        request = service.files().create(
            body=file_metadata, media_body=media, fields="id"
        )

        response = None
        while response is None:
            status, response = request.next_chunk()
            if status:
                print(f"  {int(status.progress() * 100)}% uploaded")

        print(f"Uploaded: {os.path.basename(video_path)} (id: {response['id']})")
        os.remove(video_path)
        return True

    except HttpError as e:
        print(f"Drive API error for {video_path}: {e}")
    except Exception as e:
        print(f"No internet or other error. Will retry later. ({e})")
    return False


def main():
    """Exit codes: 0 = all uploaded, 1 = failure, 2 = nothing to upload."""
    print("Uploading pending videos...")

    try:
        files = sorted(f for f in os.listdir(PENDING_DIR) if f.endswith(".mp4"))
    except Exception as e:
        print(f"Could not read {PENDING_DIR}: {e}")
        return 1

    if not files:
        print("No videos to upload.")
        return 2

    try:
        service = get_drive_service()
    except Exception as e:
        print(f"Could not authenticate. Will retry later. ({e})")
        return 1

    all_ok = True
    for filename in files:
        if not upload_video(service, os.path.join(PENDING_DIR, filename)):
            all_ok = False

    return 0 if all_ok else 1


if __name__ == "__main__":
    code = main()
    if code == 0:
        trigger("upload_ok")     # 2 blinks
    elif code == 1:
        trigger("error")         # 3 fast blinks
    sys.exit(code)
