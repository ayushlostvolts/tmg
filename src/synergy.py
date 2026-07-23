import json
import logging
import asyncio
from src.config import (
    MASTER_DICTIONARY_WHITELIST,
    RETENTION_DAYS
)
from src.database import DatabaseConnection
from src.normalizer import is_blacklisted, clean_song_title
from src.clickup import ClickUpClient
from src.redis_queue import ClickUpTaskQueue

logger = logging.getLogger(__name__)

class SynergyEngine:
    def __init__(self, db: DatabaseConnection, clickup: ClickUpClient, queue: ClickUpTaskQueue):
        self.db = db
        self.clickup = clickup
        self.queue = queue

    def process_scraped_tracks(self, tracks: list):
        """
        Processes all tracks scraped from Spotify, Shazam, Beatport, and Apple Music charts.
        1. Filters out blacklisted tracks (PRD 2.1).
        2. Logs chart placement.
        3. Saves to active search memory (retention, PRD 4.1).
        4. Executes Option B Injection queries to the YouTube search queue (PRD 4.0).
        """
        logger.info(f"Processing {len(tracks)} scraped tracks...")
        
        for item in tracks:
            title = item["track_title"]
            artist = item["artist_name"]
            chart_name = item["chart_name"]
            region = item.get("region_or_city", "Global")
            rank = item["rank"]
            
            # Skip blacklisted titles (PRD 2.1)
            if is_blacklisted(title):
                logger.info(f"Skipping blacklisted track: '{title}' by '{artist}'")
                continue
                
            # Log current placement in database
            self.db.log_chart_placement(chart_name, region, title, artist, rank)
            
            # Upsert into active search titles (for Option B search retention - PRD 4.1)
            self.db.upsert_active_search_title(title, artist, chart_name, RETENTION_DAYS)
            
            # Execute Option B Injection: cross-breed with whitelist keywords (PRD 4.0)
            self.inject_option_b_queries(title, artist, chart_name)

    def inject_option_b_queries(self, title: str, artist: str, source_chart: str):
        """
        Cross-breeds song title with the Whitelist dictionary formats/micro-genres
        and inserts the generated search queries into the YouTube search queue (PRD 4.0).
        """
        cleaned_title = clean_song_title(title)
        if not cleaned_title:
            return
            
        count = 0
        # Iterate over entire whitelisted dictionary keywords to generate search strings
        for keyword in MASTER_DICTIONARY_WHITELIST:
            query_str = f"{cleaned_title} {keyword}"
            # Standard priority is 0, God-Tier counter-strike is higher
            priority = 0
            inserted = self.db.enqueue_youtube_search(query_str, priority, f"option_b_{source_chart}")
            if inserted:
                count += 1
                
        if count > 0:
            logger.info(f"Option B: Enqueued {count} search queries for track '{title}'")
