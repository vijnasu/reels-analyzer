# Reels Analyzer

Automatically analyze Instagram/TikTok Reels from a shared Google Drive folder and generate **titles**, **captions**, and **high-reach hashtags** using local AI (Ollama LLaVA).

## How It Works

1. **Downloads** all video reels from a shared Google Drive folder
2. **Extracts** representative frames from each video (5 evenly-spaced frames)
3. **Analyzes** frames using Ollama's LLaVA vision model to understand content
4. **Generates** catchy titles, engaging captions, and 15 high-reach hashtags per reel
5. **Exports** results to CSV and Excel

## Prerequisites

- **Python 3.10+**
- **Ollama** installed and running with the `llava` model
- **Google Cloud** OAuth credentials (`client_secret.json`)

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Set up Ollama

```bash
# Install Ollama from https://ollama.com
ollama pull llava
ollama serve  # if not already running
```

### 3. Set up Google Drive API access

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a project (or use existing) and enable the **Google Drive API**
3. Create **OAuth 2.0 Client ID** credentials (Desktop application)
4. Download the credentials JSON and save as `client_secret.json` in this folder
5. On first run, a browser window will open for authentication

### 4. Configure (optional)

Edit `config.py` to change:
- `DRIVE_FOLDER_ID` — the Google Drive folder to scan
- `OLLAMA_MODEL` — the Ollama model to use (default: `llava`)
- `FRAMES_PER_VIDEO` — frames to extract per video (default: 5)

## Usage

```bash
python main.py
```

## Output

Results are saved to:
- `reels_analysis.csv` — CSV file
- `reels_analysis.xlsx` — Excel file

Each row contains:
| Column | Description |
|--------|-------------|
| Video File | Original file name |
| Duration (s) | Video duration in seconds |
| Title | AI-generated catchy title |
| Caption | Engaging caption with call-to-action |
| Hashtags | 15 high-reach hashtags with # prefix |
| Hashtag Count | Number of hashtags |
| AI Description | Detailed description of video content |

## Project Structure

```
Reels/
├── main.py              # Entry point — run this
├── config.py            # Configuration (folder ID, model, paths)
├── drive_downloader.py  # Google Drive authentication & download
├── frame_extractor.py   # OpenCV frame extraction
├── analyzer.py          # Ollama LLaVA analysis & content generation
├── exporter.py          # CSV/Excel export
├── requirements.txt     # Python dependencies
├── client_secret.json   # (you provide) Google OAuth credentials
├── downloads/           # (auto-created) Downloaded videos
└── frames/              # (auto-created) Extracted frames
```
