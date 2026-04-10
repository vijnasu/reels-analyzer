"""Extract audio from video and transcribe speech using Whisper."""

import json
import os
import subprocess
import numpy as np
from faster_whisper import WhisperModel

from config import AUDIO_DIR, WHISPER_MODEL_SIZE

# Lazy-loaded model singleton
_whisper_model = None

_NO_SPEECH_RESULT = {
    "has_speech": False, "language": "", "language_name": "",
    "transcript": "", "confidence": 0.0, "segments": [],
}


def _cache_path(video_path):
    """Return the path for the cached transcription JSON."""
    video_name = os.path.splitext(os.path.basename(video_path))[0]
    return os.path.join(AUDIO_DIR, f"{video_name}_transcript.json")


def _load_cache(video_path):
    """Load cached transcription if it exists and was made with the same model."""
    path = _cache_path(video_path)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if data.get("_model") == WHISPER_MODEL_SIZE:
            data.pop("_model", None)
            return data
        # Model changed — invalidate cache
        return None
    except (json.JSONDecodeError, OSError):
        return None


def _save_cache(video_path, result):
    """Save transcription result to JSON cache."""
    path = _cache_path(video_path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = {**result, "_model": WHISPER_MODEL_SIZE}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _get_model():
    """Load the Whisper model (cached after first call)."""
    global _whisper_model
    if _whisper_model is None:
        print(f"  Loading Whisper model ({WHISPER_MODEL_SIZE})...")
        _whisper_model = WhisperModel(
            WHISPER_MODEL_SIZE,
            device="cpu",
            compute_type="int8",
        )
    return _whisper_model


def extract_audio(video_path, output_dir=AUDIO_DIR):
    """
    Extract audio from a video file as a 16kHz mono WAV.
    Returns the path to the extracted audio file, or None if no audio track.
    """
    os.makedirs(output_dir, exist_ok=True)
    video_name = os.path.splitext(os.path.basename(video_path))[0]
    audio_path = os.path.join(output_dir, f"{video_name}.wav")

    if os.path.exists(audio_path):
        return audio_path

    try:
        result = subprocess.run(
            [
                "ffmpeg", "-y",
                "-i", video_path,
                "-vn",                  # no video
                "-acodec", "pcm_s16le", # 16-bit PCM
                "-ar", "16000",         # 16kHz sample rate
                "-ac", "1",             # mono
                audio_path,
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode != 0:
            # Check if "no audio" in stderr
            if "does not contain any stream" in result.stderr or "Output file is empty" in result.stderr:
                print("  No audio track found in video.")
                return None
            print(f"  ffmpeg warning: {result.stderr[-200:]}")
            # File might still be created even with warnings
            if not os.path.exists(audio_path) or os.path.getsize(audio_path) < 1000:
                return None
    except FileNotFoundError:
        print("  ERROR: ffmpeg not found. Install ffmpeg to enable audio analysis.")
        print("  Install: https://ffmpeg.org/download.html  or  winget install ffmpeg")
        return None
    except subprocess.TimeoutExpired:
        print("  Audio extraction timed out.")
        return None

    if not os.path.exists(audio_path) or os.path.getsize(audio_path) < 1000:
        return None

    return audio_path


def transcribe_audio(audio_path):
    """
    Transcribe audio using Whisper.

    Returns a dict:
        - has_speech: bool — whether meaningful speech was detected
        - language: str — detected language code (e.g. 'en', 'hi', 'es')
        - language_name: str — human-readable language name
        - transcript: str — full transcription text
        - confidence: float — average transcription confidence (0-1)
        - segments: list — individual segments with timestamps
    """
    if not audio_path or not os.path.exists(audio_path):
        return {"has_speech": False, "language": "", "language_name": "", "transcript": "", "confidence": 0.0, "segments": []}

    model = _get_model()

    segments_gen, info = model.transcribe(
        audio_path,
        beam_size=5,
        vad_filter=True,          # filter out non-speech
        vad_parameters=dict(
            min_silence_duration_ms=500,
            speech_pad_ms=200,
        ),
    )

    segments = []
    total_confidence = 0.0
    total_words = 0
    full_text_parts = []

    for seg in segments_gen:
        segments.append({
            "start": round(seg.start, 2),
            "end": round(seg.end, 2),
            "text": seg.text.strip(),
            "avg_logprob": seg.avg_logprob,
        })
        full_text_parts.append(seg.text.strip())
        # Convert log prob to pseudo-confidence
        seg_confidence = np.exp(seg.avg_logprob)
        word_count = max(1, len(seg.text.split()))
        total_confidence += seg_confidence * word_count
        total_words += word_count

    transcript = " ".join(full_text_parts)
    avg_confidence = total_confidence / total_words if total_words > 0 else 0.0

    # Determine if this is actual speech vs music/noise
    # Heuristics: low confidence + very few words = likely music/noise
    has_speech = (
        len(transcript.strip()) > 10
        and avg_confidence > 0.25
        and total_words >= 3
    )

    # Map language code to name
    lang_map = {
        "en": "English", "hi": "Hindi", "es": "Spanish", "fr": "French",
        "de": "German", "pt": "Portuguese", "it": "Italian", "ja": "Japanese",
        "ko": "Korean", "zh": "Chinese", "ar": "Arabic", "ru": "Russian",
        "ta": "Tamil", "te": "Telugu", "bn": "Bengali", "mr": "Marathi",
        "gu": "Gujarati", "kn": "Kannada", "ml": "Malayalam", "pa": "Punjabi",
        "ur": "Urdu", "th": "Thai", "vi": "Vietnamese", "tr": "Turkish",
    }
    detected_lang = info.language if info else ""
    lang_name = lang_map.get(detected_lang, detected_lang.title() if detected_lang else "Unknown")

    return {
        "has_speech": bool(has_speech),
        "language": detected_lang,
        "language_name": lang_name,
        "transcript": transcript,
        "confidence": round(float(avg_confidence), 3),
        "segments": segments,
    }


def analyze_audio(video_path):
    """
    Full audio pipeline: extract audio from video, then transcribe.
    Uses cached results if available (skips re-transcription).
    Returns transcription result dict.
    """
    # Check cache first
    cached = _load_cache(video_path)
    if cached is not None:
        if cached.get("has_speech"):
            print(f"  Audio: cached transcript ({cached['language_name']}, {cached['confidence']:.0%} confidence) — skipping.")
        else:
            print("  Audio: cached result (no speech) — skipping.")
        return cached

    print("  Extracting audio...")
    audio_path = extract_audio(video_path)

    if not audio_path:
        print("  No usable audio found.")
        _save_cache(video_path, _NO_SPEECH_RESULT)
        return dict(_NO_SPEECH_RESULT)

    print("  Transcribing audio with Whisper...")
    result = transcribe_audio(audio_path)

    # Cache the result
    _save_cache(video_path, result)

    if result["has_speech"]:
        print(f"  Speech detected ({result['language_name']}, confidence: {result['confidence']:.0%})")
        print(f"  Transcript preview: {result['transcript'][:100]}...")
    else:
        print("  No speech detected (music/ambient sound only).")

    return result


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python audio_analyzer.py <video_path>")
        sys.exit(1)
    result = analyze_audio(sys.argv[1])
    print(f"\nHas speech: {result['has_speech']}")
    print(f"Language: {result['language_name']} ({result['language']})")
    print(f"Confidence: {result['confidence']:.1%}")
    print(f"Transcript: {result['transcript']}")
