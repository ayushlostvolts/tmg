import logging
from src.clickup import ClickUpClient
from src.database import DatabaseConnection

logger = logging.getLogger("Phase2Staging")

class Phase2StagingManager:
    """
    Phase 2 Staging Manager (PRD 10.2):
    Structures foundation data exports from the 'PREDATOR - Approved' zone in ClickUp.
    This provides clean, data-rich dataset records to train Phase 2 self-learning neural networks.
    """
    def __init__(self, db: DatabaseConnection, clickup: ClickUpClient):
        self.db = db
        self.clickup = clickup

    def export_approved_dataset_sample(self, task_payload: dict) -> dict:
        """
        Structures an approved task payload into a Phase 2 training feature dictionary.
        """
        return {
            "track_title": task_payload.get("track_title", ""),
            "artist_name": task_payload.get("artist_name", ""),
            "predator_score": task_payload.get("predator_score", 0),
            "views": task_payload.get("views", 0),
            "likes": task_payload.get("likes", 0),
            "comments_count": task_payload.get("comments_count", 0),
            "curve_type": task_payload.get("curve_type", "linear"),
            "curve_percentage": task_payload.get("curve_percentage", 0.0),
            "is_vip": task_payload.get("is_vip", False),
            "is_god_tier": task_payload.get("is_god_tier", False),
            "god_tier_reason": task_payload.get("god_tier_reason", None),
            "source_chart": task_payload.get("source_chart", ""),
            "phase2_target": "APPROVED_COVER_ACQUISITION"
        }
