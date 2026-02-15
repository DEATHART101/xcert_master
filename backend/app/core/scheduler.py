"""
Task scheduler for automated operations

Uses APScheduler for periodic tasks like certificate renewal
"""
import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

from app.config import settings

logger = logging.getLogger(__name__)


class TaskScheduler:
    """
    Singleton scheduler for background tasks
    """

    _instance = None
    _scheduler: AsyncIOScheduler = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._scheduler = AsyncIOScheduler()
        return cls._instance

    @classmethod
    def get_scheduler(cls) -> AsyncIOScheduler:
        """
        Get scheduler instance

        Returns:
            APScheduler instance
        """
        instance = cls()
        return instance._scheduler

    @classmethod
    def start(cls):
        """
        Start the scheduler and register tasks
        """
        if not settings.SCHEDULER_ENABLED:
            logger.info("Scheduler is disabled in settings")
            return

        scheduler = cls.get_scheduler()

        if scheduler.running:
            logger.warning("Scheduler is already running")
            return

        # Import task functions
        from app.tasks.renew_task import check_and_renew_certificates, cleanup_expired_certificates

        # Add certificate renewal check task (every hour)
        scheduler.add_job(
            check_and_renew_certificates,
            trigger=IntervalTrigger(hours=settings.RENEW_CHECK_INTERVAL_HOURS),
            id='check_and_renew_certificates',
            name='Check and renew certificates',
            replace_existing=True,
            max_instances=1
        )

        # Add cleanup task (daily at 3 AM)
        scheduler.add_job(
            cleanup_expired_certificates,
            trigger=CronTrigger(hour=settings.CLEANUP_HOUR, minute=0),
            id='cleanup_expired_certificates',
            name='Cleanup expired certificates',
            replace_existing=True,
            max_instances=1
        )

        # Start scheduler
        scheduler.start()

        logger.info("Scheduler started successfully")
        logger.info(f"Renewal check interval: every {settings.RENEW_CHECK_INTERVAL_HOURS} hour(s)")
        logger.info(f"Cleanup task scheduled at {settings.CLEANUP_HOUR}:00 daily")

    @classmethod
    def shutdown(cls):
        """
        Shutdown the scheduler
        """
        scheduler = cls.get_scheduler()

        if not scheduler.running:
            logger.warning("Scheduler is not running")
            return

        scheduler.shutdown()
        logger.info("Scheduler shutdown successfully")

    @classmethod
    def get_jobs(cls):
        """
        Get all scheduled jobs

        Returns:
            List of job objects
        """
        scheduler = cls.get_scheduler()
        return scheduler.get_jobs()
