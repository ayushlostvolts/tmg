import os
import time
import urllib.parse
import logging
import requests
import json
from src.config import CLICKUP_API_KEY, CLICKUP_LIST_ID, CLICKUP_ARCHIVE_LIST_ID
from src.normalizer import clean_song_title

logger = logging.getLogger(__name__)

class ClickUpClient:
    def __init__(self):
        self.api_key = CLICKUP_API_KEY
        self.list_id = CLICKUP_LIST_ID
        self.archive_list_id = CLICKUP_ARCHIVE_LIST_ID
        self.headers = {
            "Authorization": self.api_key,
            "Content-Type": "application/json"
        }
        self.is_mock = not self.api_key or self.api_key == "your_clickup_api_key_here"
        self.ayden_user_id = os.getenv("CLICKUP_USER_ID_AYDEN", "")
        self.trends_field_id = os.getenv("CLICKUP_TRENDS_FIELD_ID", "")
        
        if self.is_mock:
            logger.warning("ClickUp API Key not configured. Running in Mock/Dry-Run mode.")

    def check_duplicate_in_clickup(self, track_title: str) -> bool:
        """
        Duplicate Kill-Switch: Checks if the track title already exists in the
        Live Projects list or Master Archive list in ClickUp.
        """
        if self.is_mock:
            logger.info(f"[Mock ClickUp] Checking duplicate for title: '{track_title}' -> No duplicate found.")
            return False
            
        norm_title = clean_song_title(track_title)
        
        # Build target lists including primary and all archive lists (comma-separated support)
        target_lists = []
        if self.list_id:
            target_lists.append(self.list_id.strip())
        if self.archive_list_id:
            archive_ids = [lid.strip() for lid in self.archive_list_id.split(",") if lid.strip()]
            target_lists.extend(archive_ids)
            
        for list_id in target_lists:
            url = f"https://api.clickup.com/api/v2/list/{list_id}/task"
            params = {"archived": "false", "subtasks": "true"}
            try:
                response = requests.get(url, headers=self.headers, params=params, timeout=10)
                if response.status_code == 200:
                    tasks = response.json().get("tasks", [])
                    for task in tasks:
                        # Compare cleaned titles
                        task_name = task.get("name", "")
                        if clean_song_title(task_name) == norm_title:
                            logger.info(f"Duplicate found in ClickUp List {list_id}: '{task_name}' matches '{track_title}'")
                            return True
                else:
                    logger.error(f"ClickUp duplicate check failed for list {list_id}: {response.text}")
            except Exception as e:
                logger.error(f"Error checking duplicates in ClickUp: {e}")
                
        return False

    def generate_google_trends_url(self, track_title: str) -> str:
        """
        Generates direct Google Trends URL for search confirmation of God-Tier tracks.
        """
        encoded_query = urllib.parse.quote(track_title)
        return f"https://trends.google.com/trends/explore?q={encoded_query}"

    def create_synergy_task(self, payload: dict, is_god_tier: bool = False) -> dict:
        """
        Creates a ClickUp task for a high-velocity track showing cross-platform synergy (PRD 8.1 / 8.2).
        - Includes precise views, comment status, subscriber counts, and curve details.
        - Generates Google Trends URL and sets custom field if configured.
        - Tags A&R team members via comments for God-Tier tracks.
        """
        track_title = payload.get("track_title", "Unknown Title")
        artist_name = payload.get("artist_name", "Unknown Artist")
        views = payload.get("views", 0)
        likes = payload.get("likes", 0)
        comments_count = payload.get("comments_count", 0)
        comments_disabled = payload.get("comments_disabled", False)
        subscribers = payload.get("subscribers", 0)
        predator_score = payload.get("predator_score", 0)
        curve_percentage = payload.get("curve_percentage", 0.0)
        curve_type = payload.get("curve_type", "linear")
        source = payload.get("source_chart", "YouTube Sweep")
        god_reason = payload.get("god_tier_reason", "")
        
        # Check Zero-Comment Anomaly (PRD 6.1)
        # If Views > 50,000 and comments enabled, but comments count == 0
        zero_comment_anomaly = (views >= 50000 and not comments_disabled and comments_count == 0)

        # Prepare lean, data-rich description (PRD 8.1)
        description_lines = [
            f"=== PREDATOR SWARM INGESTION PAYLOAD ===",
            f"Track: {track_title}",
            f"Artist: {artist_name}",
            f"Ingestion Time: {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}",
            f"Source Hunt: {source}",
            f"----------------------------------------",
            f"Predator Score: {predator_score}/100",
            f"Current Views: {views:,}",
            f"Current Likes: {likes:,}",
            f"Current Comments: {'DISABLED' if comments_disabled else f'{comments_count:,}'}",
            f"Channel Subscribers: {subscribers:,}",
            f"vidIQ Growth Curve: {curve_type.upper()}",
            f"Velocity Jump (24H): {curve_percentage:.2f}%",
        ]
        
        if zero_comment_anomaly:
            description_lines.append("\n🚨 WARNING: #UNREALISTIC_RATIO (0 Comments with 50k+ Views) 🚨")
            
        trends_url = self.generate_google_trends_url(f"{track_title} {artist_name}")
        
        if is_god_tier:
            description_lines.append(f"\n⚠️ GOD-TIER VELOCITY OVERRIDE: {god_reason or 'True'} ⚠️")
            description_lines.append(f"Google Trends Verification: {trends_url}")
            
        description = "\n".join(description_lines)
        
        # Prepare tags
        tags = ["predator-pipeline"]
        if is_god_tier:
            tags.append("god-tier")
        if payload.get("is_vip", False):
            tags.append("vip-channel")
        if zero_comment_anomaly:
            tags.append("unrealistic-ratio")

        task_data = {
            "name": f"{track_title} - {artist_name}",
            "description": description,
            "priority": 1 if is_god_tier else 3, # 1 = Urgent, 3 = Normal
            "tags": tags
        }
        
        if self.is_mock:
            # Write to payload log file
            log_file = "clickup_payloads.log"
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(f"\n--- NEW TASK ({'GOD-TIER' if is_god_tier else 'STANDARD'}) ---\n")
                f.write(json.dumps(task_data, indent=2))
                f.write("\n")
                
            logger.info(f"[Mock ClickUp] Created task payload successfully. Logged to {log_file}")
            mock_task_id = f"mock_{int(time.time())}"
            
            if is_god_tier:
                tag_name = f"[mention:{self.ayden_user_id}]" if self.ayden_user_id else "@Ayden"
                self.add_task_comment(mock_task_id, f"{tag_name} GOD-TIER VELOCITY DETECTED: {god_reason or 'Override'}")
                
            return {"id": mock_task_id, "url": "https://clickup.com/mock-task"}

        # Real ClickUp API Call
        url = f"https://api.clickup.com/api/v2/list/{self.list_id}/task"
        try:
            response = requests.post(url, headers=self.headers, json=task_data, timeout=10)
            if response.status_code in [200, 201]:
                task = response.json()
                task_id = task.get("id")
                logger.info(f"Successfully created ClickUp task: {task_id}")
                
                # Set Google Trends URL column if field ID exists
                if is_god_tier and self.trends_field_id:
                    self.set_custom_field(task_id, self.trends_field_id, trends_url)
                
                # Tag A&R team members directly in comments (PRD 8.2)
                if is_god_tier:
                    tag_name = f"[mention:{self.ayden_user_id}]" if self.ayden_user_id else "@Ayden"
                    self.add_task_comment(task_id, f"{tag_name} GOD-TIER VELOCITY DETECTED: {god_reason or 'Override'}")
                    
                return task
            else:
                logger.error(f"Failed to create ClickUp task: {response.text}")
                raise Exception(f"ClickUp API failed: {response.text}")
        except Exception as e:
            logger.error(f"Error calling ClickUp API: {e}")
            raise e

    def set_custom_field(self, task_id: str, field_id: str, value: str):
        """
        Sets a custom field (column) value on a task.
        """
        if self.is_mock:
            logger.info(f"[Mock ClickUp] Set custom field {field_id} on task {task_id} to: {value}")
            return
            
        url = f"https://api.clickup.com/api/v2/task/{task_id}/field/{field_id}"
        field_data = {
            "value": value
        }
        try:
            response = requests.post(url, headers=self.headers, json=field_data, timeout=10)
            if response.status_code == 200:
                logger.info(f"Successfully set custom field {field_id} on task {task_id}")
            else:
                logger.error(f"Failed to set custom field: {response.status_code} - {response.text}")
        except Exception as e:
            logger.error(f"Error setting ClickUp custom field: {e}")

    def add_task_comment(self, task_id: str, comment_text: str):
        """
        Natively uses ClickUp API to post a comment and @tag designated A&R scouters (PRD 8.2).
        """
        if self.is_mock:
            logger.info(f"[Mock ClickUp] Posted comment on task {task_id}: '{comment_text}'")
            return
            
        url = f"https://api.clickup.com/api/v2/task/{task_id}/comment"
        comment_data = {
            "comment_text": comment_text,
            "assignee": None,
            "notify_all": True
        }
        try:
            response = requests.post(url, headers=self.headers, json=comment_data, timeout=10)
            if response.status_code in [200, 201]:
                logger.info(f"Comment successfully added to task {task_id}")
            else:
                logger.error(f"Failed to add comment to task {task_id}: {response.text}")
        except Exception as e:
            logger.error(f"Error adding ClickUp comment: {e}")
