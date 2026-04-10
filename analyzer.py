"""Analyze video frames using Ollama LLaVA model to generate titles, captions, and hashtags."""

import base64
import json
import requests
from config import OLLAMA_BASE_URL, OLLAMA_MODEL


def _encode_image(image_path):
    """Read an image file and return its base64 encoding."""
    with open(image_path, "rb") as f:
        return base64.b64encode(f.read()).decode("utf-8")


def _query_ollama(prompt, images=None):
    """Send a prompt (with optional images) to the Ollama API and return the response text."""
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
    }
    if images:
        payload["images"] = images

    resp = requests.post(
        f"{OLLAMA_BASE_URL}/api/generate",
        json=payload,
        timeout=300,
    )
    resp.raise_for_status()
    return resp.json().get("response", "").strip()


def analyze_reel(frame_paths, video_name, duration_seconds, audio_info=None):
    """
    Analyze a reel's extracted frames (and optional audio transcription)
    to produce a title, caption, and hashtags.

    Returns a dict with keys: title, caption, hashtags
    """
    # Encode all frames
    encoded_images = [_encode_image(p) for p in frame_paths]

    # --- Step 1: Describe the visual content ---
    description_prompt = (
        "You are analyzing frames from a short-form video reel. "
        "These frames are evenly sampled across the video. "
        "Describe what is happening in this video in detail: the scene, "
        "subjects, actions, mood, colors, setting, and any visible text or branding. "
        "Be specific and thorough."
    )
    description = _query_ollama(description_prompt, images=encoded_images)

    # --- Build audio context ---
    audio_context = ""
    caption_language_instruction = ""
    if audio_info and audio_info.get("has_speech"):
        lang = audio_info.get("language_name", "Unknown")
        lang_code = audio_info.get("language", "")
        transcript = audio_info.get("transcript", "")
        audio_context = f"""
AUDIO TRANSCRIPTION ({lang}):
\"{transcript}\"

The video contains spoken audio in {lang}. Use this transcription to deeply understand the video's message, context, and tone."""

        if lang_code == "hi":
            caption_language_instruction = (
                "CRITICAL LANGUAGE RULE: The audio is in Hindi. You MUST write the title and caption "
                "in Hindi using Devanagari script (हिंदी में लिखें). Do NOT write them in English or "
                "transliterated Hindi (romanized). Example: 'यह एक अद्भुत वीडियो है' NOT 'Yeh ek adbhut video hai'. "
                "Hashtags should be a mix of Hindi (Devanagari) and English for maximum reach."
            )
        else:
            caption_language_instruction = (
                f"CRITICAL LANGUAGE RULE: The audio is in {lang}. You MUST write the title and caption "
                f"in {lang} using its native script. Do NOT translate to English. "
                f"Hashtags should be a mix of {lang} and English for maximum reach."
            )
    else:
        audio_context = "\nAUDIO: No speech detected (music/ambient sound only). Base analysis purely on visuals."
        caption_language_instruction = "Write the title and caption in English."

    # --- Step 2: Generate title, caption, and hashtags ---
    generation_prompt = f"""Based on this video description and audio, generate social media content for an Instagram/TikTok reel.

VIDEO DESCRIPTION (from visual analysis):
{description}
{audio_context}

VIDEO DETAILS:
- File name: {video_name}
- Duration: {duration_seconds} seconds

{caption_language_instruction}

Respond in EXACTLY this JSON format (no markdown, no extra text):
{{
    "title": "A short, catchy, attention-grabbing title (5-10 words) — in the SAME language as the audio",
    "caption": "An engaging caption (2-4 sentences) in the SAME language as the audio. Hook viewers, tell a micro-story or evoke emotion. Include a call-to-action. If speech was detected, incorporate the spoken message naturally.",
    "hashtags": ["hashtag1", "hashtag2", "hashtag3", "hashtag4", "hashtag5", "hashtag6", "hashtag7", "hashtag8", "hashtag9", "hashtag10", "hashtag11", "hashtag12", "hashtag13", "hashtag14", "hashtag15"]
}}

HASHTAG RULES:
- Provide exactly 15 hashtags WITHOUT the # symbol
- Mix of broad/viral hashtags (1M+ posts) and niche-specific ones
- Include trending reel hashtags like: reels, viral, trending, explorepage, fyp
- Include content-specific hashtags relevant to what's shown in the video
- All lowercase, no spaces within hashtags
"""
    raw_response = _query_ollama(generation_prompt)

    # Parse the JSON response
    try:
        # Try to extract JSON from the response
        json_start = raw_response.find("{")
        json_end = raw_response.rfind("}") + 1
        if json_start >= 0 and json_end > json_start:
            result = json.loads(raw_response[json_start:json_end])
        else:
            raise ValueError("No JSON object found in response")
    except (json.JSONDecodeError, ValueError):
        # Fallback: return raw text as caption
        result = {
            "title": video_name,
            "caption": raw_response,
            "hashtags": ["reels", "viral", "trending", "explorepage", "fyp"],
        }

    # Ensure hashtags are clean
    hashtags = result.get("hashtags", [])
    hashtags = [h.lstrip("#").lower().replace(" ", "") for h in hashtags if h]

    return {
        "title": result.get("title", video_name),
        "caption": result.get("caption", ""),
        "hashtags": hashtags,
        "description": description,
    }


def check_ollama_available():
    """Check if Ollama is running and the required model is available."""
    try:
        resp = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=10)
        resp.raise_for_status()
        models = [m["name"] for m in resp.json().get("models", [])]
        model_available = any(OLLAMA_MODEL in m for m in models)
        return {
            "ollama_running": True,
            "model_available": model_available,
            "available_models": models,
        }
    except requests.ConnectionError:
        return {
            "ollama_running": False,
            "model_available": False,
            "available_models": [],
        }


if __name__ == "__main__":
    status = check_ollama_available()
    print(f"Ollama running: {status['ollama_running']}")
    print(f"Model '{OLLAMA_MODEL}' available: {status['model_available']}")
    if status["available_models"]:
        print(f"Available models: {', '.join(status['available_models'])}")
