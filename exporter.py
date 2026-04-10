"""Export analysis results to CSV."""

import os
import pandas as pd
from config import OUTPUT_FILE


def export_to_csv(results, output_path=OUTPUT_FILE):
    """
    Export a list of reel analysis results to a CSV file.

    Each result dict should have:
        - video_name, title, caption, hashtags (list), duration_seconds
    """
    rows = []
    for r in results:
        hashtags = r.get("hashtags", [])
        rows.append({
            "Video File": r.get("video_name", ""),
            "Duration (s)": r.get("duration_seconds", ""),
            "Audio Language": r.get("audio_language", ""),
            "Title": r.get("title", ""),
            "Caption": r.get("caption", ""),
            "Hashtags": " ".join(f"#{h}" for h in hashtags),
            "Hashtag Count": len(hashtags),
            "Transcript": r.get("transcript", ""),
            "AI Description": r.get("description", ""),
        })

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(output_path, index=False, encoding="utf-8-sig")

    print(f"\nResults saved to:")
    print(f"  CSV:   {output_path}")

    return output_path
