import logging
import datetime
from datetime import timedelta
from src.normalizer import get_base_song_title, clean_song_title
from src.database import DatabaseConnection

logger = logging.getLogger(__name__)

# Inverse format mapping definitions (PRD 7.1)
FORMAT_INVERSES = {
    "sped up": "slowed + reverb",
    "spedup": "slowed + reverb",
    "sped uup": "slowed + reverb",
    "spdup": "slowed + reverb",
    "spd up": "slowed + reverb",
    "slowed": "sped up",
    "slwed": "sped up",
    "slowed + reverb": "sped up",
    "rvrb": "sped up",
    "remix": "acapella",
    "acapella": "remix",
    "instrumental": "vocals only",
    "vocals only": "instrumental"
}

def check_title_clustering(db: DatabaseConnection, current_video_id: str, title: str) -> bool:
    """
    Title Clustering (PRD 7.0):
    Monitors the database for 5+ different underground channels uploading
    a variation of the same original pop song in the last 48 hours.
    Returns True if current video is part of a cluster, else False.
    """
    base_title = get_base_song_title(title)
    if not base_title:
        return False
        
    # Get all tracked videos in the last 48 hours
    if db.conn_type == "postgres":
        past_48h = datetime.datetime.now(datetime.timezone.utc) - timedelta(hours=48)
        query = """
        SELECT video_id, track_title, channel_id, passed_floor FROM tracked_videos
        WHERE first_seen_at >= %s
        """
        rows = db.fetchall(query, (past_48h,))
    else:
        past_48h = (datetime.datetime.utcnow() - timedelta(hours=48)).isoformat()
        query = """
        SELECT video_id, track_title, channel_id, passed_floor FROM tracked_videos
        WHERE first_seen_at >= ?
        """
        rows = db.fetchall(query, (past_48h,))

    # Find videos with matching base titles from DIFFERENT channels
    matching_channels = set()
    
    for row in rows:
        row_title = row["track_title"]
        row_channel = row["channel_id"]
        row_passed_floor = row["passed_floor"]
        
        # Must be from a valid channel
        if not row_channel:
            continue
            
        row_base_title = get_base_song_title(row_title)
        if row_base_title == base_title:
            # PRD: "The cluster is only validated... if the individual videos within that cluster are actively passing the 4k/12H baseline."
            # We count channels where videos are passing or have passed the baseline
            # (passed_floor = True or SQLite equivalent = 1)
            is_valid = (row_passed_floor is True or row_passed_floor == 1 or row["video_id"] == current_video_id)
            if is_valid:
                matching_channels.add(row_channel)
                
    cluster_size = len(matching_channels)
    is_clustered = cluster_size >= 5
    if is_clustered:
        logger.info(f"[CLUSTER] Title Cluster Detected for '{base_title}' across {cluster_size} distinct channels!")
        
    return is_clustered

def trigger_format_counter_strike(db: DatabaseConnection, title: str, artist: str) -> bool:
    """
    Format Counter-Strike (PRD 7.1):
    If a God-Tier track hits extreme velocity under a specific format modifier,
    trigger a silent, secondary hunt (high priority YouTube search) for the exact inverse format.
    """
    title_lower = title.lower()
    base_title = get_base_song_title(title)
    
    inverse_found = None
    # Identify if title contains any known format with an inverse
    for fmt, inv in FORMAT_INVERSES.items():
        if fmt in title_lower:
            inverse_found = inv
            break
            
    if not inverse_found:
        return False
        
    # Construct the inverse search query
    # E.g. "Cruel Summer sped up" -> "Cruel Summer slowed + reverb"
    inverse_query = f"{base_title} {inverse_found}"
    
    # Enqueue query into YouTube search queue with high priority (priority = 5)
    inserted = db.enqueue_youtube_search(inverse_query, priority=5, source="format_counter_strike")
    if inserted:
        logger.info(f"[COUNTER-STRIKE] FORMAT COUNTER-STRIKE TRIGGERED: Enqueued inverse search query: '{inverse_query}'")
        return True
        
    return False
