import os
import sys
import pytest
import datetime
import time
from src.database import DatabaseConnection
from src.health_monitor import SystemHealthMonitor
from src.admin_commands import AdminCommandHandler
from src.database_maintenance import DatabaseMaintenanceManager
from src.phase2_staging import Phase2StagingManager
from src.clickup import ClickUpClient

def test_proxy_cost_spike_nuke():
    monitor = SystemHealthMonitor()
    # Below 50GB -> True (Normal)
    assert monitor.track_bandwidth(10 * (1024 ** 3)) is True
    # Over 50GB total -> False (Hard stop)
    assert monitor.track_bandwidth(45 * (1024 ** 3)) is False

def test_captcha_death_loop():
    monitor = SystemHealthMonitor()
    # Record normal requests
    for _ in range(8):
        assert monitor.record_proxy_request(success=True) is True
        
    # Inject CAPTCHA failures (>20%)
    for _ in range(2):
        monitor.record_proxy_request(success=False, is_captcha=True)
        
    # Ghost pool activated
    monitor.record_proxy_request(success=False, is_captcha=True)
    assert monitor.ghost_pool_active is True
    
    # 2 more CAPTCHA failures in ghost pool (total 3 in ghost pool)
    monitor.record_proxy_request(success=False, is_captcha=True)
    res = monitor.record_proxy_request(success=False, is_captcha=True)
    assert res is False

def test_ui_blindness_detection():
    monitor = SystemHealthMonitor()
    # Batch with 5 videos all 0 views -> False (Pause operations)
    assert monitor.check_ui_blindness(zero_view_count=5, total_checked=5) is False
    # Normal batch -> True
    assert monitor.check_ui_blindness(zero_view_count=1, total_checked=5) is True

def test_hardware_ceiling_monitoring():
    monitor = SystemHealthMonitor()
    # Real RAM check should execute without crashing
    res = monitor.check_hardware_ceiling()
    assert isinstance(res, bool)

def test_admin_vip_add_injection():
    db = DatabaseConnection()
    db.create_tables()
    db.execute("DELETE FROM vip_channels WHERE channel_id = 'UC_test_admin_vip_unique'")
    
    admin = AdminCommandHandler(db)
    res = admin.execute_command("/vip add https://www.youtube.com/channel/UC_test_admin_vip_unique")
    
    assert res["status"] == "success"
    assert res["channel_id"] == "UC_test_admin_vip_unique"
    
    # Verify in DB
    vip_row = db.is_vip_channel("UC_test_admin_vip_unique")
    assert vip_row is True
    
    # Clean up
    db.execute("DELETE FROM vip_channels WHERE channel_id = 'UC_test_admin_vip_unique'")

def test_admin_addkeyword_injection():
    db = DatabaseConnection()
    db.create_tables()
    db.execute("DELETE FROM youtube_search_queue WHERE query = 'hyperpop sped up'")
    
    admin = AdminCommandHandler(db)
    res = admin.execute_command("/addkeyword hyperpop sped up")
    
    assert res["status"] == "success"
    assert res["keyword"] == "hyperpop sped up"
    
    # Verify queue entry
    row = db.fetchone("SELECT query, priority FROM youtube_search_queue WHERE query = 'hyperpop sped up'")
    assert row is not None
    assert row["priority"] == 10
    
    # Clean up
    db.execute("DELETE FROM youtube_search_queue WHERE query = 'hyperpop sped up'")

def test_30_day_rolling_purge():
    db = DatabaseConnection()
    db.create_tables()
    maint = DatabaseMaintenanceManager(db)
    
    # Insert old tracking log (>30 days ago)
    if db.conn_type == "postgres":
        old_time = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=35)
    else:
        old_time = (datetime.datetime.utcnow() - datetime.timedelta(days=35)).isoformat()
        
    db.add_tracked_video("yt_old_test", "Old Title", "Old Artist", "UC_old", False, False, 100, 10, 5, 1000, False)
    db.log_hourly_metrics("yt_old_test", 100, 10, 5, 1000)
    
    if db.conn_type == "postgres":
        db.execute("UPDATE hourly_tracking_logs SET timestamp = %s WHERE video_id = %s", (old_time, "yt_old_test"))
    else:
        db.execute("UPDATE hourly_tracking_logs SET timestamp = ? WHERE video_id = ?", (old_time, "yt_old_test"))
        
    purged = maint.purge_30_day_rolling_logs()
    assert purged >= 1
    
    # Clean up DB
    db.execute("DELETE FROM tracked_videos WHERE video_id = 'yt_old_test'")

def test_graveyard_purge():
    db = DatabaseConnection()
    db.create_tables()
    maint = DatabaseMaintenanceManager(db)
    
    # Insert video older than 13h that failed floor
    if db.conn_type == "postgres":
        old_seen = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=14)
    else:
        old_seen = (datetime.datetime.utcnow() - datetime.timedelta(hours=14)).isoformat()
        
    db.add_tracked_video("yt_dead_test", "Dead Title", "Dead Artist", "UC_dead", False, False, 5, 0, 0, 1000, False)
    if db.conn_type == "postgres":
        db.execute("UPDATE tracked_videos SET first_seen_at = %s WHERE video_id = %s", (old_seen, "yt_dead_test"))
    else:
        db.execute("UPDATE tracked_videos SET first_seen_at = ? WHERE video_id = ?", (old_seen, "yt_dead_test"))
        
    wiped = maint.purge_graveyard_failed_tracks()
    assert wiped >= 1
    assert db.get_tracked_video("yt_dead_test") is None

def test_phase2_staging_exporter():
    db = DatabaseConnection()
    clickup = ClickUpClient()
    staging = Phase2StagingManager(db, clickup)
    
    sample = {
        "track_title": "Test Title",
        "artist_name": "Test Artist",
        "predator_score": 85,
        "views": 50000
    }
    feature_map = staging.export_approved_dataset_sample(sample)
    assert feature_map["phase2_target"] == "APPROVED_COVER_ACQUISITION"
    assert feature_map["predator_score"] == 85
