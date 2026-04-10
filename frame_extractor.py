"""Extract representative frames from video files using OpenCV."""

import glob
import os
import cv2
from config import FRAMES_DIR, FRAMES_PER_VIDEO


def _compute_frame_indices(total_frames, num_frames):
    """Compute evenly-spaced frame indices."""
    if num_frames <= 1:
        return [0]
    return [int(i * (total_frames - 1) / (num_frames - 1)) for i in range(num_frames)]


def extract_frames(video_path, num_frames=FRAMES_PER_VIDEO, output_dir=FRAMES_DIR):
    """
    Extract evenly-spaced frames from a video file.
    Smart: only extracts frames that don't already exist.
    If FRAMES_PER_VIDEO increased, only the new additional frames are extracted.
    Returns a list of saved frame file paths.
    """
    video_name = os.path.splitext(os.path.basename(video_path))[0]
    video_frames_dir = os.path.join(output_dir, video_name)
    os.makedirs(video_frames_dir, exist_ok=True)

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    duration = total_frames / fps if fps > 0 else 0

    if total_frames < num_frames:
        num_frames = max(1, total_frames)

    # Desired frame indices for the current FRAMES_PER_VIDEO
    desired_indices = _compute_frame_indices(total_frames, num_frames)

    # Check what already exists on disk
    existing_files = sorted(glob.glob(os.path.join(video_frames_dir, "frame_*.jpg")))
    existing_count = len(existing_files)

    # If we already have the exact number requested, reuse them as-is
    if existing_count >= num_frames:
        frame_paths = existing_files[:num_frames]
        print(f"  All {num_frames} frames already extracted — skipping.")
        cap.release()
        return {
            "video_name": video_name,
            "video_path": video_path,
            "duration_seconds": round(duration, 2),
            "total_frames": total_frames,
            "fps": round(fps, 2),
            "extracted_frames": frame_paths,
        }

    # We need more frames. Keep existing ones and extract only the new ones.
    # Determine which new indices (by position) still need extraction
    frame_paths = list(existing_files)  # keep what we have
    new_extracted = 0

    for idx in range(existing_count, num_frames):
        frame_idx = desired_indices[idx]
        frame_path = os.path.join(video_frames_dir, f"frame_{idx:03d}.jpg")

        if os.path.exists(frame_path):
            frame_paths.append(frame_path)
            continue

        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        ret, frame = cap.read()
        if ret:
            cv2.imwrite(frame_path, frame)
            frame_paths.append(frame_path)
            new_extracted += 1

    cap.release()

    if new_extracted > 0:
        print(f"  Extracted {new_extracted} new frame(s) (had {existing_count}, now {len(frame_paths)}).")
    else:
        print(f"  All {len(frame_paths)} frames already on disk — skipping.")

    return {
        "video_name": video_name,
        "video_path": video_path,
        "duration_seconds": round(duration, 2),
        "total_frames": total_frames,
        "fps": round(fps, 2),
        "extracted_frames": frame_paths,
    }


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python frame_extractor.py <video_path>")
        sys.exit(1)
    info = extract_frames(sys.argv[1])
    print(f"Extracted {len(info['extracted_frames'])} frames from {info['video_name']}")
    for p in info["extracted_frames"]:
        print(f"  {p}")
