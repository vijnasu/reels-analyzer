#!/usr/bin/env python3
"""
Reels Analyzer — Main entry point.

Downloads reels from a shared Google Drive folder, extracts frames,
analyzes them with Ollama LLaVA, and exports titles, captions, and
high-reach hashtags to CSV/Excel.
"""

import json
import os
import sys
import time

from analyzer import analyze_reel, check_ollama_available
from audio_analyzer import analyze_audio
from config import FRAMES_PER_VIDEO
from drive_downloader import download_all_videos
from exporter import export_to_csv
from frame_extractor import extract_frames

CACHE_DIR = os.path.join(os.path.dirname(__file__), ".cache")


def _analysis_cache_path(video_name):
    """Return path for a cached analysis result."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    safe_name = video_name.replace(os.sep, "_")
    return os.path.join(CACHE_DIR, f"{safe_name}.json")


def _load_analysis_cache(video_name):
    """Load cached analysis if it exists and matches current settings."""
    path = _analysis_cache_path(video_name)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Invalidate if frame count changed (re-analyze with more visual context)
        if data.get("_frames_per_video") != FRAMES_PER_VIDEO:
            return None
        data.pop("_frames_per_video", None)
        return data
    except (json.JSONDecodeError, OSError):
        return None


def _save_analysis_cache(video_name, result):
    """Save analysis result to JSON cache."""
    path = _analysis_cache_path(video_name)
    data = {**result, "_frames_per_video": FRAMES_PER_VIDEO}
    # Remove non-serializable or very large fields
    data.pop("segments", None)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def main():
    print("=" * 60)
    print("  REELS ANALYZER")
    print("  Google Drive → Frames + Audio → AI Analysis → CSV")
    print("=" * 60)
    print()

    # --- Pre-flight checks ---
    print("[1/4] Checking Ollama availability...")
    status = check_ollama_available()
    if not status["ollama_running"]:
        print("ERROR: Ollama is not running. Start it with: ollama serve")
        sys.exit(1)
    if not status["model_available"]:
        print(f"ERROR: Model 'llava' not found. Pull it with: ollama pull llava")
        print(f"  Available models: {', '.join(status['available_models']) or 'none'}")
        sys.exit(1)
    print("  Ollama is running with llava model. ✓\n")

    # --- Download videos ---
    print("[2/4] Downloading reels from Google Drive...")
    videos = download_all_videos()
    if not videos:
        print("No videos found in the Drive folder.")
        sys.exit(0)
    print(f"  Downloaded {len(videos)} video(s). ✓\n")

    # --- Extract frames, analyze audio & generate content ---
    print("[3/4] Extracting frames, analyzing audio, and generating content...\n")
    results = []
    cached_count = 0
    for i, video in enumerate(videos, 1):
        print(f"--- Reel {i}/{len(videos)}: {video['name']} ---")

        # Check if this reel was already fully analyzed
        cached_result = _load_analysis_cache(video["name"])
        if cached_result is not None:
            print("  ✓ Full analysis cached — skipping all processing.")
            results.append(cached_result)
            cached_count += 1
            print(f"  Title:    {cached_result['title']}")
            print()
            continue

        # Extract frames (smart: only new ones)
        print("  Extracting frames...")
        frame_info = extract_frames(video["path"])
        print(f"  {len(frame_info['extracted_frames'])} frame(s) ready "
              f"({frame_info['duration_seconds']}s video)")

        # Analyze audio (smart: uses cache)
        audio_info = analyze_audio(video["path"])

        # Analyze with LLaVA (visual + audio context)
        print("  Generating content with LLaVA (this may take a minute)...")
        start = time.time()
        analysis = analyze_reel(
            frame_paths=frame_info["extracted_frames"],
            video_name=frame_info["video_name"],
            duration_seconds=frame_info["duration_seconds"],
            audio_info=audio_info,
        )
        elapsed = time.time() - start
        print(f"  Analysis complete in {elapsed:.1f}s")

        # Merge info
        result = {
            "video_name": video["name"],
            "duration_seconds": frame_info["duration_seconds"],
            "audio_language": audio_info.get("language_name", "") if audio_info.get("has_speech") else "No speech",
            "transcript": audio_info.get("transcript", "") if audio_info.get("has_speech") else "",
            **analysis,
        }
        results.append(result)

        # Cache for future runs
        _save_analysis_cache(video["name"], result)

        # Preview
        print(f"\n  Title:    {result['title']}")
        print(f"  Caption:  {result['caption'][:120]}...")
        print(f"  Hashtags: {' '.join('#' + h for h in result['hashtags'][:8])}...")
        print()

    # --- Export ---
    print("[4/4] Exporting results...")
    csv_path = export_to_csv(results)

    print("\n" + "=" * 60)
    print(f"  DONE! Analyzed {len(results)} reel(s) ({cached_count} from cache, {len(results) - cached_count} new).")
    print(f"  Results: {csv_path}")
    print("=" * 60)


if __name__ == "__main__":
    main()
