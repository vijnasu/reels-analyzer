"""Download video reels from a shared Google Drive folder."""

import os
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from tqdm import tqdm
import io

from config import (
    DRIVE_FOLDER_ID,
    CREDENTIALS_FILE,
    TOKEN_FILE,
    DOWNLOAD_DIR,
    VIDEO_MIME_TYPES,
)

SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]
FOLDER_MIME = "application/vnd.google-apps.folder"
SHORTCUT_MIME = "application/vnd.google-apps.shortcut"


def authenticate():
    """Authenticate with Google Drive API and return credentials."""
    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDENTIALS_FILE):
                raise FileNotFoundError(
                    f"Missing {CREDENTIALS_FILE}. Download your OAuth credentials "
                    "from Google Cloud Console and place them in the project root."
                )
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())
    return creds


def list_videos(service, folder_id=DRIVE_FOLDER_ID):
    """List all videos recursively and preserve folder structure metadata."""

    video_extensions = {".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v", ".3gp"}

    def _list_children(parent_id):
        children = []
        query = f"'{parent_id}' in parents and trashed=false"
        page_token = None
        while True:
            response = (
                service.files()
                .list(
                    q=query,
                    spaces="drive",
                    fields="nextPageToken, files(id, name, mimeType, size, shortcutDetails(targetId,targetMimeType))",
                    pageToken=page_token,
                    supportsAllDrives=True,
                    includeItemsFromAllDrives=True,
                    corpora="allDrives",
                )
                .execute()
            )
            children.extend(response.get("files", []))
            page_token = response.get("nextPageToken")
            if not page_token:
                break
        return children

    def _resolve_shortcut(entry):
        if entry.get("mimeType") != SHORTCUT_MIME:
            return entry

        target = entry.get("shortcutDetails", {})
        target_id = target.get("targetId")
        target_mime = target.get("targetMimeType", "")
        if not target_id:
            return entry

        print(f"    ↳ Shortcut '{entry['name']}' -> target {target_id} ({target_mime})")
        return {
            "id": target_id,
            "name": entry["name"],
            "mimeType": target_mime,
            "size": entry.get("size"),
        }

    videos = []
    folders_scanned = 0

    def _walk(parent_id, rel_dir=""):
        nonlocal folders_scanned
        folders_scanned += 1

        for item in _list_children(parent_id):
            resolved = _resolve_shortcut(item)
            mime = resolved.get("mimeType", "")
            name = resolved.get("name", "")
            rel_path = os.path.join(rel_dir, name) if rel_dir else name

            if mime == FOLDER_MIME:
                _walk(resolved["id"], rel_path)
                continue

            ext = "." + name.lower().rsplit(".", 1)[-1] if "." in name else ""
            if mime in VIDEO_MIME_TYPES or ext in video_extensions:
                videos.append({
                    "id": resolved["id"],
                    "name": name,
                    "mimeType": mime,
                    "size": resolved.get("size"),
                    "relative_path": rel_path,
                })

    _walk(folder_id)
    print(f"  Scanned {folders_scanned} folder(s). Found {len(videos)} video file(s).")
    return videos


def download_video(service, file_id, file_name, relative_path=None, dest_dir=DOWNLOAD_DIR):
    """Download a single video file from Google Drive."""
    target_rel_path = relative_path or file_name
    dest_path = os.path.join(dest_dir, target_rel_path)
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)

    if os.path.exists(dest_path):
        print(f"  Already downloaded: {target_rel_path}")
        return dest_path

    try:
        request = service.files().get_media(fileId=file_id, supportsAllDrives=True)
        fh = io.BytesIO()
        downloader = MediaIoBaseDownload(fh, request)

        done = False
        pbar = tqdm(total=100, desc=f"  {target_rel_path}", unit="%", ncols=80)
        while not done:
            status, done = downloader.next_chunk()
            if status:
                pbar.update(int(status.progress() * 100) - pbar.n)
        pbar.update(100 - pbar.n)
        pbar.close()

        with open(dest_path, "wb") as f:
            f.write(fh.getvalue())

        return dest_path
    except Exception as e:
        print(f"  ERROR downloading {target_rel_path}: {e}")
        print(f"  Skipping this file.")
        return None


def download_all_videos():
    """Authenticate, list, and download all videos from the Drive folder."""
    print("Authenticating with Google Drive...")
    creds = authenticate()
    service = build("drive", "v3", credentials=creds)

    print(f"Listing videos in folder {DRIVE_FOLDER_ID}...")
    videos = list_videos(service)
    print(f"Found {len(videos)} video(s).\n")

    downloaded = []
    for video in videos:
        path = download_video(
            service,
            video["id"],
            video["name"],
            relative_path=video.get("relative_path"),
        )
        if path:  # skip files that failed to download
            downloaded.append({
                "id": video["id"],
                "name": video.get("relative_path", video["name"]),
                "path": path,
            })

    return downloaded


if __name__ == "__main__":
    results = download_all_videos()
    for r in results:
        print(f"  {r['name']} -> {r['path']}")
