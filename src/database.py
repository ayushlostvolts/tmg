import sqlite3
import psycopg2
from psycopg2.extras import RealDictCursor
import datetime
from datetime import timedelta
import logging
from src.config import (
    DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD, SQLITE_DB_PATH
)
from src.normalizer import clean_song_title

logger = logging.getLogger(__name__)

class DatabaseConnection:
    def __init__(self):
        self.conn_type = "sqlite"
        self.conn = None
        self.init_connection()

    def init_connection(self):
        # Try connecting to PostgreSQL first
        try:
            self.conn = psycopg2.connect(
                host=DB_HOST,
                port=DB_PORT,
                database=DB_NAME,
                user=DB_USER,
                password=DB_PASSWORD,
                connect_timeout=3
            )
            self.conn.autocommit = True
            self.conn_type = "postgres"
            logger.info("Successfully connected to PostgreSQL database.")
        except Exception as e:
            logger.warning(f"PostgreSQL connection failed ({e}). Falling back to SQLite at {SQLITE_DB_PATH}")
            self.conn = sqlite3.connect(str(SQLITE_DB_PATH), check_same_thread=False)
            self.conn.row_factory = sqlite3.Row
            self.conn_type = "sqlite"
            
        self.create_tables()

    def get_cursor(self):
        try:
            if self.conn_type == "postgres":
                # Check if connection is active, if not reconnect
                if self.conn.closed != 0:
                    self.init_connection()
                return self.conn.cursor(cursor_factory=RealDictCursor)
            else:
                return self.conn.cursor()
        except Exception:
            self.init_connection()
            if self.conn_type == "postgres":
                return self.conn.cursor(cursor_factory=RealDictCursor)
            else:
                return self.conn.cursor()

    def execute(self, query, params=None):
        cursor = self.get_cursor()
        try:
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            if hasattr(self.conn, 'commit'):
                self.conn.commit()
            return cursor
        except Exception as e:
            logger.error(f"Database execute error: {e} for query: {query}")
            raise e

    def fetchall(self, query, params=None):
        cursor = self.execute(query, params)
        rows = cursor.fetchall()
        cursor.close()
        if self.conn_type == "sqlite":
            return [dict(row) for row in rows]
        return rows

    def fetchone(self, query, params=None):
        cursor = self.execute(query, params)
        row = cursor.fetchone()
        cursor.close()
        if row and self.conn_type == "sqlite":
            return dict(row)
        return row

    def create_tables(self):
        # Create Tables depending on SQLite vs Postgres
        # We define postgres schemas and fallback to sqlite syntax
        
        if self.conn_type == "postgres":
            # Postgres Schema
            self.execute("""
            CREATE TABLE IF NOT EXISTS chart_logs (
                id SERIAL PRIMARY KEY,
                chart_name VARCHAR(100) NOT NULL,
                region_or_city VARCHAR(100) NOT NULL,
                track_title VARCHAR(255) NOT NULL,
                artist_name VARCHAR(255) NOT NULL,
                normalized_title VARCHAR(255) NOT NULL,
                rank INTEGER NOT NULL,
                scraped_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """)
            
            self.execute("""
            CREATE TABLE IF NOT EXISTS active_search_titles (
                normalized_title VARCHAR(255) NOT NULL,
                normalized_artist VARCHAR(255) NOT NULL,
                raw_title VARCHAR(255) NOT NULL,
                raw_artist VARCHAR(255) NOT NULL,
                source_chart VARCHAR(100) NOT NULL,
                last_seen_on_chart TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                retention_until TIMESTAMP WITH TIME ZONE NOT NULL,
                status VARCHAR(50) DEFAULT 'active',
                PRIMARY KEY (normalized_title, normalized_artist)
            );
            """)

            self.execute("""
            CREATE TABLE IF NOT EXISTS youtube_search_queue (
                id SERIAL PRIMARY KEY,
                query VARCHAR(500) UNIQUE NOT NULL,
                priority INTEGER DEFAULT 0,
                status VARCHAR(50) DEFAULT 'pending',
                source VARCHAR(100) NOT NULL,
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                processed_at TIMESTAMP WITH TIME ZONE
            );
            """)
            
            # Expanded table representing Phase 4 tracking database
            self.execute("""
            CREATE TABLE IF NOT EXISTS tracked_videos (
                video_id VARCHAR(50) PRIMARY KEY,
                track_title VARCHAR(255) NOT NULL,
                artist_name VARCHAR(255) NOT NULL,
                normalized_title VARCHAR(255) NOT NULL,
                channel_id VARCHAR(100),
                comments_disabled BOOLEAN DEFAULT FALSE,
                first_seen_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                floor_passed_at TIMESTAMP WITH TIME ZONE,
                last_pinged_at TIMESTAMP WITH TIME ZONE,
                views_1h INTEGER DEFAULT 0,
                views_12h INTEGER DEFAULT 0,
                comments_1h INTEGER DEFAULT 0,
                comments_12h INTEGER DEFAULT 0,
                likes_1h INTEGER DEFAULT 0,
                likes_12h INTEGER DEFAULT 0,
                subscribers INTEGER DEFAULT 0,
                predator_score INTEGER DEFAULT 0,
                passed_floor BOOLEAN DEFAULT FALSE,
                is_god_tier BOOLEAN DEFAULT FALSE,
                is_vip BOOLEAN DEFAULT FALSE
            );
            """)

            # VIP Channel list
            self.execute("""
            CREATE TABLE IF NOT EXISTS vip_channels (
                channel_id VARCHAR(100) PRIMARY KEY,
                channel_name VARCHAR(255),
                added_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
            );
            """)

            # Hourly logs for time-series velocity calculations
            self.execute("""
            CREATE TABLE IF NOT EXISTS hourly_tracking_logs (
                id SERIAL PRIMARY KEY,
                video_id VARCHAR(50) REFERENCES tracked_videos(video_id) ON DELETE CASCADE,
                timestamp TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                views INTEGER,
                likes INTEGER,
                comments INTEGER,
                subscribers INTEGER
            );
            """)

            # Queue table for ClickUp task drip feeding
            self.execute("""
            CREATE TABLE IF NOT EXISTS clickup_task_queue (
                id SERIAL PRIMARY KEY,
                payload TEXT NOT NULL,
                status VARCHAR(50) DEFAULT 'pending',
                created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                last_attempt_at TIMESTAMP WITH TIME ZONE
            );
            """)

            # Schema Migrations: Add new Phase 4 columns if they do not exist
            self.execute("ALTER TABLE tracked_videos ADD COLUMN IF NOT EXISTS channel_id VARCHAR(100);")
            self.execute("ALTER TABLE tracked_videos ADD COLUMN IF NOT EXISTS comments_disabled BOOLEAN DEFAULT FALSE;")
            self.execute("ALTER TABLE tracked_videos ADD COLUMN IF NOT EXISTS last_pinged_at TIMESTAMP WITH TIME ZONE;")
            self.execute("ALTER TABLE tracked_videos ADD COLUMN IF NOT EXISTS comments_1h INTEGER DEFAULT 0;")
            self.execute("ALTER TABLE tracked_videos ADD COLUMN IF NOT EXISTS comments_12h INTEGER DEFAULT 0;")
            self.execute("ALTER TABLE tracked_videos ADD COLUMN IF NOT EXISTS likes_1h INTEGER DEFAULT 0;")
            self.execute("ALTER TABLE tracked_videos ADD COLUMN IF NOT EXISTS likes_12h INTEGER DEFAULT 0;")
            self.execute("ALTER TABLE tracked_videos ADD COLUMN IF NOT EXISTS subscribers INTEGER DEFAULT 0;")
            self.execute("ALTER TABLE tracked_videos ADD COLUMN IF NOT EXISTS predator_score INTEGER DEFAULT 0;")
            self.execute("ALTER TABLE tracked_videos ADD COLUMN IF NOT EXISTS is_god_tier BOOLEAN DEFAULT FALSE;")
            self.execute("ALTER TABLE tracked_videos ADD COLUMN IF NOT EXISTS is_vip BOOLEAN DEFAULT FALSE;")
        else:
            # SQLite Schema
            self.execute("""
            CREATE TABLE IF NOT EXISTS chart_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chart_name TEXT NOT NULL,
                region_or_city TEXT NOT NULL,
                track_title TEXT NOT NULL,
                artist_name TEXT NOT NULL,
                normalized_title TEXT NOT NULL,
                rank INTEGER NOT NULL,
                scraped_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """)
            
            self.execute("""
            CREATE TABLE IF NOT EXISTS active_search_titles (
                normalized_title TEXT NOT NULL,
                normalized_artist TEXT NOT NULL,
                raw_title TEXT NOT NULL,
                raw_artist TEXT NOT NULL,
                source_chart TEXT NOT NULL,
                last_seen_on_chart TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                retention_until TIMESTAMP NOT NULL,
                status TEXT DEFAULT 'active',
                PRIMARY KEY (normalized_title, normalized_artist)
            );
            """)

            self.execute("""
            CREATE TABLE IF NOT EXISTS youtube_search_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query TEXT UNIQUE NOT NULL,
                priority INTEGER DEFAULT 0,
                status TEXT DEFAULT 'pending',
                source TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                processed_at TIMESTAMP
            );
            """)
            
            self.execute("""
            CREATE TABLE IF NOT EXISTS tracked_videos (
                video_id TEXT PRIMARY KEY,
                track_title TEXT NOT NULL,
                artist_name TEXT NOT NULL,
                normalized_title TEXT NOT NULL,
                channel_id TEXT,
                comments_disabled INTEGER DEFAULT 0,
                first_seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                floor_passed_at TIMESTAMP,
                last_pinged_at TIMESTAMP,
                views_1h INTEGER DEFAULT 0,
                views_12h INTEGER DEFAULT 0,
                comments_1h INTEGER DEFAULT 0,
                comments_12h INTEGER DEFAULT 0,
                likes_1h INTEGER DEFAULT 0,
                likes_12h INTEGER DEFAULT 0,
                subscribers INTEGER DEFAULT 0,
                predator_score INTEGER DEFAULT 0,
                passed_floor INTEGER DEFAULT 0,
                is_god_tier INTEGER DEFAULT 0,
                is_vip INTEGER DEFAULT 0
            );
            """)

            self.execute("""
            CREATE TABLE IF NOT EXISTS vip_channels (
                channel_id TEXT PRIMARY KEY,
                channel_name TEXT,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """)

            self.execute("""
            CREATE TABLE IF NOT EXISTS hourly_tracking_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                video_id TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                views INTEGER,
                likes INTEGER,
                comments INTEGER,
                subscribers INTEGER,
                FOREIGN KEY(video_id) REFERENCES tracked_videos(video_id) ON DELETE CASCADE
            );
            """)

            self.execute("""
            CREATE TABLE IF NOT EXISTS clickup_task_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                payload TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_attempt_at TIMESTAMP
            );
            """)

            # SQLite column migrations
            cursor = self.execute("PRAGMA table_info(tracked_videos)")
            columns = [row[1] for row in cursor.fetchall()]
            sqlite_cols = {
                "channel_id": "TEXT",
                "comments_disabled": "INTEGER DEFAULT 0",
                "last_pinged_at": "TIMESTAMP",
                "comments_1h": "INTEGER DEFAULT 0",
                "comments_12h": "INTEGER DEFAULT 0",
                "likes_1h": "INTEGER DEFAULT 0",
                "likes_12h": "INTEGER DEFAULT 0",
                "subscribers": "INTEGER DEFAULT 0",
                "predator_score": "INTEGER DEFAULT 0",
                "is_god_tier": "INTEGER DEFAULT 0",
                "is_vip": "INTEGER DEFAULT 0"
            }
            for col, col_def in sqlite_cols.items():
                if col not in columns:
                    self.execute(f"ALTER TABLE tracked_videos ADD COLUMN {col} {col_def}")

    # Log chart placement
    def log_chart_placement(self, chart_name: str, region_or_city: str, track_title: str, artist_name: str, rank: int):
        norm_title = clean_song_title(track_title)
        query = """
        INSERT INTO chart_logs (chart_name, region_or_city, track_title, artist_name, normalized_title, rank, scraped_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """ if self.conn_type == "postgres" else """
        INSERT INTO chart_logs (chart_name, region_or_city, track_title, artist_name, normalized_title, rank, scraped_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        now = datetime.datetime.now(datetime.timezone.utc) if self.conn_type == "postgres" else datetime.datetime.utcnow().isoformat()
        self.execute(query, (chart_name, region_or_city, track_title, artist_name, norm_title, rank, now))

    # Calculate Chart Jump Velocity (returns the rank delta over past X hours)
    def get_chart_jump_velocity(self, track_title: str, artist_name: str, chart_name: str, region: str, hours: int = 24) -> int:
        norm_title = clean_song_title(track_title)
        
        # Query rank from past hours (approximate to nearest log)
        if self.conn_type == "postgres":
            past_time = datetime.datetime.now(datetime.timezone.utc) - timedelta(hours=hours)
            query = """
            SELECT rank FROM chart_logs 
            WHERE normalized_title = %s AND chart_name = %s AND region_or_city = %s AND scraped_at <= %s
            ORDER BY scraped_at DESC LIMIT 1
            """
            row = self.fetchone(query, (norm_title, chart_name, region, past_time))
        else:
            past_time = (datetime.datetime.utcnow() - timedelta(hours=hours)).isoformat()
            query = """
            SELECT rank FROM chart_logs 
            WHERE normalized_title = ? AND chart_name = ? AND region_or_city = ? AND scraped_at <= ?
            ORDER BY scraped_at DESC LIMIT 1
            """
            row = self.fetchone(query, (norm_title, chart_name, region, past_time))
            
        if not row:
            return 0
            
        past_rank = row['rank']
        
        # Get current rank
        if self.conn_type == "postgres":
            query = """
            SELECT rank FROM chart_logs 
            WHERE normalized_title = %s AND chart_name = %s AND region_or_city = %s
            ORDER BY scraped_at DESC LIMIT 1
            """
            row_curr = self.fetchone(query, (norm_title, chart_name, region))
        else:
            query = """
            SELECT rank FROM chart_logs 
            WHERE normalized_title = ? AND chart_name = ? AND region_or_city = ?
            ORDER BY scraped_at DESC LIMIT 1
            """
            row_curr = self.fetchone(query, (norm_title, chart_name, region))
            
        if not row_curr:
            return 0
            
        current_rank = row_curr['rank']
        
        # A positive jump means rank decreased (e.g. from 49 to 12)
        # So jump = past_rank - current_rank
        return past_rank - current_rank

    # Upsert Active Search Title (for Retention & Option B searches)
    def upsert_active_search_title(self, track_title: str, artist_name: str, source_chart: str, retention_days: int = 3):
        norm_title = clean_song_title(track_title)
        norm_artist = clean_song_title(artist_name)
        
        if self.conn_type == "postgres":
            now = datetime.datetime.now(datetime.timezone.utc)
            retention_time = now + timedelta(days=retention_days)
            query = """
            INSERT INTO active_search_titles (normalized_title, normalized_artist, raw_title, raw_artist, source_chart, last_seen_on_chart, retention_until, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'active')
            ON CONFLICT (normalized_title, normalized_artist) DO UPDATE SET
                last_seen_on_chart = EXCLUDED.last_seen_on_chart,
                retention_until = EXCLUDED.retention_until,
                status = 'active'
            """
            self.execute(query, (norm_title, norm_artist, track_title, artist_name, source_chart, now, retention_time))
        else:
            now = datetime.datetime.utcnow().isoformat()
            retention_time = (datetime.datetime.utcnow() + timedelta(days=retention_days)).isoformat()
            # SQLite does not support ON CONFLICT (col1, col2) DO UPDATE easily without raw sql or insert or replace.
            # We can use INSERT OR REPLACE in SQLite since primary key is (normalized_title, normalized_artist)
            query = """
            INSERT OR REPLACE INTO active_search_titles (normalized_title, normalized_artist, raw_title, raw_artist, source_chart, last_seen_on_chart, retention_until, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'active')
            """
            self.execute(query, (norm_title, norm_artist, track_title, artist_name, source_chart, now, retention_time))

    # Retrieve all active search titles (not expired)
    def get_active_search_titles(self):
        if self.conn_type == "postgres":
            now = datetime.datetime.now(datetime.timezone.utc)
            query = "SELECT * FROM active_search_titles WHERE status = 'active' AND retention_until >= %s"
            return self.fetchall(query, (now,))
        else:
            now = datetime.datetime.utcnow().isoformat()
            query = "SELECT * FROM active_search_titles WHERE status = 'active' AND retention_until >= ?"
            return self.fetchall(query, (now,))

    # Purge/Expire old search titles
    def purge_expired_search_titles(self):
        if self.conn_type == "postgres":
            now = datetime.datetime.now(datetime.timezone.utc)
            query = "UPDATE active_search_titles SET status = 'expired' WHERE retention_until < %s"
            self.execute(query, (now,))
        else:
            now = datetime.datetime.utcnow().isoformat()
            query = "UPDATE active_search_titles SET status = 'expired' WHERE retention_until < ?"
            self.execute(query, (now,))

    # Enqueue a YouTube search query
    def enqueue_youtube_search(self, query_str: str, priority: int, source: str) -> bool:
        if self.conn_type == "postgres":
            query = """
            INSERT INTO youtube_search_queue (query, priority, status, source, created_at)
            VALUES (%s, %s, 'pending', %s, CURRENT_TIMESTAMP)
            ON CONFLICT (query) DO NOTHING
            """
            cursor = self.execute(query, (query_str, priority, source))
            return cursor.rowcount > 0
        else:
            # For SQLite, we can handle duplicates with INSERT OR IGNORE
            query = """
            INSERT OR IGNORE INTO youtube_search_queue (query, priority, status, source, created_at)
            VALUES (?, ?, 'pending', ?, datetime('now'))
            """
            cursor = self.execute(query, (query_str, priority, source))
            return cursor.rowcount > 0

    # Mock function to record YouTube view floor passing (for Testing Synergy)
    def mock_youtube_view_floor_pass(self, track_title: str, artist_name: str, video_id: str):
        norm_title = clean_song_title(track_title)
        if self.conn_type == "postgres":
            now = datetime.datetime.now(datetime.timezone.utc)
            query = """
            INSERT INTO tracked_videos (video_id, track_title, artist_name, normalized_title, views_1h, views_12h, passed_floor, first_seen_at, floor_passed_at)
            VALUES (%s, %s, %s, %s, 100, 4200, TRUE, %s, %s)
            ON CONFLICT (video_id) DO UPDATE SET passed_floor = TRUE, floor_passed_at = EXCLUDED.floor_passed_at
            """
            self.execute(query, (video_id, track_title, artist_name, norm_title, now, now))
        else:
            now = datetime.datetime.utcnow().isoformat()
            query = """
            INSERT OR REPLACE INTO tracked_videos (video_id, track_title, artist_name, normalized_title, views_1h, views_12h, passed_floor, first_seen_at, floor_passed_at)
            VALUES (?, ?, ?, ?, 100, 4200, 1, ?, ?)
            """
            self.execute(query, (video_id, track_title, artist_name, norm_title, now, now))

    # Check Dual-Platform Synergy
    # If a track has passed YouTube 12-hour floor AND entered Shazam City Top 50 within the same 24-hour window
    def check_dual_platform_synergy(self, track_title: str, artist_name: str):
        norm_title = clean_song_title(track_title)
        
        # 1. Check if track passed YouTube floor in the last 24 hours
        if self.conn_type == "postgres":
            past_24h = datetime.datetime.now(datetime.timezone.utc) - timedelta(hours=24)
            yt_query = """
            SELECT video_id, first_seen_at, floor_passed_at FROM tracked_videos
            WHERE normalized_title = %s AND passed_floor = TRUE AND floor_passed_at >= %s
            LIMIT 1
            """
            yt_row = self.fetchone(yt_query, (norm_title, past_24h))
        else:
            past_24h = (datetime.datetime.utcnow() - timedelta(hours=24)).isoformat()
            yt_query = """
            SELECT video_id, first_seen_at, floor_passed_at FROM tracked_videos
            WHERE normalized_title = ? AND passed_floor = 1 AND floor_passed_at >= ?
            LIMIT 1
            """
            yt_row = self.fetchone(yt_query, (norm_title, past_24h))
            
        if not yt_row:
            return None
            
        # 2. Check if track entered a Shazam City Top 50 chart in the last 24 hours
        # Top 50 check: rank <= 50, chart_name = 'shazam_regional_discovery'
        if self.conn_type == "postgres":
            shazam_query = """
            SELECT region_or_city, rank, scraped_at FROM chart_logs
            WHERE normalized_title = %s AND chart_name = 'shazam_regional_discovery' AND rank <= 50 AND scraped_at >= %s
            ORDER BY scraped_at DESC LIMIT 1
            """
            sz_row = self.fetchone(shazam_query, (norm_title, past_24h))
        else:
            shazam_query = """
            SELECT region_or_city, rank, scraped_at FROM chart_logs
            WHERE normalized_title = ? AND chart_name = 'shazam_regional_discovery' AND rank <= 50 AND scraped_at >= ?
            ORDER BY scraped_at DESC LIMIT 1
            """
            sz_row = self.fetchone(shazam_query, (norm_title, past_24h))
            
        if not sz_row:
            return None
            
        return {
            "track_title": track_title,
            "artist_name": artist_name,
            "video_id": yt_row["video_id"],
            "youtube_passed_at": yt_row["floor_passed_at"],
            "shazam_city": sz_row["region_or_city"],
            "shazam_rank": sz_row["rank"],
            "shazam_seen_at": sz_row["scraped_at"]
        }

    # ClickUp persistent queue operations
    def enqueue_clickup_task(self, payload_str: str):
        query = """
        INSERT INTO clickup_task_queue (payload, status, created_at)
        VALUES (%s, 'pending', %s)
        """ if self.conn_type == "postgres" else """
        INSERT INTO clickup_task_queue (payload, status, created_at)
        VALUES (?, 'pending', ?)
        """
        now = datetime.datetime.now(datetime.timezone.utc) if self.conn_type == "postgres" else datetime.datetime.utcnow().isoformat()
        self.execute(query, (payload_str, now))

    def get_pending_clickup_tasks(self):
        query = "SELECT id, payload FROM clickup_task_queue WHERE status = 'pending' ORDER BY created_at ASC"
        return self.fetchall(query)

    def update_clickup_task_status(self, task_id: int, status: str):
        query = """
        UPDATE clickup_task_queue SET status = %s, last_attempt_at = %s WHERE id = %s
        """ if self.conn_type == "postgres" else """
        UPDATE clickup_task_queue SET status = ?, last_attempt_at = ? WHERE id = ?
        """
        now = datetime.datetime.now(datetime.timezone.utc) if self.conn_type == "postgres" else datetime.datetime.utcnow().isoformat()
        self.execute(query, (status, now, task_id))

    def add_vip_channel(self, channel_id: str, channel_name: str) -> bool:
        if self.is_vip_channel(channel_id):
            return False
        query = """
        INSERT INTO vip_channels (channel_id, channel_name, added_at)
        VALUES (%s, %s, %s)
        ON CONFLICT (channel_id) DO NOTHING
        """ if self.conn_type == "postgres" else """
        INSERT OR IGNORE INTO vip_channels (channel_id, channel_name, added_at)
        VALUES (?, ?, ?)
        """
        now = datetime.datetime.now(datetime.timezone.utc) if self.conn_type == "postgres" else datetime.datetime.utcnow().isoformat()
        self.execute(query, (channel_id, channel_name, now))
        logger.info(f"Added VIP Channel: {channel_name} ({channel_id})")
        return True

    def is_vip_channel(self, channel_id: str) -> bool:
        if not channel_id:
            return False
        query = "SELECT 1 FROM vip_channels WHERE channel_id = %s" if self.conn_type == "postgres" else "SELECT 1 FROM vip_channels WHERE channel_id = ?"
        row = self.fetchone(query, (channel_id,))
        return row is not None

    def remove_vip_channel(self, channel_id: str):
        query = "DELETE FROM vip_channels WHERE channel_id = %s" if self.conn_type == "postgres" else "DELETE FROM vip_channels WHERE channel_id = ?"
        self.execute(query, (channel_id,))
        logger.info(f"Removed VIP Channel: {channel_id}")

    # Hourly Tracking Logs (PRD 10.1)
    def log_hourly_metrics(self, video_id: str, views: int, likes: int, comments: int, subscribers: int):
        query = """
        INSERT INTO hourly_tracking_logs (video_id, timestamp, views, likes, comments, subscribers)
        VALUES (%s, %s, %s, %s, %s, %s)
        """ if self.conn_type == "postgres" else """
        INSERT INTO hourly_tracking_logs (video_id, timestamp, views, likes, comments, subscribers)
        VALUES (?, ?, ?, ?, ?, ?)
        """
        now = datetime.datetime.now(datetime.timezone.utc) if self.conn_type == "postgres" else datetime.datetime.utcnow().isoformat()
        self.execute(query, (video_id, now, views, likes, comments, subscribers))
        
        # Also update last_pinged_at on the video
        query_update = """
        UPDATE tracked_videos SET last_pinged_at = %s WHERE video_id = %s
        """ if self.conn_type == "postgres" else """
        UPDATE tracked_videos SET last_pinged_at = ? WHERE video_id = ?
        """
        self.execute(query_update, (now, video_id))

    def get_hourly_logs(self, video_id: str):
        query = """
        SELECT * FROM hourly_tracking_logs WHERE video_id = %s ORDER BY timestamp ASC
        """ if self.conn_type == "postgres" else """
        SELECT * FROM hourly_tracking_logs WHERE video_id = ? ORDER BY timestamp ASC
        """
        return self.fetchall(query, (video_id,))

    def purge_old_hourly_logs(self, days: int = 30):
        # 30-Day Purge (PRD 1.3 / 10.1)
        if self.conn_type == "postgres":
            limit_time = datetime.datetime.now(datetime.timezone.utc) - timedelta(days=days)
            query = "DELETE FROM hourly_tracking_logs WHERE timestamp < %s"
        else:
            limit_time = (datetime.datetime.utcnow() - timedelta(days=days)).isoformat()
            query = "DELETE FROM hourly_tracking_logs WHERE timestamp < ?"
        cursor = self.execute(query, (limit_time,))
        logger.info(f"Purged {cursor.rowcount} expired hourly logs older than {days} days.")

    # Tracked Video Operations
    def add_tracked_video(self, video_id: str, title: str, artist: str, channel_id: str, 
                           is_vip: bool, is_god_tier: bool, views: int, likes: int, 
                           comments: int, subscribers: int, comments_disabled: bool):
        norm_title = clean_song_title(title)
        now = datetime.datetime.now(datetime.timezone.utc) if self.conn_type == "postgres" else datetime.datetime.utcnow().isoformat()
        
        # Convert bool to int for SQLite
        if self.conn_type != "postgres":
            is_vip = 1 if is_vip else 0
            is_god_tier = 1 if is_god_tier else 0
            comments_disabled = 1 if comments_disabled else 0
            passed_floor = 1 if (is_vip or is_god_tier) else 0
        else:
            passed_floor = (is_vip or is_god_tier)

        query = """
        INSERT INTO tracked_videos (
            video_id, track_title, artist_name, normalized_title, channel_id,
            comments_disabled, first_seen_at, last_pinged_at, views_1h,
            comments_1h, likes_1h, subscribers, is_vip, is_god_tier, passed_floor
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (video_id) DO NOTHING
        """ if self.conn_type == "postgres" else """
        INSERT OR IGNORE INTO tracked_videos (
            video_id, track_title, artist_name, normalized_title, channel_id,
            comments_disabled, first_seen_at, last_pinged_at, views_1h,
            comments_1h, likes_1h, subscribers, is_vip, is_god_tier, passed_floor
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        self.execute(query, (
            video_id, title, artist, norm_title, channel_id,
            comments_disabled, now, now, views,
            comments, likes, subscribers, is_vip, is_god_tier, passed_floor
        ))
        
        # Immediately log initial hourly point
        self.log_hourly_metrics(video_id, views, likes, comments, subscribers)
        logger.info(f"Started tracking video: '{title}' ({video_id}) [VIP={is_vip}, GodTier={is_god_tier}]")

    def get_tracked_video(self, video_id: str):
        query = "SELECT * FROM tracked_videos WHERE video_id = %s" if self.conn_type == "postgres" else "SELECT * FROM tracked_videos WHERE video_id = ?"
        return self.fetchone(query, (video_id,))

    def get_active_hunts(self):
        # Active hunt is defined as a video tracked for less than 13 hours and passed_floor is false (meaning not yet finalized)
        if self.conn_type == "postgres":
            limit = datetime.datetime.now(datetime.timezone.utc) - timedelta(hours=13)
            query = "SELECT * FROM tracked_videos WHERE first_seen_at >= %s AND passed_floor = FALSE"
        else:
            limit = (datetime.datetime.utcnow() - timedelta(hours=13)).isoformat()
            query = "SELECT * FROM tracked_videos WHERE first_seen_at >= ? AND passed_floor = 0"
        return self.fetchall(query, (limit,))

    def update_tracked_video(self, video_id: str, updates: dict):
        if not updates:
            return
        
        # Build dynamic query
        set_clauses = []
        params = []
        for col, val in updates.items():
            # Convert bool to int for SQLite
            if self.conn_type != "postgres" and isinstance(val, bool):
                val = 1 if val else 0
            set_clauses.append(f"{col} = %s" if self.conn_type == "postgres" else f"{col} = ?")
            params.append(val)
            
        params.append(video_id)
        
        query = f"UPDATE tracked_videos SET {', '.join(set_clauses)} WHERE video_id = " + ("%s" if self.conn_type == "postgres" else "?")
        self.execute(query, tuple(params))

    def delete_tracked_video(self, video_id: str):
        # Drop Rule & Early Kill: Wiped from Swarm tracking memory completely (PRD 3.1 / 10.0)
        query = "DELETE FROM tracked_videos WHERE video_id = %s" if self.conn_type == "postgres" else "DELETE FROM tracked_videos WHERE video_id = ?"
        self.execute(query, (video_id,))
        logger.info(f"Permanently wiped video {video_id} from database.")

