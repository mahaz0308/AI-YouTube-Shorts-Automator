import csv
from pathlib import Path
from datetime import datetime
from moviepy.editor import VideoFileClip

def log_video(topic, title, video_path):
    video_path = Path(video_path)
    if not video_path.exists():
        print(f"[❌] File not found: {video_path}")
        return

    try:
        video = VideoFileClip(str(video_path))
        duration = round(video.duration, 2)
        video.close()
    except Exception as e:
        print(f"[❌] Could not read video duration: {e}")
        return

    log_path = Path("video_log.csv")
    write_header = not log_path.exists()

    with open(log_path, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if write_header:
            writer.writerow(["Timestamp", "Topic", "Title", "Duration", "Filename"])
        writer.writerow([
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            topic,
            title,
            duration,
            str(video_path.name)
        ])
    print(f"[📊] Logged: {video_path.name} ({duration}s)")
