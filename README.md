# Reels Analyzer

Automatically analyze Instagram/TikTok Reels from a shared Google Drive folder — generates **titles**, **captions**, and **high-reach hashtags** using local AI. Supports **multilingual audio transcription** with language-aware content generation.

## Architecture

```mermaid
%%{init: {'theme': 'default', 'themeVariables': {'fontSize': '18px', 'fontFamily': 'arial'}}}%%
flowchart TD
    A["🌐 Google Drive<br/>Shared Folder"] -->|OAuth 2.0| B["📥 Download<br/>Videos"]
    B --> C["🎞️ Extract<br/>Frames"]
    B --> D["🔊 Extract<br/>Audio"]
    C -->|OpenCV| E["👁️ LLaVA<br/>Vision Analysis"]
    D -->|ffmpeg| F["🎙️ Whisper<br/>Transcription"]
    F --> G{"🗣️ Has Speech?"}
    G -->|Yes| H["🌍 Language-aware<br/>Prompt"]
    G -->|No| I["🖼️ Visual-only<br/>Prompt"]
    H --> E
    I --> E
    E -->|Ollama| J["✨ Generate Title<br/>Caption & Hashtags"]
    J --> K["📄 CSV Export"]
```

## Pipeline

```mermaid
%%{init: {'theme': 'default', 'themeVariables': {'fontSize': '24px', 'fontFamily': 'arial', 'actorFontSize': '20px', 'messageFontSize': '22px', 'loopTextFontSize': '20px', 'noteFontSize': '20px'}}}%%
sequenceDiagram
    participant U as 👤 User
    participant M as ⚙️ main.py
    participant GD as 🌐 Google Drive API
    participant FE as 🎞️ Frame Extractor
    participant AA as 🎙️ Audio Analyzer
    participant OL as 🧠 Ollama LLaVA
    participant EX as 📄 Exporter

    U->>M: python main.py
    M->>OL: Pre-flight check
    OL-->>M: ✓ Model ready

    M->>GD: Authenticate & list folder (recursive)
    GD-->>M: Video list (resolves shortcuts)

    loop Each Reel
        M->>M: Check analysis cache
        alt Cached
            M-->>M: Skip processing
        else Not cached
            M->>FE: Extract frames (incremental)
            FE-->>M: Frame paths
            M->>AA: Extract & transcribe audio
            AA-->>M: Transcript + language
            M->>OL: Frames + audio context
            OL-->>M: Title, caption, hashtags
            M->>M: Save to cache
        end
    end

    M->>EX: Export all results
    EX-->>U: downloads/reels_analysis.csv
```

## Smart Caching

Re-runs skip already-completed work automatically:

```mermaid
%%{init: {'theme': 'default', 'themeVariables': {'fontSize': '18px', 'fontFamily': 'arial'}}}%%
flowchart TD
    A["🎬 Start Processing Reel"] --> B{"💾 Analysis<br/>cached?"}
    B -->|Yes| C["✅ Load from .cache/<br/>Skip everything"]
    B -->|No| D{"🎞️ Frames<br/>extracted?"}
    D -->|All present| E["✅ Reuse frames"]
    D -->|Need more| F["📸 Extract only<br/>new frames"]
    E --> G{"🎙️ Audio<br/>transcribed?"}
    F --> G
    G -->|Cached| H["✅ Load transcript<br/>from audio/"]
    G -->|Not cached| I["🔄 Run Whisper"]
    H --> J["🧠 Run LLaVA Analysis"]
    I --> J
    J --> K["💾 Save to cache"]
    C --> L["✅ Done"]
    K --> L
```

| Layer | What's Cached | Invalidated When |
|-------|--------------|------------------|
| Video download | File on disk in `downloads/` | Manually deleted |
| Frame extraction | JPEGs in `frames/` | `FRAMES_PER_VIDEO` increased (extracts only new frames) |
| Audio transcription | JSON in `audio/` | `WHISPER_MODEL_SIZE` changed |
| Full analysis | JSON in `.cache/` | `FRAMES_PER_VIDEO` changed |

## Features

- **Recursive Drive scanning** — walks subfolders, preserves directory structure locally
- **Shortcut resolution** — handles Google Drive shortcuts transparently
- **Multilingual audio** — detects 25+ languages; generates captions in the audio's language (e.g. Hindi → Devanagari captions)
- **Speech vs music detection** — if no speech is found, analysis is purely visual
- **Incremental processing** — never re-downloads, re-extracts, or re-analyzes completed work
- **All local AI** — no API keys needed beyond Google Drive; runs Ollama + Whisper on your machine

## Prerequisites

| Tool | Purpose | Install |
|------|---------|---------|
| **Python 3.10+** | Runtime | [python.org](https://www.python.org/downloads/) |
| **Ollama** | LLaVA vision model | [ollama.com](https://ollama.com) |
| **ffmpeg** | Audio extraction | `winget install ffmpeg` or [ffmpeg.org](https://ffmpeg.org/download.html) |
| **Google Cloud OAuth** | Drive API access | [console.cloud.google.com](https://console.cloud.google.com/) |

## Setup

### 1. Clone & install dependencies

```bash
git clone https://github.com/vijnasu/reels-analyzer.git
cd reels-analyzer
pip install -r requirements.txt
```

### 2. Set up Ollama

```bash
ollama pull llava
ollama serve        # if not already running
```

### 3. Set up Google Drive API

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a project → enable **Google Drive API**
3. Create **OAuth 2.0 Client ID** (Desktop application)
4. Download the JSON → save as `client_secret.json` in the project root
5. First run opens a browser for one-time consent

### 4. Configure environment

```bash
cp .env.example .env
```

Edit `.env` with your values:

```env
DRIVE_FOLDER_ID=your_google_drive_folder_id_here
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llava
WHISPER_MODEL_SIZE=large-v3    # tiny | base | small | medium | large-v3
FRAMES_PER_VIDEO=10
```

> **Tip:** Extract the folder ID from your Drive URL:
> `https://drive.google.com/drive/folders/`**`1mJ1o242Qvvv...`** ← this part

### 5. Run

```bash
python main.py
```

## Output

Results are saved to `downloads/reels_analysis.csv`.

### CSV Columns

| Column | Description | Example |
|--------|-------------|---------|
| **Video File** | Relative path preserving Drive folder structure | `subfolder/reel_01.mp4` |
| **Duration (s)** | Video length in seconds | `28.5` |
| **Audio Language** | Detected spoken language, or "No speech" | `Hindi` |
| **Title** | AI-generated catchy title (in audio language) | `भगवान की अद्भुत लीला` |
| **Caption** | Engaging 2–4 sentence caption with CTA | `यह वीडियो आपका दिल छू लेगा...` |
| **Hashtags** | 15 high-reach hashtags with `#` prefix | `#reels #viral #हिंदी #trending ...` |
| **Hashtag Count** | Number of hashtags | `15` |
| **Transcript** | Full audio transcription (if speech detected) | `बागेश्वर धाम सरकार ने कहा...` |
| **AI Description** | Detailed visual description from LLaVA | `The video shows a spiritual gathering...` |

### Sample Output

| Video File | Duration (s) | Audio Language | Title | Hashtags |
|-----------|-------------|---------------|-------|----------|
| `reel_spiritual_01.mp4` | 32.1 | Hindi | भक्ति का असली अनुभव | `#reels #viral #भक्ति #trending #spiritual ...` |
| `reel_dance_02.mp4` | 15.8 | No speech | Epic Dance Moves You Need to See | `#reels #dance #viral #explorepage #fyp ...` |
| `folder_a/reel_03.mp4` | 45.0 | English | The Secret Nobody Talks About | `#reels #motivation #viral #trending ...` |

## Project Structure

```
reels-analyzer/
├── main.py               # Entry point — orchestrates the 4-step pipeline
├── config.py             # Configuration loaded from .env
├── drive_downloader.py   # Google Drive auth, recursive listing & download
├── frame_extractor.py    # OpenCV frame extraction (incremental)
├── audio_analyzer.py     # ffmpeg audio extraction + Whisper transcription
├── analyzer.py           # Ollama LLaVA vision analysis + content generation
├── exporter.py           # CSV export
├── requirements.txt      # Python dependencies
├── .env.example          # Environment template (copy to .env)
├── .gitignore            # Excludes secrets, data, caches
└── README.md
```

Auto-created at runtime (gitignored):

```
├── downloads/            # Downloaded videos (preserves Drive folder names)
│   └── reels_analysis.csv
├── frames/               # Extracted video frames
├── audio/                # Extracted WAV + transcription cache
├── .cache/               # Full analysis result cache
├── client_secret.json    # Your Google OAuth credentials
├── token.json            # Auto-generated auth token
└── .env                  # Your configuration
```

## License

MIT
