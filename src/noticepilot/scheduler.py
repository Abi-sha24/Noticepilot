from __future__ import annotations

from datetime import datetime, timedelta

from apscheduler.schedulers.background import BackgroundScheduler


class NoticeScheduler:
    def __init__(self, poll_job, summary_job=None, timezone: str = "Asia/Kolkata"):
        self.scheduler = BackgroundScheduler(timezone=timezone)
        self.scheduler.add_job(poll_job, "interval", minutes=5, id="noticepilot-poll", max_instances=1)
        if summary_job:
            self.scheduler.add_job(summary_job, "cron", hour=8, minute=0, id="noticepilot-summary")

    def start(self) -> None:
        self.scheduler.start()

    def shutdown(self) -> None:
        self.scheduler.shutdown(wait=False)
