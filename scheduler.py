import schedule
import time
import subprocess
from pathlib import Path

def job():
    venv_python = Path("myenv/Scripts/python.exe").resolve()
    try:
        print(f"[🚀] Running run_daily.py at scheduled time...")
        subprocess.run([str(venv_python), "run_daily.py"], check=True)
    except subprocess.CalledProcessError as e:
        print(f"[❌] Error running script: {e}")

# Adjusted to avoid overlap (based on ~45 min process time)
schedule.every().day.at("13:00").do(job)   # PK/IN before lunch
schedule.every().day.at("18:00").do(job)   # PK/IN + UK/EU evening
schedule.every().day.at("21:00").do(job)   # US EST/PST day time

print("[⏰] Scheduler running... Waiting for 1:00 PM, 6:00 PM, 10:00 PM PKT...")

while True:
    schedule.run_pending()
    time.sleep(60)
