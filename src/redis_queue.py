import redis
import json
import logging
import os
from src.database import DatabaseConnection

logger = logging.getLogger(__name__)

class ClickUpTaskQueue:
    def __init__(self, db: DatabaseConnection):
        self.db = db
        self.redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        self.redis_client = None
        self.use_redis = False
        self.init_redis()

    def init_redis(self):
        try:
            # Connect to Redis server with a short socket timeout
            self.redis_client = redis.Redis.from_url(self.redis_url, socket_timeout=3)
            self.redis_client.ping()
            self.use_redis = True
            logger.info(f"Successfully connected to Redis task queue at {self.redis_url}.")
        except Exception as e:
            logger.warning(f"Redis connection failed ({e}). Falling back to Database-backed ClickUp queue.")
            self.use_redis = False
            self.redis_client = None

    def enqueue(self, payload: dict):
        """
        Pushes a task payload into the ClickUp queue (PRD 8.0).
        """
        payload_str = json.dumps(payload)
        if self.use_redis:
            try:
                self.redis_client.rpush("clickup_task_queue", payload_str)
                logger.info(f"[Redis Queue] Enqueued task: '{payload.get('track_title')}'")
                return True
            except Exception as e:
                logger.error(f"Redis write error ({e}). Re-initializing connection & falling back to DB.")
                self.use_redis = False
                
        # DB Fallback
        self.db.enqueue_clickup_task(payload_str)
        logger.info(f"[Database Queue] Enqueued task: '{payload.get('track_title')}'")
        return True

    def dequeue(self) -> tuple:
        """
        Retrieves the next task from the queue.
        Returns: (task_id, payload_dict)
        - For Redis, task_id is None (popped automatically).
        - For DB, task_id is the primary key to mark as completed/failed.
        """
        if self.use_redis:
            try:
                data = self.redis_client.lpop("clickup_task_queue")
                if data:
                    payload = json.loads(data.decode("utf-8") if isinstance(data, bytes) else data)
                    return None, payload
                return None, None
            except Exception as e:
                logger.error(f"Redis read error ({e}). Falling back to DB.")
                self.use_redis = False
                
        # DB Fallback: Get first pending task
        tasks = self.db.get_pending_clickup_tasks()
        if tasks:
            task = tasks[0]
            try:
                payload = json.loads(task["payload"])
                return task["id"], payload
            except Exception as parse_err:
                logger.error(f"Error parsing database queue payload: {parse_err}")
                self.db.update_clickup_task_status(task["id"], "failed")
                return None, None
        return None, None

    def mark_completed(self, task_id: int):
        """
        Marks a DB-backed task as completed. (Redis tasks are popped automatically).
        """
        if task_id is not None:
            self.db.update_clickup_task_status(task_id, "completed")

    def mark_failed(self, task_id: int, payload: dict = None):
        """
        Handles queue processing failure (e.g. ClickUp API down - Outage Failsafe, PRD 8.0).
        - Redis: pushes the task payload back to the front/tail of the queue.
        - DB: marks task as failed in table.
        """
        if self.use_redis and payload:
            try:
                # Push back to queue to retry later
                self.redis_client.rpush("clickup_task_queue", json.dumps(payload))
                logger.info(f"[Redis Queue] Re-enqueued failed task: '{payload.get('track_title')}'")
            except Exception as e:
                logger.error(f"Failed to re-enqueue task in Redis: {e}")
        elif task_id is not None:
            self.db.update_clickup_task_status(task_id, "failed")

    def get_pending_count(self) -> int:
        """
        Returns count of pending tasks in the queue.
        """
        if self.use_redis:
            try:
                return self.redis_client.llen("clickup_task_queue")
            except Exception:
                self.use_redis = False
                
        # DB Fallback
        query = "SELECT count(*) as count FROM clickup_task_queue WHERE status = 'pending'"
        row = self.db.fetchone(query)
        return row["count"] if row else 0
