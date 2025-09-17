#!/usr/bin/env python3
import os
import time
from pathlib import Path
import json
import logging
from datetime import datetime
from typing import List, Tuple
import sys

# Fix UnicodeEncodeError on Windows consoles
try:
    sys.stdout.reconfigure(encoding='utf-8')
except AttributeError:
    pass  # For older Python versions, consider using `chcp 65001` in CMD manually

# Constants
TOPICS = ["AI", "CRYPTO", "TECH"]
BASE_DIR = Path("data/scripts")
FINAL_VIDEO_DIR = Path("data/final video")
THUMBNAIL_UPLOAD_DELAY = 300  # 5 minutes
MAX_UPLOAD_RETRIES = 3
INITIAL_RETRY_DELAY = 60  # 1 minute

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("youtube_upload.log", encoding="utf-8"),
        logging.StreamHandler(sys.stdout)
    ]
)

# Import your custom modules
from agents.fetch_youtube_trends import update_youtube_trends
from agents.ai_script_writer import generate_script
from agents.voiceover_generator import generate_voiceover
from agents.video_creator import create_video
from agents.fetch_broll_from_pexels import fetch_broll_for_topic
from agents.generate_thumbnail import generate_thumbnail
from agents.uploader import (
    upload_single_video,
    authenticate_youtube,
    load_channel_config
)
from agents.video_optimizer import optimize_video
from agents.ai_title_generator import generate_metadata  # ✅ Import AI metadata generator

def ensure_dir(path: Path) -> None:
    """Ensure directory exists."""
    path.mkdir(parents=True, exist_ok=True)

def upload_with_retry(upload_func, max_retries: int = MAX_UPLOAD_RETRIES, initial_delay: int = INITIAL_RETRY_DELAY) -> bool:
    """Attempt upload with exponential backoff on failures."""
    delay = initial_delay
    for attempt in range(1, max_retries + 1):
        try:
            upload_func()
            logging.info("✅ Upload completed successfully")
            return True
        except Exception as e:
            if "429" in str(e):
                logging.warning(f"⚠️ Rate limit hit (attempt {attempt}/{max_retries}). Waiting {delay} seconds...")
                time.sleep(delay)
                delay *= 2  # Exponential backoff
            else:
                logging.error(f"❌ Upload failed with unexpected error: {str(e)}")
                raise
    logging.error(f"❌ Failed after {max_retries} attempts")
    return False

def process_topic(topic: str, script_text: str, metadata: dict) -> Tuple[bool, str]:
    """Process a single topic through the entire pipeline."""
    topic_lower = topic.lower()
    topic_dir = BASE_DIR / topic_lower
    ensure_dir(topic_dir)

    # Define paths
    script_path = topic_dir / "script.txt"
    metadata_path = topic_dir / "metadata.json"
    audio_path = topic_dir / "voiceover.mp3"
    video_output_path = FINAL_VIDEO_DIR / f"{topic_lower}_final_video.mp4"

    try:
        # Save raw script & metadata
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(script_text)
        with open(metadata_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=4)

        logging.info(f"📝 Script saved to {script_path}")
        logging.info(f"📋 Metadata saved to {metadata_path}")

        # Optimize content
        logging.info(f"🔧 Optimizing content for {topic}...")
        optimize_video(script_path, metadata_path)

        # Generate title, hook, hashtags
        logging.info(f"🧠 Generating AI metadata for {topic}...")
        generate_metadata(topic_lower)

        # Reload updated metadata
        with open(metadata_path, "r", encoding="utf-8") as f:
            metadata = json.load(f)

        # Fetch B-roll footage
        logging.info(f"🎥 Downloading b-roll for: {topic} - {metadata['title']}...")
        fetch_broll_for_topic(topic_lower, metadata['title'], script_path)

        # Generate voiceover
        logging.info(f"🎙️ Generating voiceover for {script_path}...")
        generate_voiceover(topic)

        # Create video
        logging.info(f"🎬 Creating video for {topic}...")
        create_video(
            script_path=script_path,
            voice_path=audio_path,
            output_path=video_output_path,
            topic=topic
        )

        # Generate thumbnail (fallback to title or hook if "thumbnail_text" missing)
        thumbnail_text = metadata.get("thumbnail_text") or metadata.get("title") or metadata.get("hook")
        logging.info(f"🖼️ Generating thumbnail for: {thumbnail_text}")
        generate_thumbnail(topic_lower, thumbnail_text)

        return True, str(video_output_path)

    except Exception as e:
        logging.error(f"❌ Failed to process {topic}: {str(e)}", exc_info=True)
        return False, ""

def main():
    """Main execution function."""
    ensure_dir(FINAL_VIDEO_DIR)
    logging.info(f"[📈] Refreshing YouTube trending data...")
    update_youtube_trends()

    logging.info(f"[🖥️] Generating scripts...")
    results = generate_script()

    if not results:
        logging.error("❌ No scripts generated!")
        return

    processed_topics = []

    for topic, script_text, metadata in results:
        logging.info("\n" + "=" * 40)
        logging.info(f"🚀 Processing topic: {topic}")
        logging.info("=" * 40)

        success, video_path = process_topic(topic, script_text, metadata)
        if success:
            processed_topics.append(topic.lower())
        else:
            logging.warning(f"⚠️ Skipping upload for {topic} due to processing failure.")

    if processed_topics:
        logging.info(f"📤 Uploading {len(processed_topics)} successfully processed videos...")
        youtube = authenticate_youtube()
        config = load_channel_config()

        for topic in processed_topics:
            try:
                upload_with_retry(
                    lambda: upload_single_video(youtube, topic, config),
                    max_retries=MAX_UPLOAD_RETRIES,
                    initial_delay=INITIAL_RETRY_DELAY
                )
            except Exception as e:
                logging.error(f"❌ Failed to upload {topic.upper()} after retries: {str(e)}")
    else:
        logging.warning("⚠️ Skipping upload — no topics were successfully processed.")

    logging.info(f"\n🏁 Completed processing. {len(processed_topics)}/{len(results)} topics succeeded.")

if __name__ == "__main__":
    start_time = time.time()
    logging.info(f"🚀 Starting script execution at {datetime.now().isoformat()}")

    try:
        main()
    except Exception as e:
        logging.error(f"💥 Critical error: {str(e)}", exc_info=True)
    finally:
        duration = time.time() - start_time
        logging.info(f"⏱️ Script completed in {duration:.2f} seconds")
