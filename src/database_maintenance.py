import time
import datetime
import logging
from src.database import DatabaseConnection

logger = logging.getLogger("DatabaseMaintenance")

class DatabaseMaintenanceManager:
    def __init__(self, db: DatabaseConnection):
        self.db = db

    def purge_30_day_rolling_logs(self) -> int:
        """
        30-Day Rolling Purge (PRD 1.3 / 10.1):
        All historical hourly tracking logs older than 30 days are autonomously incinerated.
        """
        try:
            if self.db.conn_type == "postgres":
                query = "DELETE FROM hourly_tracking_logs WHERE timestamp < NOW() - INTERVAL '30 days'"
                cursor = self.db.execute(query)
                deleted_count = cursor.rowcount if cursor else 0
            else:
                cutoff = (datetime.datetime.utcnow() - datetime.timedelta(days=30)).isoformat()
                query = "DELETE FROM hourly_tracking_logs WHERE timestamp < ?"
                cursor = self.db.execute(query, (cutoff,))
                deleted_count = cursor.rowcount if cursor else 0
                
            if deleted_count > 0:
                logger.info(f"[TTL Purge] Successfully incinerated {deleted_count} hourly tracking log records older than 30 days.")
            return deleted_count
        except Exception as e:
            logger.error(f"[TTL Purge] Error purging 30-day logs: {e}")
            return 0

    def purge_graveyard_failed_tracks(self) -> int:
        """
        Zero-Bloat Graveyard Purge (PRD 10.0):
        Ensures failed tracks (not passed floor by Hour 12) are permanently removed from database memory.
        """
        try:
            # Delete videos older than 13 hours that failed floor and are not VIP / God-Tier
            if self.db.conn_type == "postgres":
                cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=13)
                query = """
                DELETE FROM tracked_videos 
                WHERE first_seen_at < %s AND passed_floor = FALSE AND is_vip = FALSE AND is_god_tier = FALSE
                """
                cursor = self.db.execute(query, (cutoff,))
            else:
                cutoff = (datetime.datetime.utcnow() - datetime.timedelta(hours=13)).isoformat()
                query = """
                DELETE FROM tracked_videos 
                WHERE first_seen_at < ? AND passed_floor = 0 AND is_vip = 0 AND is_god_tier = 0
                """
                cursor = self.db.execute(query, (cutoff,))
                
            deleted = cursor.rowcount if cursor else 0
            if deleted > 0:
                logger.info(f"[Graveyard Purge] Wiped {deleted} failed/expired videos from database memory.")
            return deleted
        except Exception as e:
            logger.error(f"[Graveyard Purge] Error purging failed tracks: {e}")
            return 0

    def get_pending_timer_alarms(self) -> dict:
        """
        Centralized Master Timer Database (PRD 10.3):
        Queries tracked videos due for early kill (Hour 6) or final evaluation (Hour 12).
        """
        now_utc = datetime.datetime.now(datetime.timezone.utc)
        early_kill_due = []
        final_eval_due = []
        
        rows = self.db.fetchall("SELECT video_id, track_title, first_seen_at, passed_floor, is_vip, is_god_tier FROM tracked_videos")
        for row in rows:
            video_id = row["video_id"]
            first_seen = row["first_seen_at"]
            
            # Parse timestamp if string
            if isinstance(first_seen, str):
                try:
                    first_seen = datetime.datetime.fromisoformat(first_seen.replace("Z", "+00:00"))
                except Exception:
                    continue
                    
            if first_seen.tzinfo is None:
                first_seen = first_seen.replace(tzinfo=datetime.timezone.utc)
                
            elapsed_hours = (now_utc - first_seen).total_seconds() / 3600.0
            
            if 5.8 <= elapsed_hours <= 6.5 and not row["passed_floor"] and not row["is_vip"] and not row["is_god_tier"]:
                early_kill_due.append(video_id)
            elif elapsed_hours >= 11.8:
                final_eval_due.append(video_id)
                
        return {
            "early_kill_due": early_kill_due,
            "final_eval_due": final_eval_due
        }
