import os
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

# Google Drive
DRIVE_FOLDER_ID = os.environ["DRIVE_FOLDER_ID"]
CREDENTIALS_FILE = os.path.join(os.path.dirname(__file__), "client_secret.json")
TOKEN_FILE = os.path.join(os.path.dirname(__file__), "token.json")

# Local paths
DOWNLOAD_DIR = os.path.join(os.path.dirname(__file__), "downloads")
FRAMES_DIR = os.path.join(os.path.dirname(__file__), "frames")
OUTPUT_FILE = os.path.join(DOWNLOAD_DIR, "reels_analysis.csv")

# Ollama
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llava")

# Frame extraction
FRAMES_PER_VIDEO = int(os.getenv("FRAMES_PER_VIDEO", "10"))

# Audio / Whisper
AUDIO_DIR = os.path.join(os.path.dirname(__file__), "audio")
WHISPER_MODEL_SIZE = os.getenv("WHISPER_MODEL_SIZE", "large-v3")

# Video MIME types to look for in Drive
VIDEO_MIME_TYPES = [
    "video/mp4",
    "video/quicktime",
    "video/x-msvideo",
    "video/x-matroska",
    "video/webm",
]
