import time
from datetime import datetime, timedelta
from mongoengine import connect
from core.models import TrOtp
import schedule
import os

def cleanup_expired_otps():
    cutoff = datetime.utcnow() - timedelta(minutes=15)
    deleted = TrOtp.objects(created_at__lt=cutoff).delete()
    print(f"[OTP Cleanup] Deleted {deleted} OTP(s) older than 15 minutes at {datetime.utcnow()}")

def main():
    connect('simplicity_db')  # Adjust DB name if needed
    schedule.every(15).minutes.do(cleanup_expired_otps)
    print("[OTP Cleanup Scheduler] Started. Running every 15 minutes.")
    while True:
        schedule.run_pending()
        time.sleep(10)

if __name__ == "__main__":
    # Optional: daemonize if running in production
    # if os.fork():
    #     exit()
    main()
